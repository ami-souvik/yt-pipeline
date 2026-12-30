"""Unit tests for the phonetic_map.json TTS preprocessor."""

from __future__ import annotations

from pipeline.phonetic import apply_phonetic_map, load_phonetic_map


def test_phonetic_map_loads_indian_terms() -> None:
    mapping = load_phonetic_map()
    assert "Verghese Kurien" in mapping
    assert "Amul" in mapping
    assert "Gujarat" in mapping


def test_longest_phrase_matches_before_substring() -> None:
    text = "Verghese Kurien transformed Amul in Anand, Gujarat."
    out = apply_phonetic_map(text)
    assert "Var-geese Coo-ree-en" in out
    assert "Ah-mool" in out
    assert "Ah-nund" in out
    assert "Goo-jah-raht" in out
    # Original phrase should not double-replace
    assert "Verghese Coo-ree-en" not in out


def test_case_insensitive_and_word_boundary_safe() -> None:
    mapping = {"Amul": "Ah-mool", "Kurien": "Coo-ree-en", "Pune": "Poo-nay"}
    text = "amul's story in pune, not amulet or opulence."
    out = apply_phonetic_map(text, phonetic_map=mapping)
    assert out == "Ah-mool's story in Poo-nay, not amulet or opulence."


def test_empty_input_and_empty_map() -> None:
    assert apply_phonetic_map("", phonetic_map={"Amul": "Ah-mool"}) == ""
    assert apply_phonetic_map("Hello India", phonetic_map={}) == "Hello India"
