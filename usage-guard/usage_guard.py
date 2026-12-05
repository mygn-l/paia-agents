"""The usage guard, its own service: every 5 minutes, checks how much of Claude's 5-hour and weekly limits
is used (recorded by the agents' status line, see record_usage.py). At USAGE_LIMIT percent,
it pauses the agents until the limit resets: each agent's own check (session.py) closes its session, even mid-item,
and doesn't start it again before then. Messages keep waiting in their queues meanwhile."""
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import clock  # noqa: E402
import json_files  # noqa: E402
import slack  # noqa: E402

CHECK_INTERVAL = 300  # seconds between checks
USAGE_LIMIT = 90  # percent of a limit at which the agents are shut off
WINDOWS = {"five_hour": "5-hour", "seven_day": "weekly"}
USAGE = paths.STATE / "usage.json"  # Claude's 5-hour and weekly usage, recorded by the agents' status line (record_usage.py, next to this)
USAGE_GUARD = paths.STATE / "usage-guard.json"  # until when the agents are paused for the usage limit (agents/session.py reads it)


def over_limit(usage, now):
    """(window, percent, resets_at) of a limit at or over USAGE_LIMIT that hasn't reset yet,
    the one resetting last if several are; None if none is."""
    hits = [(w, r["used_percentage"], r["resets_at"]) for w, r in (usage.get("rate_limits") or {}).items()
            if w in WINDOWS and r.get("used_percentage", 0) >= USAGE_LIMIT and r.get("resets_at", 0) > now]
    return max(hits, key=lambda h: h[2]) if hits else None


def check():
    now = time.time()
    guard = json_files.read(USAGE_GUARD, {})
    if guard:
        if now >= guard["until"]:
            json_files.write(USAGE_GUARD, {})
            slack.send_to_me("the usage limit has reset: the agents are back on")
        return
    hit = over_limit(json_files.read(USAGE, {}), now)
    if hit is None:
        return
    window, percent, resets_at = hit
    json_files.write(USAGE_GUARD, {"until": resets_at, "window": window, "percent": percent})
    back = datetime.fromtimestamp(resets_at, clock.timezone()).strftime("%a %-I:%M %p %Z")
    slack.send_to_me(f"shut the agents off at {percent:.0f}% of the {WINDOWS[window]} limit; back on {back}")


if __name__ == "__main__":
    while True:
        check()
        time.sleep(CHECK_INTERVAL)
