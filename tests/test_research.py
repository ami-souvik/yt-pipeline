"""Unit tests for open-source research fallback helpers and auto routing."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from pipeline.config import Settings
from pipeline.models import ResearchPacket, SourceCitation
from pipeline.stages.research import _split_wiki_sections, _unwrap_ddg_url, run_research


def test_split_wiki_sections_and_ddg_unwrap() -> None:
    raw = (
        "Intro sentence here.\n"
        "== Early life ==\nBorn in Kozhikode in 1921.\n"
        "== Legacy ==\nBuilt the White Revolution.\n"
    )
    sections = _split_wiki_sections(raw)
    assert "Intro sentence" in sections["lead"]
    assert "Kozhikode" in sections["early life"]
    assert "White Revolution" in sections["legacy"]

    ddg_href = "//duckduckgo.com/l/?uddg=https%3A%2F%2Famul.com%2Fm%2Fdr-v-kurien&rut=abc"
    assert _unwrap_ddg_url(ddg_href) == "https://amul.com/m/dr-v-kurien"


@pytest.mark.asyncio
async def test_auto_mode_uses_opensource_when_no_tavily_key(tmp_path: Path) -> None:
    fake_packet = ResearchPacket(
        slug="verghese-kurien",
        persona_name="Verghese Kurien",
        summary="Open-source summary",
        sources=[SourceCitation(title="Wiki", url="https://en.wikipedia.org/wiki/Verghese_Kurien")],
    )
    settings = Settings(research_provider="auto", tavily_api_key="")
    with patch(
        "pipeline.stages.research._run_opensource_research",
        new=AsyncMock(return_value=fake_packet),
    ) as mock_os:
        packet = await run_research(
            slug="verghese-kurien",
            persona_name="Verghese Kurien",
            angle_hint="Amul",
            episode_dir=tmp_path,
            settings=settings,
            mock=False,
        )
    mock_os.assert_awaited_once()
    assert packet.summary == "Open-source summary"
    assert (tmp_path / "research.json").exists()


@pytest.mark.asyncio
async def test_auto_mode_falls_back_when_tavily_fails(tmp_path: Path) -> None:
    fake_packet = ResearchPacket(
        slug="ratan-tata",
        persona_name="Ratan Tata",
        summary="Fallback summary",
        sources=[SourceCitation(title="Wiki", url="https://en.wikipedia.org/wiki/Ratan_Tata")],
    )
    settings = Settings(research_provider="auto", tavily_api_key="tvly-bad-key")
    with (
        patch(
            "pipeline.stages.research._run_tavily_research",
            new=AsyncMock(side_effect=RuntimeError("429 Too Many Requests")),
        ) as mock_tavily,
        patch(
            "pipeline.stages.research._run_opensource_research",
            new=AsyncMock(return_value=fake_packet),
        ) as mock_os,
    ):
        packet = await run_research(
            slug="ratan-tata",
            persona_name="Ratan Tata",
            angle_hint="Tata Group",
            episode_dir=tmp_path,
            settings=settings,
            mock=False,
        )
    mock_tavily.assert_awaited_once()
    mock_os.assert_awaited_once()
    assert packet.summary == "Fallback summary"
