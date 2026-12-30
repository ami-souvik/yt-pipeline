#!/usr/bin/env bash
# Ready-to-use daily cron wrapper.
# Example crontab (runs every day at 07:00 IST):
#   0 7 * * * /path/to/yt-pipeline/scripts/cron_daily.sh >> /path/to/yt-pipeline/episodes/cron.log 2>&1

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ -f ".env" ]; then
  set -a
  source ".env"
  set +a
fi

if [ -x ".venv/bin/python" ]; then
  PYTHON_BIN=".venv/bin/python"
else
  PYTHON_BIN="python3"
fi

exec "$PYTHON_BIN" -m pipeline.run_daily --max-scenes "${DEFAULT_MAX_SCENES:-45}"
