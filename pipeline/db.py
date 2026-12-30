"""SQLite topic queue with automatic local CSV fallback (personas.csv)."""

from __future__ import annotations

import csv
import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from pipeline.config import DEFAULT_CSV_PATH, DEFAULT_DB_PATH
from pipeline.models import PersonaCategory, PersonaStatus

logger = logging.getLogger(__name__)

CSV_FIELDNAMES = ["slug", "name", "category", "angle_hint", "status", "youtube_id"]

SEED_PERSONAS: list[tuple[str, str, str, str]] = [
    (
        "ratan-tata",
        "Ratan Tata",
        PersonaCategory.BUSINESS.value,
        "How an introverted architect turned a cautious Indian conglomerate into a global powerhouse with Jaguar, Corus, and the Nano gamble.",
    ),
    (
        "verghese-kurien",
        "Verghese Kurien",
        PersonaCategory.SOCIAL_REFORM.value,
        "The reluctant engineer from Kerala who hated drinking milk—yet built Amul and made India the world's largest dairy producer.",
    ),
    (
        "vikram-sarabhai",
        "Vikram Sarabhai",
        PersonaCategory.SCIENCE.value,
        "Why a textile heir transported rocket parts on bicycles and bullock carts in Thumba to launch India's space age.",
    ),
    (
        "savitribai-phule",
        "Savitribai Phule",
        PersonaCategory.SOCIAL_REFORM.value,
        "How India's first female teacher braved stones and social boycotts to open girls' schools in 1848 Pune.",
    ),
    (
        "jrd-tata",
        "J.R.D. Tata",
        PersonaCategory.BUSINESS.value,
        "India's first licensed pilot who flew mail planes in 1932 and built Air India, TCS, and modern Indian aviation.",
    ),
    (
        "homi-bhabha",
        "Homi Bhabha",
        PersonaCategory.SCIENCE.value,
        "The Cambridge-trained physicist and painter who designed India's three-stage nuclear program from scratch.",
    ),
    (
        "gd-naidu",
        "G.D. Naidu",
        PersonaCategory.SCIENCE.value,
        "The 'Edison of India' who dropped out in third grade yet built India's first indigenous electric motor and razor blade.",
    ),
    (
        "rukhmabai",
        "Rukhmabai",
        PersonaCategory.SOCIAL_REFORM.value,
        "The woman who risked prison to refuse a child marriage—and became one of colonial India's first practicing female doctors.",
    ),
    (
        "dhirubhai-ambani",
        "Dhirubhai Ambani",
        PersonaCategory.BUSINESS.value,
        "From a gas station clerk in Aden to democratizing India's stock market with Reliance Industries.",
    ),
    (
        "m-visvesvaraya",
        "M. Visvesvaraya",
        PersonaCategory.HISTORY.value,
        "The disciplined engineer who invented automatic floodgates, built the Krishna Raja Sagara dam, and inspired Engineers' Day.",
    ),
]

VALID_TRANSITIONS: dict[PersonaStatus, set[PersonaStatus]] = {
    PersonaStatus.PENDING: {PersonaStatus.IN_PROGRESS, PersonaStatus.FAILED},
    PersonaStatus.IN_PROGRESS: {
        PersonaStatus.RENDERED,
        PersonaStatus.UPLOADED,
        PersonaStatus.FAILED,
        PersonaStatus.PENDING,
    },
    PersonaStatus.RENDERED: {
        PersonaStatus.UPLOADED,
        PersonaStatus.IN_PROGRESS,
        PersonaStatus.FAILED,
    },
    PersonaStatus.UPLOADED: {PersonaStatus.UPLOADED},
    PersonaStatus.FAILED: {PersonaStatus.IN_PROGRESS, PersonaStatus.PENDING},
}


@dataclass(frozen=True)
class PersonaRecord:
    id: int
    slug: str
    name: str
    category: str
    angle_hint: str
    status: PersonaStatus
    youtube_id: str | None
    created_at: str
    updated_at: str
    source: str = "sqlite"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_sqlite_path(db_url_or_path: str | Path | None) -> Path | None:
    """Parse DATABASE_URL (e.g. 'sqlite:///episodes/queue.db') or plain path; return None if blank."""
    if db_url_or_path is None:
        return None
    raw = str(db_url_or_path).strip()
    if not raw:
        return None
    if raw.startswith("sqlite:///"):
        raw = raw[len("sqlite:///") :]
    elif raw.startswith("sqlite://"):
        raw = raw[len("sqlite://") :]
    elif "://" in raw:
        raise ValueError(
            f"Unsupported DATABASE_URL scheme: '{raw}'. Use sqlite:///path/to/queue.db or leave blank for CSV."
        )
    return Path(raw)


class PersonaQueueDB:
    """Thread-safe lightweight SQLite wrapper for the persona queue."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS personas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL CHECK(category IN ('Business', 'Science', 'Social Reform', 'Arts', 'History')),
                    angle_hint TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'in_progress', 'rendered', 'uploaded', 'failed')),
                    youtube_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def seed_defaults(self) -> int:
        """Idempotently seed the 10 initial Indian personas. Returns rows inserted."""
        now = _utc_now()
        inserted = 0
        with self._connect() as conn:
            for slug, name, category, angle_hint in SEED_PERSONAS:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO personas (slug, name, category, angle_hint, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'pending', ?, ?)
                    """,
                    (slug, name, category, angle_hint, now, now),
                )
                inserted += cur.rowcount
            conn.commit()
        return inserted

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> PersonaRecord:
        return PersonaRecord(
            id=int(row["id"]),
            slug=str(row["slug"]),
            name=str(row["name"]),
            category=str(row["category"]),
            angle_hint=str(row["angle_hint"]),
            status=PersonaStatus(str(row["status"])),
            youtube_id=row["youtube_id"],
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            source="sqlite",
        )

    def list_all(self, status: PersonaStatus | None = None) -> list[PersonaRecord]:
        with self._connect() as conn:
            if status is not None:
                rows = conn.execute(
                    "SELECT * FROM personas WHERE status = ? ORDER BY id ASC",
                    (status.value,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM personas ORDER BY id ASC").fetchall()
        return [self._row_to_record(r) for r in rows]

    def get_by_slug(self, slug: str) -> PersonaRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM personas WHERE slug = ?",
                (slug,),
            ).fetchone()
        return self._row_to_record(row) if row else None

    def get_next_pending(self) -> PersonaRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM personas WHERE status = 'pending' ORDER BY id ASC LIMIT 1"
            ).fetchone()
        return self._row_to_record(row) if row else None

    def add_persona(
        self,
        slug: str,
        name: str,
        category: PersonaCategory | str,
        angle_hint: str = "",
    ) -> PersonaRecord:
        cat_val = category.value if isinstance(category, PersonaCategory) else category
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO personas (slug, name, category, angle_hint, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'pending', ?, ?)
                """,
                (slug, name, cat_val, angle_hint, now, now),
            )
            conn.commit()
        rec = self.get_by_slug(slug)
        assert rec is not None
        return rec

    def transition_status(
        self,
        slug: str,
        new_status: PersonaStatus,
        *,
        youtube_id: str | None = None,
        force: bool = False,
    ) -> PersonaRecord:
        current = self.get_by_slug(slug)
        if current is None:
            raise KeyError(f"Persona slug not found in queue: {slug}")

        if not force and new_status not in VALID_TRANSITIONS[current.status]:
            raise ValueError(
                f"Invalid status transition for '{slug}': "
                f"{current.status.value} -> {new_status.value}"
            )

        now = _utc_now()
        with self._connect() as conn:
            if youtube_id is not None:
                conn.execute(
                    "UPDATE personas SET status = ?, youtube_id = ?, updated_at = ? WHERE slug = ?",
                    (new_status.value, youtube_id, now, slug),
                )
            else:
                conn.execute(
                    "UPDATE personas SET status = ?, updated_at = ? WHERE slug = ?",
                    (new_status.value, now, slug),
                )
            conn.commit()
        updated = self.get_by_slug(slug)
        assert updated is not None
        return updated


class PersonaCSVStore:
    """Local CSV fallback queue (personas.csv) with the same interface as PersonaQueueDB."""

    def __init__(self, csv_path: Path = DEFAULT_CSV_PATH) -> None:
        self.csv_path = Path(csv_path)
        if not self.csv_path.exists():
            self.csv_path.parent.mkdir(parents=True, exist_ok=True)
            self._write_rows([])

    def _read_rows(self) -> list[dict[str, str]]:
        if not self.csv_path.exists():
            return []
        with self.csv_path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            rows: list[dict[str, str]] = []
            for row in reader:
                slug = (row.get("slug") or "").strip()
                if not slug:
                    continue
                rows.append(
                    {
                        "slug": slug,
                        "name": (row.get("name") or slug).strip(),
                        "category": (row.get("category") or PersonaCategory.HISTORY.value).strip(),
                        "angle_hint": (row.get("angle_hint") or "").strip(),
                        "status": (row.get("status") or PersonaStatus.PENDING.value).strip() or "pending",
                        "youtube_id": (row.get("youtube_id") or "").strip(),
                    }
                )
            return rows

    def _write_rows(self, rows: list[dict[str, str]]) -> None:
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        with self.csv_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_FIELDNAMES)
            writer.writeheader()
            for r in rows:
                writer.writerow({k: r.get(k, "") for k in CSV_FIELDNAMES})

    @staticmethod
    def _row_to_record(row: dict[str, str], row_id: int) -> PersonaRecord:
        now = _utc_now()
        raw_status = row.get("status") or "pending"
        try:
            status = PersonaStatus(raw_status)
        except ValueError:
            status = PersonaStatus.PENDING
        yt = row.get("youtube_id") or None
        return PersonaRecord(
            id=row_id,
            slug=row["slug"],
            name=row["name"],
            category=row["category"],
            angle_hint=row["angle_hint"],
            status=status,
            youtube_id=yt,
            created_at=now,
            updated_at=now,
            source="csv",
        )

    def seed_defaults(self) -> int:
        rows = self._read_rows()
        existing = {r["slug"] for r in rows}
        inserted = 0
        for slug, name, category, angle_hint in SEED_PERSONAS:
            if slug in existing:
                continue
            rows.append(
                {
                    "slug": slug,
                    "name": name,
                    "category": category,
                    "angle_hint": angle_hint,
                    "status": PersonaStatus.PENDING.value,
                    "youtube_id": "",
                }
            )
            inserted += 1
        if inserted:
            self._write_rows(rows)
        return inserted

    def list_all(self, status: PersonaStatus | None = None) -> list[PersonaRecord]:
        records = [self._row_to_record(r, idx) for idx, r in enumerate(self._read_rows(), start=1)]
        if status is not None:
            return [r for r in records if r.status == status]
        return records

    def get_by_slug(self, slug: str) -> PersonaRecord | None:
        for idx, r in enumerate(self._read_rows(), start=1):
            if r["slug"] == slug:
                return self._row_to_record(r, idx)
        return None

    def get_next_pending(self) -> PersonaRecord | None:
        for idx, r in enumerate(self._read_rows(), start=1):
            if (r.get("status") or "pending") == PersonaStatus.PENDING.value:
                return self._row_to_record(r, idx)
        return None

    def add_persona(
        self,
        slug: str,
        name: str,
        category: PersonaCategory | str,
        angle_hint: str = "",
    ) -> PersonaRecord:
        rows = self._read_rows()
        if any(r["slug"] == slug for r in rows):
            raise ValueError(f"Persona slug already exists in CSV: {slug}")
        cat_val = category.value if isinstance(category, PersonaCategory) else category
        new_row = {
            "slug": slug,
            "name": name,
            "category": cat_val,
            "angle_hint": angle_hint,
            "status": PersonaStatus.PENDING.value,
            "youtube_id": "",
        }
        rows.append(new_row)
        self._write_rows(rows)
        return self._row_to_record(new_row, len(rows))

    def transition_status(
        self,
        slug: str,
        new_status: PersonaStatus,
        *,
        youtube_id: str | None = None,
        force: bool = False,
    ) -> PersonaRecord:
        rows = self._read_rows()
        for idx, r in enumerate(rows, start=1):
            if r["slug"] != slug:
                continue
            current = self._row_to_record(r, idx)
            if not force and new_status not in VALID_TRANSITIONS[current.status]:
                raise ValueError(
                    f"Invalid status transition for '{slug}': "
                    f"{current.status.value} -> {new_status.value}"
                )
            r["status"] = new_status.value
            if youtube_id is not None:
                r["youtube_id"] = youtube_id
            self._write_rows(rows)
            return self._row_to_record(r, idx)
        raise KeyError(f"Persona slug not found in CSV queue: {slug}")
