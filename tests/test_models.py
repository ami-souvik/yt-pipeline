"""Unit tests for Pydantic storyboard schema validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from pipeline.models import AudioMeta, Chapter, OverlayData, Scene, Storyboard, WordTimestamp
from pipeline.stages.script import build_mock_storyboard


def test_mock_storyboard_passes_schema() -> None:
    sb = build_mock_storyboard("verghese-kurien-mock", "Verghese Kurien")
    assert sb.episode_id == "verghese-kurien-mock"
    assert len(sb.scenes) == 5
    assert sb.scenes[-1].end_sec == 15.0
    layouts = {s.layout for s in sb.scenes}
    assert layouts == {
        "full_bleed",
        "split_screen",
        "timeline",
        "stat_callout",
        "quote_bubble",
    }


def test_scene_rejects_invalid_timing() -> None:
    with pytest.raises(ValidationError):
        Scene(
            id="bad_time",
            chapter_index=0,
            start_sec=5.0,
            end_sec=4.0,
            narration_text="Invalid timing test",
            layout="full_bleed",
            image_prompt="Prompt",
        )


def test_stat_callout_requires_overlay_fields() -> None:
    with pytest.raises(ValidationError):
        Scene(
            id="missing_stat",
            chapter_index=0,
            start_sec=0.0,
            end_sec=3.0,
            narration_text="Missing stat overlay",
            layout="stat_callout",
            image_prompt="Prompt",
            overlay_data=OverlayData(stat_value="#1"),
        )


def test_timeline_requires_year_and_milestone() -> None:
    with pytest.raises(ValidationError):
        Scene(
            id="missing_timeline",
            chapter_index=0,
            start_sec=0.0,
            end_sec=3.0,
            narration_text="Missing milestone",
            layout="timeline",
            image_prompt="Prompt",
            overlay_data=OverlayData(year="1970"),
        )


def test_quote_bubble_requires_speaker_and_quote() -> None:
    with pytest.raises(ValidationError):
        Scene(
            id="missing_quote",
            chapter_index=0,
            start_sec=0.0,
            end_sec=3.0,
            narration_text="Missing quote",
            layout="quote_bubble",
            image_prompt="Prompt",
            overlay_data=OverlayData(speaker="Kurien"),
        )


def test_split_screen_requires_both_labels() -> None:
    with pytest.raises(ValidationError):
        Scene(
            id="missing_split",
            chapter_index=0,
            start_sec=0.0,
            end_sec=3.0,
            narration_text="Missing right label",
            layout="split_screen",
            image_prompt="Prompt",
            overlay_data=OverlayData(left_label="OLD"),
        )


def test_word_timestamp_order_validation() -> None:
    with pytest.raises(ValidationError):
        WordTimestamp(word="India", start=2.0, end=1.5)


def test_storyboard_rejects_out_of_bounds_chapter_index() -> None:
    with pytest.raises(ValidationError):
        Storyboard(
            episode_id="ep1",
            persona_name="Test",
            title="Test Video",
            description="Desc",
            tags=["test"],
            thumbnail_hook_text="TEST HOOK",
            chapters=[Chapter(title="Only Chapter", start_sec=0.0)],
            audio=AudioMeta(voiceover_path="audio/vo.mp3", duration_sec=3.0),
            scenes=[
                Scene(
                    id="s1",
                    chapter_index=2,
                    start_sec=0.0,
                    end_sec=3.0,
                    narration_text="Hello",
                    layout="full_bleed",
                    image_prompt="Prompt",
                )
            ],
        )
