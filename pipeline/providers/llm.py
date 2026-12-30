"""Abstract LLMClient interface with Gemini 2.5 Flash and Mock implementations."""

from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any

import httpx

from pipeline.config import Settings

logger = logging.getLogger(__name__)


class LLMClient(ABC):
    """Minimal swappable LLM interface for script generation and fact-checking."""

    @abstractmethod
    async def generate_text(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        temperature: float = 0.7,
        max_tokens: int = 8192,
    ) -> str:
        """Return plain text completion."""

    async def generate_json(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        temperature: float = 0.3,
        max_tokens: int = 16384,
    ) -> dict[str, Any]:
        """Request strict JSON completion and parse robustly."""
        raw = await self.generate_text(
            prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return _extract_json(raw)


def _repair_json_text(text: str) -> str:
    """Apply conservative repairs for common LLM JSON formatting quirks."""
    # Replace smart/curly quotes used accidentally outside or around strings
    cleaned = text.replace("\u201c", '"').replace("\u201d", '"')
    # Remove trailing commas before } or ]
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    # Remove JS-style line comments if emitted
    cleaned = re.sub(r"(?m)^\s*//.*$", "", cleaned)
    # Quote simple unquoted object keys after { or , (e.g. { foo: "bar" })
    cleaned = re.sub(r'([{\[,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:', r'\1"\2":', cleaned)
    return cleaned


def _extract_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    # Attempt 1: strict parse
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as first_err:
        # Attempt 2: extract outermost {...} object
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        candidate = match.group(0) if match else text
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            # Attempt 3: conservative repair (trailing commas / unquoted keys / comments)
            repaired = _repair_json_text(candidate)
            try:
                parsed = json.loads(repaired)
            except json.JSONDecodeError as final_err:
                pos = final_err.pos
                snippet = candidate[max(0, pos - 120) : min(len(candidate), pos + 120)]
                raise ValueError(
                    f"LLM returned invalid JSON ({final_err.msg} at line {final_err.lineno}, "
                    f"col {final_err.colno}). Context:\n...{snippet}..."
                ) from first_err

    if not isinstance(parsed, dict):
        raise ValueError("Expected top-level JSON object from LLM.")
    return parsed


class GeminiLLMClient(LLMClient):
    """Google Gemini REST API client via async httpx (supports model swapping via env)."""

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when using GeminiLLMClient.")
        self.api_key = api_key
        self.model = model

    def _headers(self) -> dict[str, str]:
        # Pass API key via header so httpx INFO logs never leak the secret in query URLs.
        return {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }

    def _extract_candidate_text(self, data: dict[str, Any]) -> tuple[str, str]:
        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError(f"Gemini returned no candidates: {data}")
        cand = candidates[0]
        finish_reason = str(cand.get("finishReason") or "UNKNOWN")
        parts = cand.get("content", {}).get("parts") or []
        text = "".join(str(p.get("text", "")) for p in parts if not p.get("thought"))
        return text, finish_reason

    async def generate_text(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        temperature: float = 0.7,
        max_tokens: int = 8192,
    ) -> str:
        url = f"{self.BASE_URL}/{self.model}:generateContent"
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            data = resp.json()

        text, finish_reason = self._extract_candidate_text(data)
        if finish_reason == "MAX_TOKENS":
            logger.warning("[llm] Gemini text output hit MAX_TOKENS (%d).", max_tokens)
        return text

    async def _post_json(
        self,
        prompt: str,
        *,
        system_prompt: str,
        temperature: float,
        max_tokens: int,
    ) -> tuple[str, str]:
        url = f"{self.BASE_URL}/{self.model}:generateContent"
        gen_config: dict[str, Any] = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
        }
        # Disable internal thinking tokens on Gemini 2.5 JSON structuring so the full
        # token budget produces valid, untruncated JSON quickly.
        if "2.5" in self.model:
            gen_config["thinkingConfig"] = {"thinkingBudget": 0}

        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": gen_config,
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        async with httpx.AsyncClient(timeout=180.0) as client:
            resp = await client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            data = resp.json()

        return self._extract_candidate_text(data)

    async def generate_json(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        temperature: float = 0.3,
        max_tokens: int = 16384,
    ) -> dict[str, Any]:
        last_err: Exception | None = None
        last_raw = ""
        for attempt in range(1, 3):
            cur_prompt = prompt
            if attempt == 2:
                cur_prompt = (
                    "Your previous response was invalid or truncated JSON.\n"
                    f"Error: {last_err}\n"
                    "Return ONLY strictly valid, complete, minified JSON (double-quoted keys, "
                    "no trailing commas, no markdown fences, concise image_prompt strings).\n\n"
                    + prompt
                )
            text, finish_reason = await self._post_json(
                cur_prompt,
                system_prompt=system_prompt,
                temperature=temperature if attempt == 1 else 0.1,
                max_tokens=max_tokens,
            )
            last_raw = text
            if finish_reason == "MAX_TOKENS":
                logger.warning(
                    "[llm] Gemini JSON output hit MAX_TOKENS (%d) on attempt %d/2.",
                    max_tokens,
                    attempt,
                )
            try:
                return _extract_json(text)
            except ValueError as exc:
                last_err = exc
                logger.warning(
                    "[llm] JSON parse failed on attempt %d/2 (%s); %s",
                    attempt,
                    exc,
                    "retrying once with strict JSON instruction..." if attempt == 1 else "giving up.",
                )

        raise ValueError(f"{last_err}\nRaw tail: ...{last_raw[-300:]}")


class MockLLMClient(LLMClient):
    """Zero-cost deterministic mock LLM client for testing."""

    async def generate_text(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        temperature: float = 0.7,
        max_tokens: int = 8192,
    ) -> str:
        return "Mock storytelling script generated offline."


def build_llm_client(settings: Settings, *, mock: bool = False) -> LLMClient:
    if mock or settings.llm_provider == "mock":
        return MockLLMClient()
    return GeminiLLMClient(api_key=settings.gemini_api_key, model=settings.gemini_model)
