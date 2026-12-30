"""Central configuration, locked editorial style guide, and cost estimator."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EPISODES_DIR = PROJECT_ROOT / "episodes"
ASSETS_DIR = PROJECT_ROOT / "assets"
RENDERER_DIR = PROJECT_ROOT / "renderer"
DEFAULT_DB_PATH = EPISODES_DIR / "queue.db"
DEFAULT_CSV_PATH = PROJECT_ROOT / "personas.csv"
PHONETIC_MAP_PATH = Path(__file__).resolve().parent / "phonetic_map.json"

# Locked 2D editorial flat-vector style guide for visual consistency across every scene.
STYLE_PROMPT = (
    "2D flat-vector editorial cartoon illustration in the style of Crayon Capital and "
    "modern newspaper explainer art, bold clean charcoal ink outlines, warm cream and "
    "muted slate color palette with terracotta, mustard gold, and teal accents, "
    "subtle paper grain texture, expressive simplified geometric characters, clean negative space, "
    "16:9 widescreen composition, crisp professional vector graphics, no text overlays"
)

NEGATIVE_PROMPT = (
    "photorealistic, 3d render, octane render, anime, manga, watermark, signature, "
    "text, letters, typography, subtitles, speech bubbles, blurry, distorted hands, "
    "extra limbs, neon cyberpunk, dark horror, low resolution, jpeg artifacts"
)


class Settings(BaseSettings):
    """Environment-backed runtime settings."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Topic Queue (leave DATABASE_URL blank to use local personas.csv)
    database_url: str = ""
    csv_queue_path: str = str(DEFAULT_CSV_PATH)

    # Research
    # Options: auto (Tavily if key set, else free open-source fallback), tavily, opensource, wikipedia, mock
    research_provider: Literal["auto", "tavily", "opensource", "wikipedia", "mock"] = "auto"
    tavily_api_key: str = ""

    # LLM
    llm_provider: Literal["gemini", "mock"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # TTS
    tts_provider: Literal["edge", "openai", "elevenlabs", "mock"] = "edge"
    edge_tts_voice: str = "en-IN-PrabhatNeural"
    openai_api_key: str = ""
    openai_tts_model: str = "tts-1"
    openai_tts_voice: str = "onyx"
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "pNInz6obpgDQGcFmaJgB"
    elevenlabs_model_id: str = "eleven_turbo_v2_5"

    # Alignment
    alignment_provider: Literal["faster_whisper", "openai_whisper", "proportional"] = (
        "faster_whisper"
    )
    whisper_model_size: str = "base"

    # Visuals
    # Options: auto (fal.ai if FAL_KEY set, else local Pillow flat-vector editorial art), fal, local
    image_provider: Literal["auto", "fal", "local"] = "auto"
    fal_key: str = ""
    fal_model: str = "fal-ai/flux/schnell"
    fal_image_width: int = 1344
    fal_image_height: int = 768
    fal_max_concurrency: int = Field(default=5, ge=1, le=10)

    # YouTube Data API v3
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_refresh_token: str = ""
    youtube_privacy_status: Literal["unlisted", "private", "public"] = "unlisted"
    youtube_category_id: str = "27"

    # Pipeline defaults
    default_max_scenes: int = 45
    remotion_chrome_path: str = ""
    log_level: str = "INFO"


def estimate_episode_cost(
    scenes: int,
    words: int = 1300,
    *,
    research_provider: str = "auto",
    has_tavily_key: bool = True,
    image_provider: str = "auto",
    has_fal_key: bool = True,
    llm_model: str = "gemini-2.5-flash",
    tts_provider: str = "edge",
    fal_model: str = "fal-ai/flux/schnell",
    alignment_provider: str = "faster_whisper",
    mock: bool = False,
) -> dict[str, float]:
    """Return itemized estimated USD cost for one episode."""
    if mock:
        return {
            "research_tavily": 0.0,
            "llm_script_and_factcheck": 0.0,
            "tts_voiceover": 0.0,
            "alignment": 0.0,
            "visuals_fal": 0.0,
            "render_and_upload": 0.0,
            "total": 0.0,
        }

    # Tavily: ~4 search queries per episode (~$0.005-$0.008/query); open-source fallback is free
    use_tavily = research_provider == "tavily" or (research_provider == "auto" and has_tavily_key)
    research_cost = 0.032 if use_tavily else 0.0

    # LLM 2-pass cost (script + fact-check/storyboard)
    if "pro" in llm_model.lower():
        llm_cost = 0.14
    else:
        llm_cost = 0.025  # Gemini 2.5 Flash ~15k input + ~6k output tokens

    # TTS cost (~7,800 chars for ~1,300 words)
    chars = words * 6.0
    if tts_provider == "elevenlabs":
        tts_cost = (chars / 1000.0) * 0.11  # Turbo v2.5 effective tier
    elif tts_provider == "openai":
        tts_cost = (chars / 1000.0) * 0.015  # tts-1 $15/1M chars
    else:
        tts_cost = 0.0  # edge-tts

    # Alignment cost (~9 min audio)
    est_minutes = max(0.25, words / 145.0)
    if alignment_provider == "openai_whisper":
        align_cost = est_minutes * 0.006
    else:
        align_cost = 0.0  # local faster-whisper

    # fal.ai Flux cost (~1.03 MP per 1344x768 image); local Pillow fallback is free
    use_fal = image_provider == "fal" or (image_provider == "auto" and has_fal_key)
    per_image = (0.026 if "dev" in fal_model.lower() else 0.0032) if use_fal else 0.0
    visuals_cost = scenes * per_image

    total = research_cost + llm_cost + tts_cost + align_cost + visuals_cost
    return {
        "research_tavily": round(research_cost, 4),
        "llm_script_and_factcheck": round(llm_cost, 4),
        "tts_voiceover": round(tts_cost, 4),
        "alignment": round(align_cost, 4),
        "visuals_fal": round(visuals_cost, 4),
        "render_and_upload": 0.0,
        "total": round(total, 4),
    }


def get_settings() -> Settings:
    return Settings()
