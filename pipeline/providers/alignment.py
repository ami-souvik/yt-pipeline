"""Word-level timestamp extraction (faster-whisper local, OpenAI Whisper API, proportional)."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

import httpx

from pipeline.config import Settings
from pipeline.models import AlignmentOutput, Scene, WordTimestamp

logger = logging.getLogger(__name__)


def probe_audio_duration(audio_path: Path) -> float | None:
    """Use ffprobe to measure exact audio duration in seconds."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not audio_path.exists():
        return None
    try:
        res = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(audio_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        val = float(res.stdout.strip())
        return val if val > 0 else None
    except Exception:
        return None


def align_proportional_by_scenes(
    scenes: list[Scene],
    total_duration_sec: float,
) -> AlignmentOutput:
    """Deterministic proportional word alignment synced to exact scene windows."""
    words: list[WordTimestamp] = []
    if not scenes:
        return AlignmentOutput(provider="proportional", duration_sec=total_duration_sec, words=[])

    # If scenes already have realistic non-overlapping timings matching duration, keep them;
    # otherwise distribute proportionally by word count.
    word_counts = [max(1, len(s.narration_text.split())) for s in scenes]
    total_words = sum(word_counts)
    existing_end = scenes[-1].end_sec

    use_existing = (
        abs(existing_end - total_duration_sec) < 0.75
        and all(s.end_sec > s.start_sec for s in scenes)
    )

    cursor = 0.0
    for idx, scene in enumerate(scenes):
        tokens = [t for t in scene.narration_text.split() if t]
        if not tokens:
            continue

        if use_existing:
            s_start = scene.start_sec
            s_end = scene.end_sec
        else:
            share = total_duration_sec * (word_counts[idx] / total_words)
            s_start = cursor
            s_end = total_duration_sec if idx == len(scenes) - 1 else cursor + share
            cursor = s_end

        span = max(0.2, s_end - s_start)
        # Small breathing padding at scene edges so active word transitions look crisp.
        pad = min(0.08, span * 0.04)
        usable = max(0.1, span - 2 * pad)
        weights = [max(1, len(tok.strip(".,!?;:\"'"))) for tok in tokens]
        w_sum = sum(weights)

        wt = s_start + pad
        for tok, w in zip(tokens, weights):
            dur = usable * (w / w_sum)
            w_end = min(s_end, wt + dur)
            words.append(
                WordTimestamp(
                    word=tok,
                    start=round(wt, 3),
                    end=round(max(wt + 0.02, w_end), 3),
                )
            )
            wt = w_end

    return AlignmentOutput(
        provider="proportional",
        duration_sec=round(total_duration_sec, 3),
        words=words,
    )


def _align_faster_whisper(audio_path: Path, model_size: str) -> AlignmentOutput:
    from faster_whisper import WhisperModel

    logger.info("[alignment] Running local faster-whisper (%s)...", model_size)
    model = WhisperModel(model_size, device="auto", compute_type="int8")
    segments, info = model.transcribe(str(audio_path), word_timestamps=True)
    words: list[WordTimestamp] = []
    for seg in segments:
        for w in seg.words or []:
            token = w.word.strip()
            if not token:
                continue
            words.append(
                WordTimestamp(
                    word=token,
                    start=round(float(w.start), 3),
                    end=round(max(float(w.start) + 0.01, float(w.end)), 3),
                )
            )
    duration = float(info.duration or (words[-1].end if words else 1.0))
    return AlignmentOutput(
        provider=f"faster_whisper:{model_size}",
        duration_sec=round(duration, 3),
        words=words,
    )


async def _align_openai_whisper(audio_path: Path, api_key: str) -> AlignmentOutput:
    if not api_key:
        raise ValueError("OPENAI_API_KEY is required for openai_whisper alignment.")
    logger.info("[alignment] Calling OpenAI Whisper API for word timestamps...")
    async with httpx.AsyncClient(timeout=180.0) as client:
        with audio_path.open("rb") as fh:
            resp = await client.post(
                "https://api.openai.com/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {api_key}"},
                files={"file": (audio_path.name, fh, "audio/mpeg")},
                data={
                    "model": "whisper-1",
                    "response_format": "verbose_json",
                    "timestamp_granularities[]": "word",
                },
            )
            resp.raise_for_status()
            data = resp.json()

    words = [
        WordTimestamp(
            word=str(w["word"]).strip(),
            start=round(float(w["start"]), 3),
            end=round(max(float(w["start"]) + 0.01, float(w["end"])), 3),
        )
        for w in (data.get("words") or [])
        if str(w.get("word", "")).strip()
    ]
    duration = float(data.get("duration") or (words[-1].end if words else 1.0))
    return AlignmentOutput(
        provider="openai_whisper",
        duration_sec=round(duration, 3),
        words=words,
    )


async def align_audio(
    *,
    audio_path: Path,
    scenes: list[Scene],
    settings: Settings,
    mock: bool = False,
    target_duration_sec: float | None = None,
) -> AlignmentOutput:
    """Produce word-level timestamps using the configured provider with safe fallback."""
    probed = probe_audio_duration(audio_path)
    duration = target_duration_sec or probed or (scenes[-1].end_sec if scenes else 15.0)

    if mock or settings.alignment_provider == "proportional":
        return align_proportional_by_scenes(scenes, duration)

    if settings.alignment_provider == "openai_whisper":
        return await _align_openai_whisper(audio_path, settings.openai_api_key)

    try:
        return _align_faster_whisper(audio_path, settings.whisper_model_size)
    except ImportError:
        logger.warning(
            "[alignment] faster-whisper not installed; falling back to proportional alignment. "
            "Install with: uv pip install '.[whisper]'"
        )
        return align_proportional_by_scenes(scenes, duration)
