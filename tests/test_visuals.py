"""Unit tests for image provider fallback chain (fal.ai -> local Pillow)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from pipeline.config import Settings, estimate_episode_cost
from pipeline.models import AudioMeta, Chapter, Scene, Storyboard
from pipeline.stages.visuals import run_visuals


def _sample_storyboard(persona_name: str = "Ratan Tata") -> Storyboard:
    return Storyboard(
        episode_id="test-ep",
        persona_name=persona_name,
        title="Test Story",
        description="Test description",
        tags=["test"],
        thumbnail_hook_text="BIG BET",
        chapters=[Chapter(title="Intro", start_sec=0.0)],
        audio=AudioMeta(voiceover_path="audio/vo.mp3", duration_sec=3.0),
        scenes=[
            Scene(
                id="scene_01",
                chapter_index=0,
                start_sec=0.0,
                end_sec=3.0,
                narration_text="A bold industrial vision reshaped modern India.",
                layout="full_bleed",
                image_prompt="Modern Indian steel factory skyline at sunrise",
            )
        ],
    )


@pytest.mark.asyncio
async def test_auto_uses_local_pillow_when_fal_key_missing(tmp_path: Path) -> None:
    sb = _sample_storyboard("Ratan Tata")
    settings = Settings(image_provider="auto", fal_key="")
    await run_visuals(storyboard=sb, episode_dir=tmp_path, settings=settings, mock=False)
    png = tmp_path / "images" / "scene_01.png"
    svg = tmp_path / "images" / "scene_01.svg"
    assert png.exists() and png.stat().st_size > 10_000
    assert svg.exists() and "PORTRAIT" in svg.read_text(encoding="utf-8")
    assert sb.scenes[0].image_path == "images/scene_01.png"


@pytest.mark.asyncio
async def test_auto_falls_back_to_local_pillow_when_fal_fails(tmp_path: Path) -> None:
    sb = _sample_storyboard("Ratan Tata")
    settings = Settings(image_provider="auto", fal_key="fal-bad-key")
    with patch(
        "pipeline.stages.visuals._generate_fal_image",
        new=AsyncMock(side_effect=RuntimeError("401 Unauthorized")),
    ) as mock_fal:
        await run_visuals(storyboard=sb, episode_dir=tmp_path, settings=settings, mock=False)
    mock_fal.assert_awaited_once()
    png = tmp_path / "images" / "scene_01.png"
    assert png.exists() and png.stat().st_size > 10_000


@pytest.mark.asyncio
async def test_fal_provider_requires_key(tmp_path: Path) -> None:
    sb = _sample_storyboard()
    settings = Settings(image_provider="fal", fal_key="")
    with pytest.raises(ValueError, match="FAL_KEY is required"):
        await run_visuals(storyboard=sb, episode_dir=tmp_path, settings=settings, mock=False)


def test_estimate_cost_zero_visuals_without_fal_key() -> None:
    cost = estimate_episode_cost(
        scenes=45,
        research_provider="auto",
        has_tavily_key=False,
        image_provider="auto",
        has_fal_key=False,
    )
    assert cost["research_tavily"] == 0.0
    assert cost["visuals_fal"] == 0.0
    assert cost["total"] == 0.025
