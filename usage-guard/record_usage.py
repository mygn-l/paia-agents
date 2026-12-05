"""The agents' status line: saves Claude's current 5-hour and weekly usage for the usage
guard, and shows it at the bottom of the agent's screen."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import json_files  # noqa: E402
import usage_guard  # noqa: E402

WINDOW_NAMES = {"five_hour": "5h", "seven_day": "week"}

if __name__ == "__main__":
    limits = json.load(sys.stdin).get("rate_limits") or {}
    if limits:
        json_files.write(usage_guard.USAGE, {"rate_limits": limits, "recorded": time.time()})
    print(" · ".join(f"{WINDOW_NAMES[w]} {r['used_percentage']:.0f}%"
                     for w, r in limits.items() if w in WINDOW_NAMES and "used_percentage" in r))
