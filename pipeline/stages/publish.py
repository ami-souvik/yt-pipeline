"""Stage 6: Upload final.mp4 + thumbnail.png to YouTube Data API v3 (OAuth2 refresh token)."""

from __future__ import annotations

import logging
from pathlib import Path

from pipeline.config import Settings
from pipeline.models import Storyboard

logger = logging.getLogger(__name__)


def format_timestamp(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def build_youtube_description(storyboard: Storyboard) -> str:
    """Append YouTube-compliant chapter timestamps to the episode description."""
    lines = [storyboard.description.strip(), "", "Chapters:"]
    chapters = storyboard.chapters or []
    for idx, ch in enumerate(chapters):
        # YouTube requires first chapter timestamp to start at 00:00
        ts = "00:00" if idx == 0 else format_timestamp(ch.start_sec)
        lines.append(f"{ts} {ch.title}")
    if storyboard.tags:
        hashtags = " ".join(f"#{t.replace(' ', '')}" for t in storyboard.tags[:6])
        lines.extend(["", hashtags])
    return "\n".join(lines)[:4900]


def run_publish(
    *,
    storyboard: Storyboard,
    video_path: Path,
    thumbnail_path: Path,
    settings: Settings,
    mock: bool = False,
) -> str:
    """Upload MP4 as unlisted (default) and attach custom thumbnail. Returns YouTube video ID."""
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found for upload: {video_path}")
    if not thumbnail_path.exists():
        raise FileNotFoundError(f"Thumbnail file not found for upload: {thumbnail_path}")

    description = build_youtube_description(storyboard)

    if mock:
        fake_id = f"MOCK_{storyboard.episode_id}"
        logger.info("[publish] MOCK mode: skipping upload (would return %s)", fake_id)
        return fake_id

    if not (
        settings.youtube_client_id
        and settings.youtube_client_secret
        and settings.youtube_refresh_token
    ):
        raise ValueError(
            "YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN are required "
            "for live YouTube upload (or pass --skip-upload)."
        )

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        token=None,
        refresh_token=settings.youtube_refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.youtube_client_id,
        client_secret=settings.youtube_client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())

    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)

    body = {
        "snippet": {
            "title": storyboard.title[:100],
            "description": description,
            "tags": storyboard.tags[:20],
            "categoryId": settings.youtube_category_id,
            "defaultLanguage": "en",
        },
        "status": {
            "privacyStatus": settings.youtube_privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            logger.info("[publish] Upload progress: %d%%", int(status.progress() * 100))

    video_id = str(response["id"])
    logger.info(
        "[publish] Uploaded video %s (%s): https://youtu.be/%s",
        video_id,
        settings.youtube_privacy_status,
        video_id,
    )

    try:
        thumb_media = MediaFileUpload(str(thumbnail_path), mimetype="image/png", resumable=False)
        youtube.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
        logger.info("[publish] Custom thumbnail attached to %s", video_id)
    except Exception as exc:
        logger.warning("[publish] Thumbnail upload failed (video is still uploaded): %s", exc)

    return video_id
