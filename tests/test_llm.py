"""Unit tests for LLM JSON extraction, repair, and Gemini client header safety."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from pipeline.providers.llm import GeminiLLMClient, _extract_json


def test_extract_json_strips_fences_and_repairs_quirks() -> None:
    raw = """```json
    {
      title: "Ratan Tata",
      scenes: [
        { id: "scene_01", layout: "full_bleed", },
      ],
    }
    ```"""
    parsed = _extract_json(raw)
    assert parsed["title"] == "Ratan Tata"
    assert len(parsed["scenes"]) == 1
    assert parsed["scenes"][0]["id"] == "scene_01"


def test_extract_json_raises_clear_context_on_unrecoverable() -> None:
    with pytest.raises(ValueError, match="LLM returned invalid JSON"):
        _extract_json('{"title": "cut off mid str')


def test_gemini_client_uses_header_not_query_param() -> None:
    client = GeminiLLMClient(api_key="secret-test-key", model="gemini-2.5-flash")
    headers = client._headers()
    assert headers["x-goog-api-key"] == "secret-test-key"


@pytest.mark.asyncio
async def test_gemini_generate_json_retries_once_on_bad_json() -> None:
    client = GeminiLLMClient(api_key="secret-test-key", model="gemini-2.5-flash")
    with patch.object(
        client,
        "_post_json",
        new=AsyncMock(
            side_effect=[
                ('{"broken": [1, 2,', "MAX_TOKENS"),
                ('{"title": "Recovered", "scenes": []}', "STOP"),
            ]
        ),
    ) as mock_post:
        result = await client.generate_json("Return JSON")
    assert mock_post.await_count == 2
    assert result["title"] == "Recovered"
