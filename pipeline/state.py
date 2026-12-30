"""Idempotent stage checkpointing stored in episodes/<slug>/state.json."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from pipeline.models import EpisodeState, StageRecord


class StateStore:
    """Manages reading/writing checkpointed pipeline stage state."""

    def __init__(self, episode_dir: Path, episode_id: str, slug: str, persona_name: str, *, mock: bool = False) -> None:
        self.episode_dir = Path(episode_dir)
        self.episode_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.episode_dir / "state.json"

        if self.state_path.exists():
            self.state = EpisodeState.model_validate_json(self.state_path.read_text(encoding="utf-8"))
        else:
            self.state = EpisodeState(
                episode_id=episode_id,
                slug=slug,
                persona_name=persona_name,
                mock=mock,
            )
            self.save()

    def save(self) -> None:
        self.state.updated_at = datetime.now(timezone.utc).isoformat()
        self.state_path.write_text(self.state.model_dump_json(indent=2), encoding="utf-8")

    def is_completed(self, stage_name: str, expected_output: Path | None = None) -> bool:
        record = self.state.stages.get(stage_name)
        if not record or record.status != "completed":
            return False
        if expected_output is not None and not expected_output.exists():
            return False
        if record.output_path:
            out_path = Path(record.output_path)
            if not out_path.is_absolute():
                out_path = self.episode_dir / out_path
            if not out_path.exists():
                return False
        return True

    def mark_completed(
        self,
        stage_name: str,
        output_path: str | Path | None = None,
        meta: dict[str, object] | None = None,
    ) -> None:
        rel_out: str | None = None
        if output_path is not None:
            p = Path(output_path)
            try:
                rel_out = str(p.resolve().relative_to(self.episode_dir.resolve()))
            except ValueError:
                rel_out = str(p)

        self.state.stages[stage_name] = StageRecord(
            status="completed",
            completed_at=datetime.now(timezone.utc).isoformat(),
            output_path=rel_out,
            error=None,
            meta=meta or {},
        )
        self.save()

    def mark_skipped(self, stage_name: str, reason: str = "") -> None:
        self.state.stages[stage_name] = StageRecord(
            status="skipped",
            completed_at=datetime.now(timezone.utc).isoformat(),
            meta={"reason": reason} if reason else {},
        )
        self.save()

    def mark_failed(self, stage_name: str, error: str) -> None:
        self.state.stages[stage_name] = StageRecord(
            status="failed",
            completed_at=datetime.now(timezone.utc).isoformat(),
            error=error,
        )
        self.save()
