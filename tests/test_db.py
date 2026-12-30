"""Unit tests for SQLite topic queue and local CSV fallback."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipeline.db import PersonaCSVStore, PersonaQueueDB, parse_sqlite_path
from pipeline.models import PersonaCategory, PersonaStatus
from pipeline.run_daily import _init_queues, _resolve_persona


def test_seed_defaults_is_idempotent(tmp_path: Path) -> None:
    db = PersonaQueueDB(tmp_path / "queue.db")
    first = db.seed_defaults()
    second = db.seed_defaults()
    assert first == 10
    assert second == 0
    all_rows = db.list_all()
    assert len(all_rows) == 10
    slugs = {r.slug for r in all_rows}
    assert "verghese-kurien" in slugs
    assert "ratan-tata" in slugs
    assert "savitribai-phule" in slugs


def test_valid_lifecycle_transitions(tmp_path: Path) -> None:
    db = PersonaQueueDB(tmp_path / "queue.db")
    db.seed_defaults()

    rec = db.get_next_pending()
    assert rec is not None
    assert rec.status == PersonaStatus.PENDING

    rec = db.transition_status(rec.slug, PersonaStatus.IN_PROGRESS)
    assert rec.status == PersonaStatus.IN_PROGRESS

    rec = db.transition_status(rec.slug, PersonaStatus.RENDERED)
    assert rec.status == PersonaStatus.RENDERED

    rec = db.transition_status(rec.slug, PersonaStatus.UPLOADED, youtube_id="yt_abc123")
    assert rec.status == PersonaStatus.UPLOADED
    assert rec.youtube_id == "yt_abc123"


def test_invalid_transition_raises_value_error(tmp_path: Path) -> None:
    db = PersonaQueueDB(tmp_path / "queue.db")
    db.seed_defaults()

    with pytest.raises(ValueError, match="Invalid status transition"):
        db.transition_status("verghese-kurien", PersonaStatus.UPLOADED)


def test_failed_can_retry_and_add_persona(tmp_path: Path) -> None:
    db = PersonaQueueDB(tmp_path / "queue.db")
    added = db.add_persona(
        slug="kalpana-chawla",
        name="Kalpana Chawla",
        category=PersonaCategory.SCIENCE,
        angle_hint="From Karnal to NASA's space shuttle.",
    )
    assert added.status == PersonaStatus.PENDING

    db.transition_status("kalpana-chawla", PersonaStatus.IN_PROGRESS)
    db.transition_status("kalpana-chawla", PersonaStatus.FAILED)
    retried = db.transition_status("kalpana-chawla", PersonaStatus.IN_PROGRESS)
    assert retried.status == PersonaStatus.IN_PROGRESS


def test_csv_store_seed_and_transitions(tmp_path: Path) -> None:
    csv_path = tmp_path / "personas.csv"
    store = PersonaCSVStore(csv_path)
    assert store.seed_defaults() == 10
    assert store.seed_defaults() == 0

    rec = store.get_by_slug("verghese-kurien")
    assert rec is not None
    assert rec.source == "csv"
    assert rec.status == PersonaStatus.PENDING

    rec = store.transition_status("verghese-kurien", PersonaStatus.IN_PROGRESS)
    assert rec.status == PersonaStatus.IN_PROGRESS
    rec = store.transition_status("verghese-kurien", PersonaStatus.RENDERED)
    rec = store.transition_status("verghese-kurien", PersonaStatus.UPLOADED, youtube_id="yt_csv_1")
    assert rec.youtube_id == "yt_csv_1"

    # Re-open from disk to confirm persistence
    reloaded = PersonaCSVStore(csv_path).get_by_slug("verghese-kurien")
    assert reloaded is not None
    assert reloaded.status == PersonaStatus.UPLOADED
    assert reloaded.youtube_id == "yt_csv_1"


def test_parse_sqlite_url() -> None:
    assert parse_sqlite_path("") is None
    assert parse_sqlite_path("   ") is None
    assert parse_sqlite_path(None) is None
    assert parse_sqlite_path("sqlite:///episodes/queue.db") == Path("episodes/queue.db")
    assert parse_sqlite_path("episodes/queue.db") == Path("episodes/queue.db")
    with pytest.raises(ValueError, match="Unsupported DATABASE_URL"):
        parse_sqlite_path("postgres://user:pass@localhost/db")


def test_cli_falls_back_to_csv_when_db_url_blank_or_slug_missing(tmp_path: Path) -> None:
    csv_path = tmp_path / "personas.csv"
    db, csv_store = _init_queues(db_url_or_path="", csv_path=csv_path)
    assert db is None
    rec, ep_slug, active_store = _resolve_persona(db, csv_store, "ratan-tata", mock=False)
    assert rec.slug == "ratan-tata"
    assert ep_slug == "ratan-tata"
    assert isinstance(active_store, PersonaCSVStore)

    # Now add a custom slug ONLY to CSV and query with SQLite DB active
    db_file = tmp_path / "queue.db"
    db2, csv_store2 = _init_queues(db_url_or_path=f"sqlite:///{db_file}", csv_path=csv_path)
    assert db2 is not None
    csv_store2.add_persona(
        slug="tessy-thomas",
        name="Tessy Thomas",
        category=PersonaCategory.SCIENCE,
        angle_hint="The Missile Woman of India.",
    )
    rec2, ep_slug2, active_store2 = _resolve_persona(db2, csv_store2, "tessy-thomas", mock=False)
    assert rec2.slug == "tessy-thomas"
    assert rec2.source == "csv"
    assert ep_slug2 == "tessy-thomas"
    assert isinstance(active_store2, PersonaCSVStore)
