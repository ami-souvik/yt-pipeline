"""Strict Pydantic v2 data contracts shared with /renderer/src/types.ts."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class PersonaCategory(str, Enum):
    BUSINESS = "Business"
    SCIENCE = "Science"
    SOCIAL_REFORM = "Social Reform"
    ARTS = "Arts"
    HISTORY = "History"


class PersonaStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    RENDERED = "rendered"
    UPLOADED = "uploaded"
    FAILED = "failed"


SceneLayout = Literal[
    "full_bleed",
    "split_screen",
    "stat_callout",
    "timeline",
    "quote_bubble",
]

MotionType = Literal[
    "zoom_in",
    "zoom_out",
    "pan_left",
    "pan_right",
]

SfxType = Literal["whoosh", "pop", "ding", "typewriter"]


class SourceCitation(BaseModel):
    title: str
    url: str
    snippet: str = ""
    score: float | None = None


class ResearchPacket(BaseModel):
    slug: str
    persona_name: str
    summary: str
    biography_points: list[str] = Field(default_factory=list)
    turning_points: list[str] = Field(default_factory=list)
    verified_facts: list[str] = Field(default_factory=list)
    controversies: list[str] = Field(default_factory=list)
    sources: list[SourceCitation] = Field(default_factory=list)
    researched_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class Chapter(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    start_sec: float = Field(ge=0.0)


class WordTimestamp(BaseModel):
    word: str = Field(min_length=1)
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)

    @model_validator(mode="after")
    def validate_order(self) -> WordTimestamp:
        if self.end < self.start:
            raise ValueError(f"Word end ({self.end}) must be >= start ({self.start})")
        return self


class AudioMeta(BaseModel):
    voiceover_path: str
    duration_sec: float = Field(gt=0.0)
    bgm_path: str = "bgm/editorial_loop.wav"
    words: list[WordTimestamp] = Field(default_factory=list)


class StatCalloutOverlay(BaseModel):
    stat_value: str
    stat_label: str
    subtext: str | None = None


class TimelineOverlay(BaseModel):
    year: str
    milestone: str
    detail: str | None = None


class QuoteBubbleOverlay(BaseModel):
    speaker: str
    quote: str


class SplitScreenOverlay(BaseModel):
    left_label: str
    right_label: str
    left_detail: str | None = None
    right_detail: str | None = None


class FullBleedOverlay(BaseModel):
    caption_tag: str | None = None
    highlight_text: str | None = None


class OverlayData(BaseModel):
    """Unified optional overlay payload matching TS OverlayData interface."""

    stat_value: str | None = None
    stat_label: str | None = None
    subtext: str | None = None
    year: str | None = None
    milestone: str | None = None
    detail: str | None = None
    speaker: str | None = None
    quote: str | None = None
    left_label: str | None = None
    right_label: str | None = None
    left_detail: str | None = None
    right_detail: str | None = None
    caption_tag: str | None = None
    highlight_text: str | None = None


class Scene(BaseModel):
    id: str = Field(min_length=1)
    chapter_index: int = Field(ge=0)
    start_sec: float = Field(ge=0.0)
    end_sec: float = Field(gt=0.0)
    narration_text: str = Field(min_length=1)
    layout: SceneLayout
    image_prompt: str = Field(min_length=1)
    image_path: str = ""
    motion: MotionType = "zoom_in"
    overlay_data: OverlayData | None = None
    sfx: SfxType | None = None

    @model_validator(mode="after")
    def validate_timing_and_overlay(self) -> Scene:
        if self.end_sec <= self.start_sec:
            raise ValueError(
                f"Scene {self.id}: end_sec ({self.end_sec}) must be > start_sec ({self.start_sec})"
            )
        if self.layout == "stat_callout":
            if not self.overlay_data or not self.overlay_data.stat_value or not self.overlay_data.stat_label:
                raise ValueError(
                    f"Scene {self.id}: stat_callout requires overlay_data.stat_value and stat_label"
                )
        elif self.layout == "timeline":
            if not self.overlay_data or not self.overlay_data.year or not self.overlay_data.milestone:
                raise ValueError(
                    f"Scene {self.id}: timeline requires overlay_data.year and milestone"
                )
        elif self.layout == "quote_bubble":
            if not self.overlay_data or not self.overlay_data.speaker or not self.overlay_data.quote:
                raise ValueError(
                    f"Scene {self.id}: quote_bubble requires overlay_data.speaker and quote"
                )
        elif self.layout == "split_screen":
            if not self.overlay_data or not self.overlay_data.left_label or not self.overlay_data.right_label:
                raise ValueError(
                    f"Scene {self.id}: split_screen requires overlay_data.left_label and right_label"
                )
        return self


class Storyboard(BaseModel):
    episode_id: str = Field(min_length=1)
    persona_name: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    thumbnail_hook_text: str = Field(min_length=1, max_length=60)
    chapters: list[Chapter] = Field(min_length=1)
    audio: AudioMeta
    scenes: list[Scene] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_chapters_and_scenes(self) -> Storyboard:
        max_chapter_idx = len(self.chapters) - 1
        for scene in self.scenes:
            if scene.chapter_index > max_chapter_idx:
                raise ValueError(
                    f"Scene {scene.id}: chapter_index {scene.chapter_index} out of bounds "
                    f"(0..{max_chapter_idx})"
                )
        return self


class StageRecord(BaseModel):
    status: Literal["pending", "completed", "failed", "skipped"] = "pending"
    completed_at: str | None = None
    output_path: str | None = None
    error: str | None = None
    meta: dict[str, object] = Field(default_factory=dict)


class EpisodeState(BaseModel):
    episode_id: str
    slug: str
    persona_name: str
    mock: bool = False
    stages: dict[str, StageRecord] = Field(default_factory=dict)
    updated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class AlignmentOutput(BaseModel):
    provider: str
    duration_sec: float = Field(gt=0.0)
    words: list[WordTimestamp] = Field(default_factory=list)
