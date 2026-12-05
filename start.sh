#!/usr/bin/env bash
set -euo pipefail
REPO="$(cd "$(dirname "$0")" && pwd)"
names=$(for d in "$REPO"/agents/*/; do if [ -f "$d/instructions.md" ] && ! grep -q '"ask":' "$d/settings.json"; then basename "$d"; fi; done)
agents=$(for n in $names; do echo "agent@$n"; done)
sudo systemctl enable --now alerts mcp-server
sudo systemctl enable --now $agents usage-guard
for service in alerts mcp-server $agents usage-guard; do
  echo "$service: $(systemctl is-active "$service")"
done
