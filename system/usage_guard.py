"""The usage guard, as the agents' status line: Claude Code runs it whenever it redraws the bottom of an agent's screen,
with Claude's current 5-hour and weekly usage. It shows that usage there, and at USAGE_LIMIT percent of a limit it
pauses the agents until the limit resets: each agent's own check (session.py) closes its session, even mid-item, and
doesn't start it again before then. Messages keep waiting in their queues meanwhile. Once the reset has passed, the
first status line of a session started again lifts the pause. The user is told of both, once each."""
import json
import os
import sys
import time
import uuid
from datetime import datetime

from general import paths
from general import clock
from general import json_files
from general import slack

USAGE_LIMIT = 90  # percent of a limit at which the agents are shut off
WINDOWS = {"five_hour": ("5h", "5-hour"), "seven_day": ("week", "weekly")}  # (shown on screen, said to the user)
USAGE_GUARD = paths.STATE / "usage-guard.json"  # until when the agents are paused for the usage limit (agents/session.py reads it)


def over_limit(limits, now):
    """(window, percent, resets_at) of a limit at or over USAGE_LIMIT that hasn't reset yet,
    the one resetting last if several are; None if none is."""
    hits = [(w, r["used_percentage"], r["resets_at"]) for w, r in limits.items()
            if w in WINDOWS and r.get("used_percentage", 0) >= USAGE_LIMIT and r.get("resets_at", 0) > now]
    return max(hits, key=lambda h: h[2]) if hits else None


def pause(window, percent, resets_at):
    """Pause the agents, unless another agent's status line just did: the file is created only if it doesn't exist."""
    tmp = USAGE_GUARD.with_name(f"{USAGE_GUARD.name}.{uuid.uuid4().hex[:6]}.tmp")
    tmp.write_text(json.dumps({"until": resets_at, "window": window, "percent": percent}))
    try:
        os.link(tmp, USAGE_GUARD)
    except FileExistsError:
        return
    finally:
        tmp.unlink()
    back = datetime.fromtimestamp(resets_at, clock.timezone()).strftime("%a %-I:%M %p %Z")
    slack.send_to_me(f"shut the agents off at {percent:.0f}% of the {WINDOWS[window][1]} limit; back on {back}")


def lift(now):
    """Lift a pause whose reset has passed. Only the status line that removes the file tells the user."""
    if json_files.read(USAGE_GUARD, {}).get("until", now + 1) > now:
        return
    try:
        USAGE_GUARD.unlink()
    except FileNotFoundError:
        return
    slack.send_to_me("the usage limit has reset: the agents are back on")


def main(args):
    limits = json.load(sys.stdin).get("rate_limits") or {}
    now = time.time()
    try:
        lift(now)
        if (hit := over_limit(limits, now)) and not USAGE_GUARD.exists():
            pause(*hit)
    finally:
        print(" · ".join(f"{WINDOWS[w][0]} {r['used_percentage']:.0f}%"
                         for w, r in limits.items() if w in WINDOWS and "used_percentage" in r))
