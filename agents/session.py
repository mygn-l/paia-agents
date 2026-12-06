"""An always-running agent: run.py runs it, as its own service, and this is all it is. It keeps its Claude
session going, with Remote Control on, and gives it the messages in its queue (messages.py), oldest first, one at a
time when it's free. The session starts fresh each time the agent starts and every day at 3AM in the user's time zone;
while the agent runs, a session that's gone (like after Claude's usage limit, during which it's closed: usage_guard.py)
is started again, continuing the same day's conversation. It compacts after 2 quiet hours.

What's particular to an agent is in its settings' "session" (all optional): "bypass_permissions" (false), "daily_reset"
(true) and "usage_pause" (true). The user's own session, admin, bypasses permissions, and neither resets nor pauses.

An agent is described by a dict (agent()): its name, and everything that follows from it: its settings and mcp
(its MCP config) files, state (file), workdir, tmux (its own tmux server and session), remote (Remote Control name),
and its "session" settings.
"""
import json
import re
import shlex
import subprocess
import time
import uuid
from datetime import datetime, timedelta

from general import paths
from general import clock
from general import config_helper
from general import json_files
from general import log
from general import messages
from system import usage_guard

COMPACT_AFTER = 2 * 60 * 60  # quiet seconds after the last item before compacting
RESET_HOUR = 3
TAIL_BYTES = 256 * 1024  # how much of the conversation's end is read to find its last message
EXIT_TIMEOUT = 20  # seconds to wait for /exit before closing the session by force
TMUX_TIMEOUT = 30
REMOTE_CHECK = 300  # seconds between checks that Remote Control is still connected
REMOTE_GRACE = 120  # seconds a new session gets to connect Remote Control before it counts as dropped
CLAUDE_SESSIONS = paths.HOME / ".claude" / "sessions"  # Claude Code's state file for each running session, by process id
IDLE = "idle"
CONTINUE = "Claude's usage limit stopped you in the middle of your last item, and it has reset: carry on with that item where you left off."


def tmux(a, *args, check=True, stdin=None):
    """A command to the agent's own tmux server, separate from the user's and from every other agent's."""
    return subprocess.run(["tmux", "-L", a["tmux"], *args], capture_output=True, text=True,
                          timeout=TMUX_TIMEOUT, check=check, input=stdin)


def session_alive(a):
    return tmux(a, "has-session", "-t", a["tmux"], check=False).returncode == 0


def session_day():
    """The conversation's day. It changes at 3AM in the user's time zone, not at midnight."""
    return (datetime.now(clock.timezone()) - timedelta(hours=RESET_HOUR)).date().isoformat()


def agent_status(a):
    """The session's status as Claude Code reports it (idle, busy, waiting), or None
    while it isn't listed yet."""
    out = subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True,
                         check=True, timeout=TMUX_TIMEOUT).stdout
    for s in json.loads(out or "[]"):
        if s.get("kind") == "interactive" and s.get("cwd") == str(a["workdir"]):
            return s.get("status")
    return None


def transcript(a, session_id):
    folder = re.sub(r"[^A-Za-z0-9]", "-", str(a["workdir"]))
    return paths.HOME / ".claude" / "projects" / folder / f"{session_id}.jsonl"


def reply_finished(path):
    """True if the conversation's last message is the agent's finished reply (nothing
    waiting for it, nothing typed since). False if it isn't, or there is no conversation yet."""
    if not path.exists():
        return False
    with open(path, "rb") as f:
        f.seek(max(0, path.stat().st_size - TAIL_BYTES))
        lines = f.read().decode("utf-8", errors="ignore").splitlines()
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a line cut by the seek, or still being written
        if row.get("type") in ("assistant", "user"):
            return row["type"] == "assistant" and row["message"].get("stop_reason") == "end_turn"
    return False


def chat_free(a, state):
    """Can the chat take a new message? Claude's own status says idle, or its last reply is
    finished. The second case is when a leftover background shell keeps Claude's status on busy."""
    return agent_status(a) == IDLE or reply_finished(transcript(a, state["id"]))


def todays_session(a, state):
    """Today's conversation; a new one after the 3AM reset, if the agent resets daily."""
    if (a["daily_reset"] and state.get("day") != session_day()) or not state.get("id"):
        state.clear()
        state.update({"id": str(uuid.uuid4()), "day": session_day(),
                      "last_item": None, "compacted": False})
    return state


def start_session(a, state):
    """Prepare the agent (its own prepare, see prepare.py), then open its session with Remote Control on,
    continuing today's conversation."""
    a["prepare"]()
    started = transcript(a, state["id"]).exists()  # the conversation already exists
    which = ["--resume", state["id"]] if started else ["--session-id", state["id"]]
    cmd = ["claude", "--remote-control", a["remote"], "--settings", str(a["settings"]), "--mcp-config", str(a["mcp"]), *which]
    if a["bypass_permissions"]:
        cmd.append("--dangerously-skip-permissions")
    a["workdir"].mkdir(exist_ok=True)
    tmux(a, "new-session", "-d", "-s", a["tmux"], "-x", "200", "-y", "50", "-c", str(a["workdir"]), shlex.join(cmd))
    log.say(a["name"], "session started", "(continuing)" if started else "(new)")


def stop_session(a):
    """Close the session with /exit, or by force after EXIT_TIMEOUT seconds."""
    tmux(a, "send-keys", "-t", a["tmux"], "/exit", "Enter", check=False)
    for _ in range(EXIT_TIMEOUT):
        if not session_alive(a):
            return
        time.sleep(1)
    tmux(a, "kill-session", "-t", a["tmux"], check=False)


def type_in(a, text):
    tmux(a, "load-buffer", "-b", a["tmux"], "-", stdin=text)
    tmux(a, "paste-buffer", "-p", "-d", "-b", a["tmux"], "-t", a["tmux"])
    time.sleep(1)
    tmux(a, "send-keys", "-t", a["tmux"], "Enter")


def usage_paused():
    """True while the agents are off for Claude's usage limit (see usage_guard.py)."""
    return json_files.read(usage_guard.USAGE_GUARD, {}).get("until", 0) > time.time()


def state_file(name):
    """An always-running agent's session state: its conversation's id and day, its last item, and so on."""
    return paths.STATE / f"{name}.json"


def agent(name, prepare=None):
    """The always-running agent `name`, everything about it following from its name and its settings' "session";
    `prepare` prepares it (see prepare.py) before its session starts."""
    own = config_helper.agent_settings(name).get("session", {})
    return {"name": name, "state": state_file(name), "prepare": prepare,
            "settings": paths.STATE / f"{name}-settings.json", "mcp": paths.STATE / f"{name}-mcp.json",
            "workdir": paths.HOME / name, "tmux": name, "remote": name, "remote_checked": 0,
            "bypass_permissions": own.get("bypass_permissions", False), "daily_reset": own.get("daily_reset", True),
            "usage_pause": own.get("usage_pause", True)}


def run(a, interval=5):
    """Run agent `a` until it's stopped: every `interval` seconds, keep its session going and give it its next message.
    run.py does this. It starts a fresh conversation: today's is forgotten, unless its session is still open."""
    if not session_alive(a):
        json_files.write(a["state"], {})
    while True:
        check(a)
        read_queue(a)
        time.sleep(interval)


def read_queue(a):
    """Give the session the oldest message in the agent's queue, if there is one and the session is free for it."""
    found = messages.oldest(a["name"])
    if found is None or not ready(a):
        return
    path, message = found
    give(a, messages.text(path.stem, message))
    path.unlink()
    log.say(a["name"], "given", path.stem)


def ready(a):
    """Whether the session can take something now: it's up, today's, not paused, not owed a "continue", and free."""
    if (a["usage_pause"] and usage_paused()) or not session_alive(a):
        return False
    state = json_files.read(a["state"], {})
    todays = not a["daily_reset"] or state.get("day") == session_day()
    return todays and not state.get("interrupted") and chat_free(a, state)


def give(a, text):
    state = json_files.read(a["state"], {})
    type_in(a, text)
    state.update({"last_item": time.time(), "compacted": False})
    json_files.write(a["state"], state)


def pause(a):
    """Close the session for Claude's usage limit, noting whether it was mid-item, to continue after the reset."""
    state = json_files.read(a["state"], {})
    state["interrupted"] = agent_status(a) != IDLE
    json_files.write(a["state"], state)
    tmux(a, "kill-session", "-t", a["tmux"], check=False)
    log.say(a["name"], "closed for the usage limit")


def keep_remote(a):
    """Every REMOTE_CHECK seconds, turn Remote Control back on if it dropped, so the user can always reach the
    session from claude.ai. Claude Code sets bridgeSessionId in its state when it connects, and clears it when it drops."""
    if time.time() - a["remote_checked"] < REMOTE_CHECK:
        return
    a["remote_checked"] = time.time()
    pid, created = tmux(a, "display-message", "-p", "-t", a["tmux"], "#{pane_pid} #{session_created}").stdout.split()
    if time.time() - int(created) < REMOTE_GRACE:
        return
    state = CLAUDE_SESSIONS / f"{pid}.json"
    if not (state.exists() and json.loads(state.read_text()).get("bridgeSessionId")):
        tmux(a, "send-keys", "-t", a["tmux"], "/remote-control", "Enter")
        log.say(a["name"], "Remote Control dropped: turned it back on")


def check(a):
    """Keep agent `a`'s session going."""
    if a["usage_pause"] and usage_paused():  # off for Claude's usage limit, see usage_guard.py
        if session_alive(a):
            pause(a)
        return
    state = json_files.read(a["state"], {})
    alive = session_alive(a)
    if a["daily_reset"] and alive and state.get("day") not in (None, session_day()):  # 3AM reset
        if chat_free(a, state):  # never cut off an item in progress
            log.say(a["name"], "daily reset: closing yesterday's session")
            stop_session(a)
            json_files.write(a["state"], todays_session(a, state))
        return
    state = todays_session(a, state)
    json_files.write(a["state"], state)
    if not alive:
        start_session(a, state)
        return
    keep_remote(a)
    if not chat_free(a, state):
        return
    if state.get("interrupted"):  # shut off mid-item at the usage limit: continue it
        type_in(a, CONTINUE)
        state["interrupted"] = False
        json_files.write(a["state"], state)
        return

    quiet = state["last_item"] is not None and time.time() - state["last_item"] >= COMPACT_AFTER
    if quiet and not state["compacted"]:
        log.say(a["name"], "compacting after 2 quiet hours")
        type_in(a, "/compact")
        state["compacted"] = True
        json_files.write(a["state"], state)
