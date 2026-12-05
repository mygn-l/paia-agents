#!/usr/bin/env bash
# Starts Google Chrome. Inside the agents' sandbox, Chrome's own sandbox can't start, and
# Chrome can't send the sandbox proxy's password. There, it runs without its own sandbox,
# through a local relay that adds the password (proxy_relay.py). Elsewhere, it starts as is.
CHROME=/usr/bin/google-chrome-stable
# Chrome's own calls to Google (updates, sync, component checks) are not needed for rendering reports;
# off, they stop prompting for network access in the agents' sandbox.
QUIET_FLAGS=(--disable-background-networking --disable-component-update --disable-sync --disable-default-apps --no-first-run --no-default-browser-check)
proxy="${HTTPS_PROXY:-${https_proxy:-}}"
if [[ "$proxy" != *@* ]]; then
  exec "$CHROME" "${QUIET_FLAGS[@]}" "$@"
fi
coproc RELAY { exec python3 -I "$(dirname "$(readlink -f "$0")")/../../commands/proxy_relay.py"; }
relay_pid=$RELAY_PID
read -r port <&"${RELAY[0]}"
trap 'kill "$relay_pid" 2>/dev/null' EXIT
trap 'kill "$chrome_pid" 2>/dev/null; exit 143' TERM INT
"$CHROME" "${QUIET_FLAGS[@]}" --no-sandbox --proxy-server="http://127.0.0.1:$port" "$@" &
chrome_pid=$!
wait "$chrome_pid"
