#!/usr/bin/env bash
# Restarts everything: stop.sh, then start.sh, so the agents start fresh sessions from this repo as it is now
# (each prepares its latest settings, instructions and skills as it starts). It always restarts, even mid-work.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
STATE="$HOME/.agent-state"

# Carry on in a unit of its own, outside every agent's service, so restarting from inside an agent's session
# (which this closes) doesn't cut the restart short.
if [ -z "${RESTART_DETACHED:-}" ]; then
  mkdir -p "$STATE"
  sudo systemd-run --quiet --collect --uid="$(id -u)" -E HOME="$HOME" -E RESTART_DETACHED=1 \
    -p StandardOutput="append:$STATE/restart.log" -p StandardError="append:$STATE/restart.log" bash "$REPO/restart.sh"
  echo "Restarting in the background (log: $STATE/restart.log)."
  exit 0
fi

bash "$REPO/stop.sh"
bash "$REPO/start.sh"
