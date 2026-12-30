"""Unified daily CLI orchestrator: python -m pipeline.run_daily."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

from pipeline.config import (
    DEFAULT_CSV_PATH,
    EPISODES_DIR,
    estimate_episode_cost,
    get_settings,
)
from pipeline.db import PersonaCSVStore, PersonaQueueDB, PersonaRecord, parse_sqlite_path
from pipeline.models import PersonaStatus, ResearchPacket, Storyboard
from pipeline.providers.llm import build_llm_client
from pipeline.stages.audio import run_audio
from pipeline.stages.publish import run_publish
from pipeline.stages.render import run_render
from pipeline.stages.research import run_research
from pipeline.stages.script import run_script
from pipeline.stages.visuals import run_visuals
from pipeline.state import StateStore

logger = logging.getLogger("pipeline.run_daily")

QueueStore = PersonaQueueDB | PersonaCSVStore


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
    )


def _init_queues(
    *,
    db_url_or_path: str | Path | None,
    csv_path: Path,
) -> tuple[PersonaQueueDB | None, PersonaCSVStore]:
    """Initialize CSV queue always, and SQLite DB only when a DB URL/path is specified."""
    csv_store = PersonaCSVStore(csv_path=csv_path)
    csv_inserted = csv_store.seed_defaults()
    if csv_inserted:
        logger.info("Seeded %d initial Indian personas into %s", csv_inserted, csv_path)

    parsed_db = parse_sqlite_path(db_url_or_path)
    if parsed_db is None:
        logger.info("No DATABASE_URL specified — using local CSV queue: %s", csv_path)
        return None, csv_store

    try:
        db = PersonaQueueDB(db_path=parsed_db)
        inserted = db.seed_defaults()
        if inserted:
            logger.info("Seeded %d initial Indian personas into %s", inserted, parsed_db)
        return db, csv_store
    except Exception as exc:
        logger.warning(
            "Failed to open SQLite DB '%s' (%s) — falling back to CSV queue: %s",
            parsed_db,
            exc,
            csv_path,
        )
        return None, csv_store


def _lookup_slug(
    db: PersonaQueueDB | None,
    csv_store: PersonaCSVStore,
    slug: str,
) -> tuple[PersonaRecord | None, QueueStore]:
    if db is not None:
        rec = db.get_by_slug(slug)
        if rec is not None:
            return rec, db
        logger.info("Slug '%s' not found in SQLite DB — checking CSV fallback: %s", slug, csv_store.csv_path)
    rec = csv_store.get_by_slug(slug)
    return rec, csv_store


def _resolve_persona(
    db: PersonaQueueDB | None,
    csv_store: PersonaCSVStore,
    persona_arg: str | None,
    *,
    mock: bool,
) -> tuple[PersonaRecord, str, QueueStore]:
    """Return (PersonaRecord, episode_slug, active_store)."""
    if persona_arg:
        lookup_slug = persona_arg
        if lookup_slug.endswith("-mock"):
            base_slug = lookup_slug[: -len("-mock")]
            rec, store = _lookup_slug(db, csv_store, base_slug)
            if rec is None:
                raise SystemExit(
                    f"Persona slug '{base_slug}' (from '{persona_arg}') not found in DB or CSV ({csv_store.csv_path})."
                )
            return rec, lookup_slug, store
        rec, store = _lookup_slug(db, csv_store, lookup_slug)
        if rec is None:
            raise SystemExit(
                f"Persona slug '{lookup_slug}' not found in DB or CSV ({csv_store.csv_path}). "
                "Run --list-personas to view available slugs."
            )
        ep_slug = f"{rec.slug}-mock" if mock else rec.slug
        return rec, ep_slug, store

    if mock:
        rec, store = _lookup_slug(db, csv_store, "verghese-kurien")
        if rec is None:
            if db is not None:
                rec = db.get_next_pending()
                store = db
            if rec is None:
                rec = csv_store.get_next_pending()
                store = csv_store
        if rec is None:
            raise SystemExit("No seeded personas available in DB or CSV queue.")
        return rec, f"{rec.slug}-mock", store

    if db is not None:
        rec = db.get_next_pending()
        if rec is not None:
            return rec, rec.slug, db
        logger.info("No pending personas left in SQLite DB — checking CSV fallback: %s", csv_store.csv_path)

    rec = csv_store.get_next_pending()
    if rec is None:
        raise SystemExit(f"No pending personas left in DB or CSV ({csv_store.csv_path}).")
    return rec, rec.slug, csv_store


async def execute_pipeline(
    *,
    persona_slug: str | None = None,
    mock: bool = False,
    skip_upload: bool = False,
    max_scenes: int = 45,
    estimate_only: bool = False,
    list_personas: bool = False,
    force_stage: str | None = None,
    db_path: Path | str | None = None,
    csv_path: Path | str | None = None,
) -> int:
    settings = get_settings()
    _configure_logging(settings.log_level)

    effective_db_url = db_path if db_path is not None else settings.database_url
    effective_csv_path = Path(csv_path) if csv_path is not None else Path(settings.csv_queue_path or DEFAULT_CSV_PATH)
    db, csv_store = _init_queues(db_url_or_path=effective_db_url, csv_path=effective_csv_path)

    if list_personas:
        seen_slugs: set[str] = set()
        rows: list[PersonaRecord] = []
        if db is not None:
            for r in db.list_all():
                rows.append(r)
                seen_slugs.add(r.slug)
        for r in csv_store.list_all():
            if r.slug not in seen_slugs:
                rows.append(r)
        print(f"{'ID':>3} | {'SOURCE':<6} | {'SLUG':<20} | {'STATUS':<12} | {'CATEGORY':<14} | NAME")
        print("-" * 88)
        for r in rows:
            print(
                f"{r.id:>3} | {r.source:<6} | {r.slug:<20} | {r.status.value:<12} | {r.category:<14} | {r.name}"
            )
        return 0

    if estimate_only:
        breakdown = estimate_episode_cost(
            scenes=max_scenes,
            research_provider=settings.research_provider,
            has_tavily_key=bool(settings.tavily_api_key),
            image_provider=settings.image_provider,
            has_fal_key=bool(settings.fal_key),
            llm_model=settings.gemini_model,
            tts_provider="mock" if mock else settings.tts_provider,
            fal_model=settings.fal_model,
            alignment_provider=settings.alignment_provider,
            mock=mock,
        )
        print(json.dumps({"max_scenes": max_scenes, "estimated_usd": breakdown}, indent=2))
        return 0

    persona, episode_slug, active_store = _resolve_persona(db, csv_store, persona_slug, mock=mock)
    episode_dir = EPISODES_DIR / episode_slug
    episode_dir.mkdir(parents=True, exist_ok=True)
    state = StateStore(
        episode_dir=episode_dir,
        episode_id=episode_slug,
        slug=episode_slug,
        persona_name=persona.name,
        mock=mock,
    )

    cost = estimate_episode_cost(
        scenes=5 if mock else max_scenes,
        research_provider=settings.research_provider,
        has_tavily_key=bool(settings.tavily_api_key),
        image_provider=settings.image_provider,
        has_fal_key=bool(settings.fal_key),
        llm_model=settings.gemini_model,
        tts_provider="mock" if mock else settings.tts_provider,
        fal_model=settings.fal_model,
        alignment_provider=settings.alignment_provider,
        mock=mock,
    )
    logger.info(
        "=== Running episode '%s' (%s) | queue=%s | mock=%s | est. cost=$%.3f ===",
        episode_slug,
        persona.name,
        persona.source,
        mock,
        cost["total"],
    )

    if not mock:
        active_store.transition_status(persona.slug, PersonaStatus.IN_PROGRESS, force=True)

    try:
        # Stage 1: Research
        research_path = episode_dir / "research.json"
        if force_stage == "research" or not state.is_completed("research", research_path):
            research = await run_research(
                slug=episode_slug,
                persona_name=persona.name,
                angle_hint=persona.angle_hint,
                episode_dir=episode_dir,
                settings=settings,
                mock=mock,
            )
            state.mark_completed(
                "research",
                output_path=research_path,
                meta={"sources": len(research.sources)},
            )
        else:
            logger.info("[research] Checkpoint hit — reusing %s", research_path)
            research = ResearchPacket.model_validate_json(research_path.read_text(encoding="utf-8"))

        # Stage 2: Script & Fact-checked Storyboard
        storyboard_path = episode_dir / "storyboard.json"
        if force_stage == "script" or not state.is_completed("script", storyboard_path):
            llm = build_llm_client(settings, mock=mock)
            storyboard = await run_script(
                episode_id=episode_slug,
                research=research,
                angle_hint=persona.angle_hint,
                episode_dir=episode_dir,
                llm=llm,
                max_scenes=5 if mock else max_scenes,
                mock=mock,
            )
            state.mark_completed(
                "script",
                output_path=storyboard_path,
                meta={"scenes": len(storyboard.scenes)},
            )
        else:
            logger.info("[script] Checkpoint hit — reusing %s", storyboard_path)
            storyboard = Storyboard.model_validate_json(storyboard_path.read_text(encoding="utf-8"))

        # Stage 3: Audio (Phonetic Map + TTS + Word Alignment)
        voiceover_path = episode_dir / "audio" / "voiceover.mp3"
        alignment_path = episode_dir / "alignment.json"
        if force_stage == "audio" or not (
            state.is_completed("audio", alignment_path) and voiceover_path.exists()
        ):
            storyboard = await run_audio(
                storyboard=storyboard,
                episode_dir=episode_dir,
                settings=settings,
                mock=mock,
            )
            state.mark_completed(
                "audio",
                output_path=alignment_path,
                meta={
                    "duration_sec": storyboard.audio.duration_sec,
                    "words": len(storyboard.audio.words),
                },
            )
        else:
            logger.info("[audio] Checkpoint hit — reusing %s", alignment_path)
            storyboard = Storyboard.model_validate_json(storyboard_path.read_text(encoding="utf-8"))

        # Stage 4: Visuals (fal.ai or crisp editorial mock PNGs)
        all_images_exist = all(
            (episode_dir / s.image_path).exists() for s in storyboard.scenes if s.image_path
        )
        if force_stage == "visuals" or not (
            state.is_completed("visuals") and all_images_exist
        ):
            storyboard = await run_visuals(
                storyboard=storyboard,
                episode_dir=episode_dir,
                settings=settings,
                mock=mock,
            )
            state.mark_completed(
                "visuals",
                output_path=episode_dir / "images",
                meta={"images": len(storyboard.scenes)},
            )
        else:
            logger.info("[visuals] Checkpoint hit — reusing cached scene images")

        # Stage 5: Render MP4 + Thumbnail PNG in Remotion
        final_mp4 = episode_dir / "final.mp4"
        thumbnail_png = episode_dir / "thumbnail.png"
        if force_stage == "render" or not (
            state.is_completed("render", final_mp4) and thumbnail_png.exists()
        ):
            final_mp4, thumbnail_png = run_render(
                storyboard=storyboard,
                episode_dir=episode_dir,
                settings=settings,
            )
            state.mark_completed(
                "render",
                output_path=final_mp4,
                meta={"thumbnail": thumbnail_png.name},
            )
        else:
            logger.info("[render] Checkpoint hit — reusing %s", final_mp4)

        # Stage 6: YouTube Upload
        if skip_upload:
            logger.info("[publish] --skip-upload set; leaving video local at %s", final_mp4)
            state.mark_skipped("publish", reason="skip_upload")
            if not mock:
                active_store.transition_status(persona.slug, PersonaStatus.RENDERED, force=True)
        elif force_stage == "publish" or not state.is_completed("publish"):
            video_id = run_publish(
                storyboard=storyboard,
                video_path=final_mp4,
                thumbnail_path=thumbnail_png,
                settings=settings,
                mock=mock,
            )
            state.mark_completed("publish", meta={"youtube_id": video_id})
            if not mock:
                active_store.transition_status(
                    persona.slug,
                    PersonaStatus.UPLOADED,
                    youtube_id=video_id,
                    force=True,
                )
        else:
            logger.info("[publish] Checkpoint hit — already uploaded")

        logger.info("=== Completed episode '%s' successfully ===", episode_slug)
        return 0

    except Exception as exc:
        logger.exception("Pipeline failed for '%s': %s", episode_slug, exc)
        if not mock:
            active_store.transition_status(persona.slug, PersonaStatus.FAILED, force=True)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m pipeline.run_daily",
        description="Automated daily YouTube storytelling pipeline for Indian personas.",
    )
    parser.add_argument(
        "--persona",
        type=str,
        default=None,
        help="Persona slug from SQLite DB or personas.csv fallback. Defaults to next pending.",
    )
    parser.add_argument(
        "--db-url",
        type=str,
        default=None,
        help="Optional SQLite DB URL/path (e.g. sqlite:///episodes/queue.db). Defaults to DATABASE_URL or CSV.",
    )
    parser.add_argument(
        "--csv-path",
        type=str,
        default=None,
        help="Path to local fallback CSV queue (default: personas.csv).",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Run zero-cost end-to-end mock mode (5-scene, 15s Verghese Kurien video).",
    )
    parser.add_argument(
        "--skip-upload",
        action="store_true",
        help="Render MP4 and thumbnail locally without uploading to YouTube.",
    )
    parser.add_argument(
        "--max-scenes",
        type=int,
        default=45,
        help="Maximum scenes for storyboard generation (default: 45).",
    )
    parser.add_argument(
        "--estimate-cost",
        action="store_true",
        help="Print itemized USD cost estimate for the current config and exit.",
    )
    parser.add_argument(
        "--list-personas",
        action="store_true",
        help="List all personas from SQLite DB and/or local CSV fallback and exit.",
    )
    parser.add_argument(
        "--force-stage",
        choices=["research", "script", "audio", "visuals", "render", "publish"],
        default=None,
        help="Force re-running a specific stage even if checkpointed.",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    exit_code = asyncio.run(
        execute_pipeline(
            persona_slug=args.persona,
            mock=args.mock,
            skip_upload=args.skip_upload,
            max_scenes=args.max_scenes,
            estimate_only=args.estimate_cost,
            list_personas=args.list_personas,
            force_stage=args.force_stage,
            db_path=args.db_url,
            csv_path=args.csv_path,
        )
    )
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
