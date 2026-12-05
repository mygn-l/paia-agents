#!/usr/bin/env bash
set -euo pipefail
REPO="$(cd "$(dirname "$0")" && pwd)"
names=$(for d in "$REPO"/agents/*/; do if [ -f "$d/instructions.md" ] && ! grep -q '"ask":' "$d/settings.json"; then basename "$d"; fi; done)
agents=$(for n in $names; do echo "agent@$n"; done)
sudo systemctl disable --now usage-guard $agents mcp-server alerts 2>/dev/null || true
for n in $names; do rm -f "$HOME/.agent-state/$n.json"; done
echo "The agents are OFF."
