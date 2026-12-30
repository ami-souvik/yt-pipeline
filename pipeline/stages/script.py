"""Stage 2: Two-pass storytelling script + fact-checked storyboard generation."""

from __future__ import annotations

import logging
from pathlib import Path

from pipeline.config import STYLE_PROMPT
from pipeline.models import (
    AudioMeta,
    Chapter,
    OverlayData,
    ResearchPacket,
    Scene,
    Storyboard,
)
from pipeline.providers.llm import LLMClient

logger = logging.getLogger(__name__)

SCRIPT_SYSTEM_PROMPT = (
    "You are an elite YouTube documentary scriptwriter in the style of Crayon Capital: "
    "crisp, vivid, hook-driven storytelling with sharp analogies, human stakes, "
    "punchy pacing, and clear cause-and-effect. Every number, date, and claim must come "
    "strictly from the provided research packet."
)

FACTCHECK_SYSTEM_PROMPT = (
    "You are a ruthless documentary fact-checker and storyboard director. "
    "Verify every factual claim, date, and metric against the provided research packet. "
    "Remove or soften any unsupported claim. Return strictly valid JSON matching the requested schema."
)


def build_mock_storyboard(episode_id: str, persona_name: str = "Verghese Kurien") -> Storyboard:
    """Realistic 5-scene, 15.0-second mock episode on Verghese Kurien for $0 testing."""
    scenes = [
        Scene(
            id="scene_01",
            chapter_index=0,
            start_sec=0.0,
            end_sec=3.0,
            narration_text=(
                "The man who turned India into the world's milk superpower hated drinking milk."
            ),
            layout="full_bleed",
            image_prompt=f"Portrait of young engineer rejecting a glass of milk in 1949 Gujarat. {STYLE_PROMPT}",
            image_path="images/scene_01.png",
            motion="zoom_in",
            overlay_data=OverlayData(
                caption_tag="ANAND, 1949",
                highlight_text="The Reluctant Dairy Genius",
            ),
            sfx="whoosh",
        ),
        Scene(
            id="scene_02",
            chapter_index=1,
            start_sec=3.0,
            end_sec=6.0,
            narration_text=(
                "Instead of profit-hungry middlemen, Verghese Kurien handed power to village farmers."
            ),
            layout="split_screen",
            image_prompt=f"Split contrast between middleman trader and united dairy farmers pouring milk cans. {STYLE_PROMPT}",
            image_path="images/scene_02.png",
            motion="pan_left",
            overlay_data=OverlayData(
                left_label="OLD SYSTEM",
                left_detail="Middlemen cut prices",
                right_label="AMUL MODEL",
                right_detail="Farmers own the brand",
            ),
            sfx="pop",
        ),
        Scene(
            id="scene_03",
            chapter_index=1,
            start_sec=6.0,
            end_sec=9.0,
            narration_text=(
                "In 1970, he launched Operation Flood to connect millions of rural producers."
            ),
            layout="timeline",
            image_prompt=f"Vintage Indian dairy milk tanker train rolling across warm sunlit countryside. {STYLE_PROMPT}",
            image_path="images/scene_03.png",
            motion="pan_right",
            overlay_data=OverlayData(
                year="1970",
                milestone="Operation Flood Begins",
                detail="Linking rural farms to major Indian cities",
            ),
            sfx="typewriter",
        ),
        Scene(
            id="scene_04",
            chapter_index=2,
            start_sec=9.0,
            end_sec=12.0,
            narration_text=(
                "By 1998, India produced over 70 million tons of milk, beating America."
            ),
            layout="stat_callout",
            image_prompt=f"Rising upward bar chart made of clean cream milk bottles beside silhouette of India map. {STYLE_PROMPT}",
            image_path="images/scene_04.png",
            motion="zoom_out",
            overlay_data=OverlayData(
                stat_value="#1",
                stat_label="Global Milk Producer",
                subtext="Overtaking the USA in 1998",
            ),
            sfx="ding",
        ),
        Scene(
            id="scene_05",
            chapter_index=2,
            start_sec=12.0,
            end_sec=15.0,
            narration_text=(
                "True development is not just about factories. It is about empowering people."
            ),
            layout="quote_bubble",
            image_prompt=f"Warm editorial portrait of elderly Verghese Kurien smiling beside proud village dairy farmers. {STYLE_PROMPT}",
            image_path="images/scene_05.png",
            motion="zoom_in",
            overlay_data=OverlayData(
                speaker="VERGHESE KURIEN",
                quote="India's place in the sun would come from the partnership between wisdom and courage.",
            ),
            sfx="whoosh",
        ),
    ]

    chapters = [
        Chapter(title="The Reluctant Engineer", start_sec=0.0),
        Chapter(title="Building the Amul Revolution", start_sec=3.0),
        Chapter(title="World's #1 Milk Nation", start_sec=9.0),
    ]

    return Storyboard(
        episode_id=episode_id,
        persona_name=persona_name,
        title="How a Milk-Hater Made India #1 in Dairy | Verghese Kurien",
        description=(
            "The remarkable story of Verghese Kurien — the reluctant Kerala engineer who built Amul, "
            "launched Operation Flood in 1970, and transformed India into the world's largest milk producer."
        ),
        tags=[
            "Verghese Kurien",
            "Amul",
            "White Revolution",
            "Operation Flood",
            "Indian History",
            "Business Explainer",
            "Crayon Capital Style",
        ],
        thumbnail_hook_text="HE HATED MILK",
        chapters=chapters,
        audio=AudioMeta(
            voiceover_path="audio/voiceover.mp3",
            duration_sec=15.0,
            bgm_path="bgm/editorial_loop.wav",
            words=[],
        ),
        scenes=scenes,
    )


async def run_script(
    *,
    episode_id: str,
    research: ResearchPacket,
    angle_hint: str,
    episode_dir: Path,
    llm: LLMClient,
    max_scenes: int = 45,
    mock: bool = False,
) -> Storyboard:
    """Two-pass LLM stage: (1) Draft storytelling script, (2) Fact-check & storyboard JSON."""
    script_path = episode_dir / "script_draft.txt"
    storyboard_path = episode_dir / "storyboard.json"
    episode_dir.mkdir(parents=True, exist_ok=True)

    if mock:
        logger.info("[script] MOCK mode: generating 5-scene / 15s Verghese Kurien storyboard")
        sb = build_mock_storyboard(episode_id=episode_id, persona_name=research.persona_name)
        script_path.write_text(
            "\n\n".join(s.narration_text for s in sb.scenes),
            encoding="utf-8",
        )
        storyboard_path.write_text(sb.model_dump_json(indent=2), encoding="utf-8")
        return sb

    # Pass 1: Storytelling Script (1,200 - 1,400 words) — reuse cached draft on retry
    if script_path.exists() and len(script_path.read_text(encoding="utf-8").split()) >= 200:
        logger.info("[script] Reusing cached Pass 1 draft: %s", script_path)
        script_text = script_path.read_text(encoding="utf-8")
    else:
        draft_prompt = f"""
Write an engaging 1,200 to 1,400 word YouTube storytelling script about **{research.persona_name}**.
Editorial angle: {angle_hint or 'Highlight the surprising human story behind an iconic Indian legacy.'}

Structure:
- HOOK (0:00-0:45): Open with an unexpected paradox or high-stakes moment.
- CHAPTER 1: Origins & the problem they stumbled into.
- CHAPTER 2: The bold gamble / turning point (include concrete numbers & dates).
- CHAPTER 3: Opposition, controversies, and how they held the line.
- CHAPTER 4 / CLOSING: Legacy and why the lesson still matters today.

Use ONLY facts supported by this research packet:
{research.model_dump_json(indent=2)}

Output pure narration text organized with clear chapter headings (e.g., "## Chapter 1: ...").
No camera cues or stage directions.
"""
        logger.info("[script] Pass 1/2: Generating storytelling script via LLM...")
        script_text = await llm.generate_text(
            draft_prompt,
            system_prompt=SCRIPT_SYSTEM_PROMPT,
            temperature=0.75,
            max_tokens=4096,
        )
        script_path.write_text(script_text, encoding="utf-8")

    # Pass 2: Fact-check & convert into strict Storyboard JSON
    storyboard_prompt = f"""
Fact-check the draft script below against the research packet, fix any unsupported numbers/dates,
and break it into at most {max_scenes} visual scenes for an animated 2D flat-vector explainer video.

Rules:
- Vary `layout` across scenes using ONLY: "full_bleed", "split_screen", "stat_callout", "timeline", "quote_bubble".
- For "stat_callout", `overlay_data` MUST include `stat_value` and `stat_label`.
- For "timeline", `overlay_data` MUST include `year` and `milestone`.
- For "quote_bubble", `overlay_data` MUST include `speaker` and `quote`.
- For "split_screen", `overlay_data` MUST include `left_label` and `right_label`.
- For "full_bleed", `overlay_data` may include `caption_tag` and `highlight_text`.
- Vary `motion` across: "zoom_in", "zoom_out", "pan_left", "pan_right".
- Assign `sfx` sparingly: "whoosh", "pop", "ding", "typewriter", or null.
- Keep `image_prompt` concise (1 short visual sentence, no style suffix, NO text inside the image).
- `thumbnail_hook_text` must be 3-4 punchy uppercase words (max 40 chars).
- `title` max 100 chars, curiosity-driven.
- Provide estimated `start_sec` and `end_sec` (exact timings will be synced to TTS alignment next).
- Output STRICTLY valid JSON (double-quoted property names, no trailing commas).

Return JSON matching this exact structure:
{{
  "title": "...",
  "description": "...",
  "tags": ["..."],
  "thumbnail_hook_text": "...",
  "chapters": [
    {{"title": "...", "start_sec": 0.0}}
  ],
  "scenes": [
    {{
      "id": "scene_01",
      "chapter_index": 0,
      "start_sec": 0.0,
      "end_sec": 12.0,
      "narration_text": "...",
      "layout": "full_bleed",
      "image_prompt": "...",
      "motion": "zoom_in",
      "overlay_data": {{"caption_tag": "...", "highlight_text": "..."}},
      "sfx": "whoosh"
    }}
  ]
}}

RESEARCH PACKET:
{research.model_dump_json(indent=2)}

DRAFT SCRIPT:
{script_text}
"""
    logger.info("[script] Pass 2/2: Fact-checking & structuring storyboard JSON...")
    raw_json = await llm.generate_json(
        storyboard_prompt,
        system_prompt=FACTCHECK_SYSTEM_PROMPT,
        temperature=0.2,
        max_tokens=16384,
    )

    valid_layouts = {"full_bleed", "split_screen", "stat_callout", "timeline", "quote_bubble"}
    valid_motions = {"zoom_in", "zoom_out", "pan_left", "pan_right"}
    valid_sfx = {"whoosh", "pop", "ding", "typewriter"}

    raw_scenes = raw_json.get("scenes") or []
    if len(raw_scenes) > max_scenes:
        raw_scenes = raw_scenes[:max_scenes]

    scenes: list[Scene] = []
    running_t = 0.0
    for idx, s in enumerate(raw_scenes, start=1):
        narration = str(s.get("narration_text") or "").strip()
        if not narration:
            continue
        est_dur = max(3.5, round(len(narration.split()) / 2.4, 2))
        s_start = round(running_t, 2)
        s_end = round(running_t + est_dur, 2)
        running_t = s_end

        overlay_raw = s.get("overlay_data")
        overlay = OverlayData(**overlay_raw) if isinstance(overlay_raw, dict) else None
        prompt_text = str(s.get("image_prompt") or f"Editorial scene about {research.persona_name}").strip()

        layout = str(s.get("layout") or "full_bleed")
        if layout not in valid_layouts:
            layout = "full_bleed"
        # Gracefully fall back to full_bleed if LLM omitted required overlay fields.
        if layout == "stat_callout" and (not overlay or not overlay.stat_value or not overlay.stat_label):
            layout = "full_bleed"
        elif layout == "timeline" and (not overlay or not overlay.year or not overlay.milestone):
            layout = "full_bleed"
        elif layout == "quote_bubble" and (not overlay or not overlay.speaker or not overlay.quote):
            layout = "full_bleed"
        elif layout == "split_screen" and (not overlay or not overlay.left_label or not overlay.right_label):
            layout = "full_bleed"

        motion = str(s.get("motion") or "zoom_in")
        if motion not in valid_motions:
            motion = "zoom_in"
        sfx = s.get("sfx")
        if sfx not in valid_sfx:
            sfx = None

        scenes.append(
            Scene(
                id=f"scene_{idx:02d}",
                chapter_index=max(0, int(s.get("chapter_index", 0))),
                start_sec=s_start,
                end_sec=s_end,
                narration_text=narration,
                layout=layout,  # type: ignore[arg-type]
                image_prompt=prompt_text,
                image_path=f"images/scene_{idx:02d}.png",
                motion=motion,  # type: ignore[arg-type]
                overlay_data=overlay,
                sfx=sfx,  # type: ignore[arg-type]
            )
        )

    chapters_raw = raw_json.get("chapters") or [{"title": "Introduction", "start_sec": 0.0}]
    chapters = [Chapter(**c) for c in chapters_raw]
    # Clamp chapter_index to valid range.
    max_ch = len(chapters) - 1
    for sc in scenes:
        if sc.chapter_index > max_ch:
            sc.chapter_index = max_ch

    sb = Storyboard(
        episode_id=episode_id,
        persona_name=research.persona_name,
        title=str(raw_json.get("title") or f"The Untold Story of {research.persona_name}")[:100],
        description=str(raw_json.get("description") or research.summary),
        tags=[str(t) for t in (raw_json.get("tags") or [research.persona_name, "India", "Explainer"])],
        thumbnail_hook_text=str(raw_json.get("thumbnail_hook_text") or research.persona_name.upper())[:60],
        chapters=chapters,
        audio=AudioMeta(
            voiceover_path="audio/voiceover.mp3",
            duration_sec=max(1.0, running_t),
            bgm_path="bgm/editorial_loop.wav",
            words=[],
        ),
        scenes=scenes,
    )
    storyboard_path.write_text(sb.model_dump_json(indent=2), encoding="utf-8")
    logger.info("[script] Saved %d fact-checked scenes to %s", len(sb.scenes), storyboard_path)
    return sb
