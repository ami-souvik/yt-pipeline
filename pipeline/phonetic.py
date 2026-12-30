"""Phonetic map preprocessor for accurate TTS pronunciation of Indian terms."""

from __future__ import annotations

import json
import re
from pathlib import Path

from pipeline.config import PHONETIC_MAP_PATH


def load_phonetic_map(path: Path = PHONETIC_MAP_PATH) -> dict[str, str]:
    """Load the JSON mapping of term -> phonetic spelling."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("phonetic_map.json must contain a flat JSON object of string pairs.")
    return {str(k): str(v) for k, v in data.items()}


def apply_phonetic_map(
    text: str,
    phonetic_map: dict[str, str] | None = None,
    map_path: Path = PHONETIC_MAP_PATH,
) -> str:
    """Replace whole-word occurrences of Indian names/places/terms with TTS-friendly spellings.

    Matches longer phrases first (e.g. "Verghese Kurien" before "Kurien") and is
    case-insensitive while preserving surrounding punctuation.
    """
    mapping = phonetic_map if phonetic_map is not None else load_phonetic_map(map_path)
    if not mapping or not text:
        return text

    # Sort keys by length descending so multi-word phrases win over substrings.
    sorted_keys = sorted(mapping.keys(), key=len, reverse=True)
    pattern = re.compile(
        r"(?<!\w)(" + "|".join(re.escape(k) for k in sorted_keys) + r")(?!\w)",
        flags=re.IGNORECASE,
    )
    lower_map = {k.lower(): v for k, v in mapping.items()}

    def _replace(match: re.Match[str]) -> str:
        return lower_map[match.group(1).lower()]

    return pattern.sub(_replace, text)
