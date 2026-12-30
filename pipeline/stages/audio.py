"""Stage 3: Phonetic preprocessing, TTS voiceover generation, and word-level alignment."""

from __future__ import annotations

import logging
from pathlib import Path

from pipeline.config import Settings
from pipeline.models import AlignmentOutput, Storyboard
from pipeline.phonetic import apply_phonetic_map
from pipeline.providers.alignment import align_audio, probe_audio_duration
from pipeline.providers.tts import build_tts_provider

logger = logging.getLogger(__name__)


def _sync_scene_timings_from_alignment(
    storyboard: Storyboard,
    alignment: AlignmentOutput,
) -> None:
    """Align scene start_sec/end_sec and chapter start_sec to exact aligned word positions."""
    words = alignment.words
    total_dur = round(alignment.duration_sec, 3)

    if not words:
        return

    # Sequential word-count mapping matches each scene's narration tokens onto aligned words.
    cursor_idx = 0
    total_words = len(words)
    scene_word_counts = [max(1, len(s.narration_text.split())) for s in storyboard.scenes]
    expected_total = max(1, sum(scene_word_counts))

    for i, scene in enumerate(storyboard.scenes):
        if i == 0:
            s_start = 0.0
        else:
            s_start = storyboard.scenes[i - 1].end_sec

        if i == len(storyboard.scenes) - 1:
            s_end = total_dur
        else:
            share = int(round((scene_word_counts[i] / expected_total) * total_words))
            next_idx = min(total_words - 1, max(cursor_idx, cursor_idx + share - 1))
            s_end = min(total_dur - 0.1 * (len(storyboard.scenes) - 1 - i), words[next_idx].end)
            cursor_idx = min(total_words - 1, next_idx + 1)
            if s_end <= s_start:
                s_end = round(s_start + max(0.5, (total_dur - s_start) / (len(storyboard.scenes) - i)), 3)

        scene.start_sec = round(s_start, 3)
        scene.end_sec = round(s_end, 3)

    # Update chapter start timestamps from first scene of each chapter.
    for ch_idx, chapter in enumerate(storyboard.chapters):
        for scene in storyboard.scenes:
            if scene.chapter_index == ch_idx:
                chapter.start_sec = scene.start_sec
                break


async def run_audio(
    *,
    storyboard: Storyboard,
    episode_dir: Path,
    settings: Settings,
    mock: bool = False,
) -> Storyboard:
    """Apply phonetic map, synthesize voiceover, extract word alignment, update storyboard."""
    audio_dir = episode_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    voiceover_path = audio_dir / "voiceover.mp3"
    preprocessed_path = audio_dir / "narration_tts.txt"
    alignment_path = episode_dir / "alignment.json"
    storyboard_path = episode_dir / "storyboard.json"

    raw_narration = "\n\n".join(s.narration_text for s in storyboard.scenes)
    tts_narration = apply_phonetic_map(raw_narration)
    preprocessed_path.write_text(tts_narration, encoding="utf-8")

    target_mock_dur = storyboard.scenes[-1].end_sec if mock else 15.0
    if not voiceover_path.exists():
        tts = build_tts_provider(settings, mock=mock, mock_duration_sec=target_mock_dur)
        logger.info(
            "[audio] Synthesizing narration via %s -> %s",
            tts.__class__.__name__,
            voiceover_path,
        )
        await tts.synthesize(tts_narration, voiceover_path)
    else:
        logger.info("[audio] Reusing cached voiceover: %s", voiceover_path)

    probed_dur = probe_audio_duration(voiceover_path)
    alignment = await align_audio(
        audio_path=voiceover_path,
        scenes=storyboard.scenes,
        settings=settings,
        mock=mock,
        target_duration_sec=target_mock_dur if mock else probed_dur,
    )
    alignment_path.write_text(alignment.model_dump_json(indent=2), encoding="utf-8")

    storyboard.audio.voiceover_path = "audio/voiceover.mp3"
    storyboard.audio.duration_sec = alignment.duration_sec
    storyboard.audio.bgm_path = storyboard.audio.bgm_path or "bgm/editorial_loop.wav"
    storyboard.audio.words = alignment.words

    if not mock:
        _sync_scene_timings_from_alignment(storyboard, alignment)

    storyboard_path.write_text(storyboard.model_dump_json(indent=2), encoding="utf-8")
    logger.info(
        "[audio] Aligned %d words across %.2fs -> %s",
        len(alignment.words),
        alignment.duration_sec,
        alignment_path,
    )
    return storyboard
