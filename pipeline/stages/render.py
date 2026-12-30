"""Stage 5: Render 1080p MP4 and 1280x720 thumbnail PNG via Remotion CLI."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path

from pipeline.config import ASSETS_DIR, RENDERER_DIR, Settings
from pipeline.models import Storyboard

logger = logging.getLogger(__name__)


def _stage_public_dir(episode_dir: Path, public_dir: Path) -> None:
    """Copy episode media and shared BGM/SFX into a clean Remotion --public-dir."""
    if public_dir.exists():
        shutil.rmtree(public_dir)
    public_dir.mkdir(parents=True, exist_ok=True)

    for sub in ("images", "audio"):
        src = episode_dir / sub
        if src.exists():
            shutil.copytree(src, public_dir / sub, dirs_exist_ok=True)

    for sub in ("bgm", "sfx", "fonts"):
        src = ASSETS_DIR / sub
        if src.exists():
            shutil.copytree(src, public_dir / sub, dirs_exist_ok=True)


def _find_chrome_executable(settings: Settings) -> str | None:
    if settings.remotion_chrome_path and Path(settings.remotion_chrome_path).exists():
        return settings.remotion_chrome_path
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        str(Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/mac-arm64/chrome-headless-shell-mac-arm64/chrome-headless-shell"),
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    return None


def _run_cmd(cmd: list[str], cwd: Path) -> None:
    logger.info("[render] Executing: %s", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(cwd), capture_output=False)
    if res.returncode != 0:
        raise RuntimeError(f"Remotion command failed with exit code {res.returncode}: {' '.join(cmd)}")


def run_render(
    *,
    storyboard: Storyboard,
    episode_dir: Path,
    settings: Settings,
    renderer_dir: Path = RENDERER_DIR,
) -> tuple[Path, Path]:
    """Invoke `npx remotion render` and `npx remotion still` to output final.mp4 & thumbnail.png."""
    episode_dir = episode_dir.resolve()
    final_mp4 = episode_dir / "final.mp4"
    thumbnail_png = episode_dir / "thumbnail.png"
    public_dir = episode_dir / ".remotion_public"
    props_path = episode_dir / ".remotion_props.json"

    _stage_public_dir(episode_dir, public_dir)

    props_payload = {"storyboard": storyboard.model_dump(mode="json")}
    props_path.write_text(json.dumps(props_payload, indent=2), encoding="utf-8")

    npx = shutil.which("npx")
    if not npx:
        raise RuntimeError("npx not found on PATH. Install Node.js to run Remotion.")

    chrome_exec = _find_chrome_executable(settings)
    extra_browser_args = ["--browser-executable", chrome_exec] if chrome_exec else []

    render_cmd = [
        npx,
        "remotion",
        "render",
        "src/index.ts",
        "MainVideo",
        str(final_mp4),
        "--props",
        str(props_path),
        "--public-dir",
        str(public_dir),
        "--overwrite",
        "--codec",
        "h264",
        "--pixel-format",
        "yuv420p",
        *extra_browser_args,
    ]
    _run_cmd(render_cmd, cwd=renderer_dir)

    still_cmd = [
        npx,
        "remotion",
        "still",
        "src/index.ts",
        "Thumbnail",
        str(thumbnail_png),
        "--props",
        str(props_path),
        "--public-dir",
        str(public_dir),
        "--overwrite",
        "--image-format",
        "png",
        *extra_browser_args,
    ]
    _run_cmd(still_cmd, cwd=renderer_dir)

    # Clean up temp staged artifacts
    props_path.unlink(missing_ok=True)
    shutil.rmtree(public_dir, ignore_errors=True)

    if not final_mp4.exists() or final_mp4.stat().st_size == 0:
        raise RuntimeError(f"Expected rendered video missing or empty: {final_mp4}")
    if not thumbnail_png.exists() or thumbnail_png.stat().st_size == 0:
        raise RuntimeError(f"Expected thumbnail missing or empty: {thumbnail_png}")

    logger.info(
        "[render] Rendered %s (%.2f MB) and %s (%.1f KB)",
        final_mp4.name,
        final_mp4.stat().st_size / (1024 * 1024),
        thumbnail_png.name,
        thumbnail_png.stat().st_size / 1024,
    )
    return final_mp4, thumbnail_png
