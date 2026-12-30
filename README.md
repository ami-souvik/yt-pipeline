# Automated Daily YouTube Storytelling Pipeline (Indian Personas)

End-to-end, cost-optimized pipeline that researches notable Indian personas, writes a Crayon Capital–style storytelling script, generates consistent 2D flat-vector editorial illustrations and narration, renders a 1080p animated explainer MP4 + 1280×720 thumbnail in Remotion, and uploads to YouTube as `unlisted` on a daily schedule.

**Target Operating Cost:** **$0.50–$1.30** per 8–10 minute video (~45 scenes), with local idempotent checkpointing and a **$0 `--mock` mode** for end-to-end testing.

---

## Monorepo Layout

```text
├── pipeline/                # Python 3.11+ orchestrator (Pydantic v2, httpx, SQLite)
│   ├── config.py            # Env settings, locked STYLE_PROMPT, cost estimator
│   ├── db.py                # SQLite queue (episodes/queue.db) with 10 seeded personas
│   ├── models.py            # Strict Pydantic v2 data contracts
│   ├── state.py             # Idempotent checkpointing (episodes/<slug>/state.json)
│   ├── phonetic.py          # phonetic_map.json TTS pronunciation preprocessor
│   ├── providers/           # Swappable LLM, TTS (Edge/OpenAI/ElevenLabs), alignment
│   ├── stages/              # research, script, audio, visuals, render, publish
│   └── run_daily.py         # Unified CLI entrypoint
├── renderer/                # TypeScript + Remotion (React 19, 1920×1080 @ 30fps)
│   └── src/
│       ├── types.ts         # Mirrors pipeline/models.py
│       ├── MainVideo.tsx    # Scene sequencer + captions + grain + audio mix
│       ├── ThumbnailComposition.tsx
│       ├── components/      # CaptionOverlay, AudioMix, PaperGrainOverlay, SceneShell
│       └── scenes/          # FullBleed, SplitScreen, StatCallout, Timeline, QuoteBubble
├── assets/                  # Royalty-free BGM loop, SFX WAVs, optional custom fonts
├── episodes/<slug>/         # Per-episode cache (research, storyboard, audio, images, MP4, PNG)
├── scripts/                 # Asset generator + cron_daily.sh
├── .github/workflows/       # daily-video.yml GitHub Actions automation
└── tests/                   # pytest unit tests (schema, phonetic map, SQLite queue)
```

---

## Quick Start

### 1. Prerequisites
- Python 3.11+ and [`uv`](https://docs.astral.sh/uv/)
- Node.js 20+ and `npm`
- `ffmpeg` / `ffprobe` on `PATH`

### 2. Install Dependencies

```bash
# Python pipeline (add --extra whisper --extra youtube for live local alignment & upload)
uv sync --extra dev

# Remotion renderer
cd renderer && npm install && cd ..

# Generate royalty-free static BGM & SFX assets (already included in repo)
uv run python scripts/generate_assets.py
```

### 3. Configure Environment

```bash
cp .env.example .env
```

Required `.env` keys for live runs:

| Key | Purpose |
| --- | --- |
| `DATABASE_URL` | Optional SQLite URL (`sqlite:///episodes/queue.db`). Leave blank to use local [`personas.csv`](personas.csv) |
| `CSV_QUEUE_PATH` | Path to local CSV fallback queue (default: `personas.csv`) |
| `RESEARCH_PROVIDER` | `auto` (Tavily if key set, else free Wikipedia + DuckDuckGo Lite), `tavily`, `opensource`, `wikipedia`, or `mock` |
| `TAVILY_API_KEY` | Optional Tavily key (free open-source fallback activates automatically when unset or failing) |
| `GEMINI_API_KEY` | Script writing, fact-checking & storyboard JSON (`GEMINI_MODEL=gemini-2.5-flash`) |
| `TTS_PROVIDER` | `edge` (free), `openai`, or `elevenlabs` (+ matching API key) |
| `ALIGNMENT_PROVIDER` | `faster_whisper` (free local), `openai_whisper`, or `proportional` |
| `FAL_KEY` | `fal.ai` image generation (`FAL_MODEL=fal-ai/flux/schnell` default; `dev` optional) |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` | YouTube Data API v3 upload (`YOUTUBE_PRIVACY_STATUS=unlisted`) |

---

## Usage & Cost-Estimation Flags

```bash
# List the seeded Indian personas (auto-uses personas.csv when DATABASE_URL is blank)
uv run python -m pipeline.run_daily --list-personas

# Explicitly point to SQLite DB (still falls back to personas.csv if a slug is missing)
uv run python -m pipeline.run_daily --db-url sqlite:///episodes/queue.db --list-personas

# Estimate itemized cost for your current .env config (no API calls)
uv run python -m pipeline.run_daily --estimate-cost --max-scenes 45

# Zero-cost end-to-end mock render (5 scenes, 15s MP4 + thumbnail.png)
uv run python -m pipeline.run_daily --persona verghese-kurien --mock --skip-upload

# Live production run for the next pending persona (uploads as unlisted)
uv run python -m pipeline.run_daily --max-scenes 45

# Re-run a single stage without re-paying for earlier completed stages
uv run python -m pipeline.run_daily --persona ratan-tata --force-stage render --skip-upload
```

### Estimated Cost per 45-Scene (~9 min) Episode

| Configuration | Research | LLM | TTS | Alignment | Visuals (45×) | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Budget (`edge` + `flux/schnell` + `faster_whisper`) | \$0.03 | \$0.03 | \$0.00 | \$0.00 | \$0.14 | **~\$0.20** |
| Balanced (`openai` tts-1 + `flux/schnell`) | \$0.03 | \$0.03 | \$0.12 | \$0.00 | \$0.14 | **~\$0.32** |
| Expressive (`elevenlabs` turbo + `flux/schnell`) | \$0.03 | \$0.03 | \$0.86 | \$0.00 | \$0.14 | **~\$1.06** |
| High-Detail (`openai` tts-1 + `flux/dev`) | \$0.03 | \$0.03 | \$0.12 | \$0.00 | \$1.17 | **~\$1.35** |

---

## YouTube OAuth2 Setup

1. Create a project in [Google Cloud Console](https://console.cloud.google.com/) and enable **YouTube Data API v3**.
2. Configure the OAuth consent screen and add your Google account as a test user.
3. Create an **OAuth 2.0 Client ID** (Desktop app) and download `client_secret.json`.
4. Run a one-time OAuth flow to obtain a `refresh_token` with scope `https://www.googleapis.com/auth/youtube.upload`:
   ```python
   from google_auth_oauthlib.flow import InstalledAppFlow
   flow = InstalledAppFlow.from_client_secrets_file(
       "client_secret.json", ["https://www.googleapis.com/auth/youtube.upload"]
   )
   creds = flow.run_local_server(port=0)
   print("REFRESH_TOKEN:", creds.refresh_token)
   ```
5. Store `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN` in `.env` (or GitHub Actions secrets).

---

## Daily Automation

- **Cron:** `chmod +x scripts/cron_daily.sh` and add to `crontab -e`:
  ```cron
  0 7 * * * /path/to/yt-pipeline/scripts/cron_daily.sh >> /path/to/yt-pipeline/episodes/cron.log 2>&1
  ```
- **GitHub Actions:** Enable [`.github/workflows/daily-video.yml`](.github/workflows/daily-video.yml) and configure the repository secrets/variables listed inside.

---

## Verification

```bash
# Python unit tests
uv run pytest

# TypeScript typecheck
cd renderer && npx tsc --noEmit && cd ..

# End-to-end mock render
uv run python -m pipeline.run_daily --persona verghese-kurien --mock --skip-upload
```
