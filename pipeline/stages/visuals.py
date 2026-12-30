"""Stage 4: Concurrent editorial illustration generation via fal.ai with local Pillow fallback.

Fallback chain when IMAGE_PROVIDER=auto:
  1. fal.ai (if FAL_KEY is configured)
  2. Local Pillow flat-vector editorial illustration (100% offline, guaranteed)
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

from pipeline.config import NEGATIVE_PROMPT, STYLE_PROMPT, Settings
from pipeline.models import Scene, Storyboard

logger = logging.getLogger(__name__)

FAL_QUEUE_BASE = "https://fal.run"

# Crayon Capital-inspired warm editorial palette
PALETTE = {
    "cream": (248, 243, 232),
    "paper": (241, 233, 218),
    "ink": (31, 36, 45),
    "slate": (45, 55, 72),
    "teal": (30, 122, 120),
    "terracotta": (209, 92, 62),
    "mustard": (229, 168, 49),
    "sky": (122, 174, 186),
    "sage": (118, 148, 114),
    "white": (255, 253, 248),
}


def _load_font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/HelveticaNeue.ttc",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _draw_editorial_mock_scene(
    scene: Scene,
    index: int,
    out_png: Path,
    out_svg: Path,
    *,
    persona_name: str = "",
) -> None:
    """Render a crisp 1920x1080 Crayon Capital-style flat-vector illustration (PNG + SVG)."""
    w, h = 1920, 1080
    # 2x supersampling for silky anti-aliased outlines
    sw, sh = w * 2, h * 2

    use_kurien_motifs = "kurien" in persona_name.lower() or "amul" in scene.narration_text.lower()
    if use_kurien_motifs:
        themes = [
            (PALETTE["cream"], PALETTE["terracotta"], PALETTE["mustard"], "milk_glass"),
            (PALETTE["paper"], PALETTE["teal"], PALETTE["terracotta"], "cooperative"),
            (PALETTE["cream"], PALETTE["mustard"], PALETTE["teal"], "train"),
            (PALETTE["paper"], PALETTE["terracotta"], PALETTE["sky"], "chart"),
            (PALETTE["cream"], PALETTE["sage"], PALETTE["mustard"], "portrait"),
        ]
    else:
        # Universal editorial motifs suitable for any Indian persona
        themes = [
            (PALETTE["cream"], PALETTE["terracotta"], PALETTE["mustard"], "portrait"),
            (PALETTE["paper"], PALETTE["teal"], PALETTE["terracotta"], "city_skyline"),
            (PALETTE["cream"], PALETTE["mustard"], PALETTE["teal"], "compass"),
            (PALETTE["paper"], PALETTE["terracotta"], PALETTE["sky"], "chart"),
            (PALETTE["cream"], PALETTE["sage"], PALETTE["mustard"], "columns"),
        ]

    bg, accent1, accent2, motif = themes[index % len(themes)]
    ink = PALETTE["ink"]
    white = PALETTE["white"]
    ow = 10  # crisp ink outline width at 2x scale

    img = Image.new("RGB", (sw, sh), bg)
    draw = ImageDraw.Draw(img)

    # Subtle diagonal background sunbeam / editorial blocks
    draw.polygon(
        [(0, sh), (sw * 0.65, sh), (sw, 0), (sw * 0.35, 0)],
        fill=tuple(max(0, c - 7) for c in bg),
    )

    # Decorative geometric horizon band
    draw.rectangle([0, int(sh * 0.78), sw, sh], fill=tuple(max(0, c - 18) for c in bg))
    draw.line([(0, int(sh * 0.78)), (sw, int(sh * 0.78))], fill=ink, width=ow)

    # Large framed sun / emblem circle behind subject
    cx, cy = int(sw * 0.5), int(sh * 0.46)
    draw.ellipse([cx - 520, cy - 520, cx + 520, cy + 520], fill=accent2, outline=ink, width=ow)

    if motif == "milk_glass":
        draw.rounded_rectangle([cx - 640, cy - 20, cx - 180, sh - 220], radius=120, fill=PALETTE["slate"], outline=ink, width=ow)
        draw.ellipse([cx - 560, cy - 360, cx - 260, cy - 60], fill=(224, 174, 134), outline=ink, width=ow)
        draw.ellipse([cx - 480, cy - 250, cx - 390, cy - 170], fill=white, outline=ink, width=8)
        draw.ellipse([cx - 375, cy - 250, cx - 285, cy - 170], fill=white, outline=ink, width=8)
        draw.line([(cx - 390, cy - 210), (cx - 375, cy - 210)], fill=ink, width=8)
        draw.polygon([(cx + 120, cy - 280), (cx + 460, cy - 280), (cx + 410, cy + 430), (cx + 170, cy + 430)], fill=white, outline=ink, width=ow)
        draw.polygon([(cx + 145, cy - 100), (cx + 435, cy - 100), (cx + 402, cy + 412), (cx + 178, cy + 412)], fill=(235, 240, 245), outline=ink, width=6)
        bx, by = cx + 290, cy + 80
        draw.ellipse([bx - 120, by - 120, bx + 120, by + 120], fill=accent1, outline=ink, width=ow)
        draw.line([(bx - 55, by - 55), (bx + 55, by + 55)], fill=white, width=22)
        draw.line([(bx + 55, by - 55), (bx - 55, by + 55)], fill=white, width=22)

    elif motif == "cooperative":
        for i in range(-2, 3):
            ox = cx + i * 290
            base_y = int(sh * 0.78)
            can_color = accent1 if i % 2 == 0 else white
            draw.rounded_rectangle([ox - 95, base_y - 460, ox + 95, base_y], radius=24, fill=can_color, outline=ink, width=ow)
            draw.rounded_rectangle([ox - 70, base_y - 540, ox + 70, base_y - 460], radius=16, fill=accent2, outline=ink, width=ow)
            draw.rounded_rectangle([ox - 95, base_y - 575, ox + 95, base_y - 535], radius=12, fill=PALETTE["slate"], outline=ink, width=ow)
            draw.rectangle([ox - 55, base_y - 310, ox + 55, base_y - 190], fill=bg, outline=ink, width=6)

    elif motif == "train":
        rail_y = int(sh * 0.78)
        for rx in range(60, sw, 120):
            draw.rectangle([rx, rail_y + 10, rx + 50, rail_y + 40], fill=ink)
        for tx in (cx - 980, cx - 320):
            draw.rounded_rectangle([tx, rail_y - 420, tx + 580, rail_y - 120], radius=120, fill=white, outline=ink, width=ow)
            draw.rectangle([tx + 220, rail_y - 470, tx + 360, rail_y - 420], fill=accent1, outline=ink, width=ow)
            draw.ellipse([tx + 90, rail_y - 120, tx + 210, rail_y], fill=PALETTE["slate"], outline=ink, width=ow)
            draw.ellipse([tx + 370, rail_y - 120, tx + 490, rail_y], fill=PALETTE["slate"], outline=ink, width=ow)
        ex = cx + 340
        draw.rounded_rectangle([ex, rail_y - 430, ex + 520, rail_y - 120], radius=36, fill=accent1, outline=ink, width=ow)
        draw.rectangle([ex + 60, rail_y - 600, ex + 260, rail_y - 430], fill=accent1, outline=ink, width=ow)
        draw.rectangle([ex + 95, rail_y - 560, ex + 225, rail_y - 460], fill=PALETTE["sky"], outline=ink, width=8)
        draw.rectangle([ex + 380, rail_y - 590, ex + 445, rail_y - 430], fill=PALETTE["slate"], outline=ink, width=ow)
        draw.ellipse([ex + 70, rail_y - 120, ex + 200, rail_y], fill=accent2, outline=ink, width=ow)
        draw.ellipse([ex + 310, rail_y - 120, ex + 440, rail_y], fill=accent2, outline=ink, width=ow)
        for sx, sy, r in ((ex + 380, rail_y - 680, 62), (ex + 250, rail_y - 770, 82), (ex + 90, rail_y - 830, 96)):
            draw.ellipse([sx - r, sy - r, sx + r, sy + r], fill=white, outline=ink, width=8)

    elif motif == "city_skyline":
        base_y = int(sh * 0.78)
        buildings = [
            (-860, 260, 440, PALETTE["slate"]),
            (-560, 240, 640, white),
            (-280, 300, 860, accent1),
            (60, 260, 720, PALETTE["slate"]),
            (360, 280, 560, white),
            (680, 220, 390, accent2),
        ]
        for dx, bw, bh, col in buildings:
            bx = cx + dx
            draw.rounded_rectangle([bx, base_y - bh, bx + bw, base_y], radius=16, fill=col, outline=ink, width=ow)
            for wy in range(base_y - bh + 50, base_y - 60, 95):
                for wx in range(bx + 36, bx + bw - 48, 72):
                    draw.rectangle([wx, wy, wx + 40, wy + 52], fill=bg if col != white else PALETTE["sky"], outline=ink, width=4)

    elif motif == "compass":
        draw.ellipse([cx - 320, cy - 320, cx + 320, cy + 320], fill=white, outline=ink, width=ow)
        draw.ellipse([cx - 250, cy - 250, cx + 250, cy + 250], outline=ink, width=6)
        draw.polygon([(cx, cy - 230), (cx + 70, cy), (cx, cy + 230), (cx - 70, cy)], fill=accent1, outline=ink, width=ow)
        draw.polygon([(cx - 210, cy), (cx, cy - 55), (cx + 210, cy), (cx, cy + 55)], fill=PALETTE["slate"], outline=ink, width=ow)
        draw.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], fill=accent2, outline=ink, width=ow)

    elif motif == "columns":
        base_y = int(sh * 0.78)
        draw.rounded_rectangle([cx - 640, base_y - 70, cx + 640, base_y], radius=14, fill=PALETTE["slate"], outline=ink, width=ow)
        draw.polygon([(cx - 680, base_y - 590), (cx, base_y - 840), (cx + 680, base_y - 590)], fill=accent1, outline=ink, width=ow)
        draw.rounded_rectangle([cx - 640, base_y - 590, cx + 640, base_y - 520], radius=12, fill=white, outline=ink, width=ow)
        for dx in (-440, -150, 150, 440):
            draw.rounded_rectangle([cx + dx - 58, base_y - 520, cx + dx + 58, base_y - 70], radius=12, fill=white, outline=ink, width=ow)

    elif motif == "chart":
        base_y = int(sh * 0.78)
        heights = [240, 380, 560, 740, 940]
        labels = ["1950", "1965", "1975", "1985", "1998"] if use_kurien_motifs else ["I", "II", "III", "IV", "V"]
        bar_colors = [PALETTE["sky"], PALETTE["sky"], accent2, PALETTE["teal"], accent1]
        font_sm = _load_font(54, bold=True)
        for j, (bh, lbl, col) in enumerate(zip(heights, labels, bar_colors)):
            bx = cx - 760 + j * 310
            draw.rounded_rectangle([bx, base_y - bh, bx + 210, base_y], radius=22, fill=col, outline=ink, width=ow)
            draw.text((bx + (42 if len(lbl) > 2 else 82), base_y + 28), lbl, fill=ink, font=font_sm)
        draw.line([(cx - 700, base_y - 310), (cx + 580, base_y - 980)], fill=ink, width=16)
        draw.polygon([(cx + 620, base_y - 1010), (cx + 510, base_y - 985), (cx + 575, base_y - 895)], fill=ink)

    else:
        # Warm editorial hero portrait medallion
        draw.ellipse([cx - 380, cy - 380, cx + 380, cy + 380], fill=white, outline=ink, width=ow)
        draw.rounded_rectangle([cx - 250, cy + 120, cx + 250, cy + 430], radius=120, fill=PALETTE["slate"], outline=ink, width=ow)
        draw.ellipse([cx - 165, cy - 230, cx + 165, cy + 110], fill=(222, 172, 132), outline=ink, width=ow)
        draw.pieslice([cx - 170, cy - 245, cx + 170, cy - 40], start=180, end=360, fill=(230, 232, 236), outline=ink, width=ow)
        draw.ellipse([cx - 115, cy - 85, cx - 20, cy + 10], fill=white, outline=ink, width=9)
        draw.ellipse([cx + 20, cy - 85, cx + 115, cy + 10], fill=white, outline=ink, width=9)
        draw.line([(cx - 20, cy - 38), (cx + 20, cy - 38)], fill=ink, width=9)
        draw.arc([cx - 60, cy + 20, cx + 60, cy + 80], start=10, end=170, fill=ink, width=9)

    draw.rectangle([36, 36, sw - 36, sh - 36], outline=ink, width=8)

    final_img = img.resize((w, h), Image.Resampling.LANCZOS)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(out_png, format="PNG", optimize=True)

    bg_hex = f"#{bg[0]:02x}{bg[1]:02x}{bg[2]:02x}"
    a1_hex = f"#{accent1[0]:02x}{accent1[1]:02x}{accent1[2]:02x}"
    a2_hex = f"#{accent2[0]:02x}{accent2[1]:02x}{accent2[2]:02x}"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080">
  <rect width="1920" height="1080" fill="{bg_hex}"/>
  <circle cx="960" cy="496" r="260" fill="{a2_hex}" stroke="#1f242d" stroke-width="5"/>
  <rect x="0" y="842" width="1920" height="238" fill="{a1_hex}" opacity="0.22"/>
  <line x1="0" y1="842" x2="1920" y2="842" stroke="#1f242d" stroke-width="5"/>
  <rect x="18" y="18" width="1884" height="1044" fill="none" stroke="#1f242d" stroke-width="4"/>
  <text x="960" y="510" text-anchor="middle" font-family="sans-serif" font-weight="700" font-size="42" fill="#1f242d">{scene.id.upper()} · {motif.upper()}</text>
</svg>
"""
    out_svg.write_text(svg, encoding="utf-8")


def _full_prompt(scene: Scene) -> str:
    prompt = scene.image_prompt.strip()
    if "flat-vector" not in prompt.lower():
        prompt = f"{prompt}. {STYLE_PROMPT}"
    return prompt


async def _generate_fal_image(
    scene: Scene,
    out_path: Path,
    settings: Settings,
    semaphore: asyncio.Semaphore,
) -> Path:
    if out_path.exists() and out_path.stat().st_size > 1000:
        logger.info("[visuals] Reusing cached image %s", out_path.name)
        return out_path

    endpoint = f"{FAL_QUEUE_BASE}/{settings.fal_model}"
    payload = {
        "prompt": _full_prompt(scene),
        "negative_prompt": NEGATIVE_PROMPT,
        "image_size": {
            "width": settings.fal_image_width,
            "height": settings.fal_image_height,
        },
        "num_images": 1,
        "enable_safety_checker": True,
        "num_inference_steps": 4 if "schnell" in settings.fal_model else 28,
    }
    headers = {
        "Authorization": f"Key {settings.fal_key}",
        "Content-Type": "application/json",
    }

    async with semaphore:
        logger.info("[visuals] Generating %s via %s", out_path.name, settings.fal_model)
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            images = data.get("images") or []
            if not images or not images[0].get("url"):
                raise RuntimeError(f"fal.ai returned no image for {scene.id}: {data}")
            img_resp = await client.get(images[0]["url"])
            img_resp.raise_for_status()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(img_resp.content)
    return out_path


async def _generate_scene_auto(
    scene: Scene,
    index: int,
    images_dir: Path,
    settings: Settings,
    fal_sem: asyncio.Semaphore,
    *,
    persona_name: str,
) -> None:
    png_path = images_dir / f"{scene.id}.png"
    svg_path = images_dir / f"{scene.id}.svg"

    if settings.fal_key:
        try:
            await _generate_fal_image(scene, png_path, settings, fal_sem)
            return
        except Exception as exc:
            logger.warning(
                "[visuals] fal.ai failed for %s (%s); falling back to local Pillow illustration.",
                scene.id,
                exc,
            )

    _draw_editorial_mock_scene(scene, index, png_path, svg_path, persona_name=persona_name)


async def run_visuals(
    *,
    storyboard: Storyboard,
    episode_dir: Path,
    settings: Settings,
    mock: bool = False,
) -> Storyboard:
    """Generate scene illustrations via fal.ai (if FAL_KEY set) or local flat-vector Pillow art."""
    images_dir = episode_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    storyboard_path = episode_dir / "storyboard.json"

    provider = "local" if mock else settings.image_provider

    if provider == "local":
        logger.info(
            "[visuals] Local Pillow mode: rendering %d flat-vector editorial illustrations",
            len(storyboard.scenes),
        )
        for idx, scene in enumerate(storyboard.scenes):
            _draw_editorial_mock_scene(
                scene,
                idx,
                images_dir / f"{scene.id}.png",
                images_dir / f"{scene.id}.svg",
                persona_name=storyboard.persona_name,
            )
            scene.image_path = f"images/{scene.id}.png"
    elif provider == "fal":
        if not settings.fal_key:
            raise ValueError(
                "FAL_KEY is required when IMAGE_PROVIDER=fal "
                "(set IMAGE_PROVIDER=auto or local to use the free local Pillow fallback)."
            )
        sem = asyncio.Semaphore(settings.fal_max_concurrency)
        await asyncio.gather(
            *[
                _generate_fal_image(scene, images_dir / f"{scene.id}.png", settings, sem)
                for scene in storyboard.scenes
            ]
        )
        for scene in storyboard.scenes:
            scene.image_path = f"images/{scene.id}.png"
    else:  # auto
        if not settings.fal_key:
            logger.info(
                "[visuals] FAL_KEY not set — falling back to local Pillow flat-vector editorial illustrations."
            )
        fal_sem = asyncio.Semaphore(settings.fal_max_concurrency)
        await asyncio.gather(
            *[
                _generate_scene_auto(
                    scene,
                    idx,
                    images_dir,
                    settings,
                    fal_sem,
                    persona_name=storyboard.persona_name,
                )
                for idx, scene in enumerate(storyboard.scenes)
            ]
        )
        for scene in storyboard.scenes:
            scene.image_path = f"images/{scene.id}.png"

    storyboard_path.write_text(storyboard.model_dump_json(indent=2), encoding="utf-8")
    logger.info("[visuals] All %d scene images ready in %s", len(storyboard.scenes), images_dir)
    return storyboard
