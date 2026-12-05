"""An agent's poller, run by the agent's own service (agents/run.py): it runs each check the agent needs (Slack, email,
GitHub, from its settings' "receives") on its own timer, and messages the agent each finished burst of activity. A
place's burst is finished once it has been quiet for that source's quiet time (see source_queues.py)."""
import threading
import time

import paths
import json_files
import log
import config_helper
import email_check
import github_check
import messages
import slack_check
import source_queues

SOURCES = {"slack": slack_check, "github": github_check, "email": email_check}  # each has poll(state, agent), INTERVAL, QUIET, STATE_KEYS
state_lock = threading.Lock()


def state_file(agent):
    return paths.STATE / f"{agent}-poller.json"


def checks(agent):
    """The sources whose check the agent needs: those it receives, and Slack for the user's messages."""
    receives = config_helper.agent_settings(agent).get("receives", [])
    return [s for s in SOURCES if s in receives or (s == "slack" and "messages" in receives)]


def split_bursts(pointers, quiet, now):
    """Pointers of one place, split into bursts: pointers less than `quiet` seconds
    apart are one burst. Returns (finished bursts, pointers still waiting). The last
    burst is finished only once `quiet` seconds have passed since its last pointer."""
    pointers = sorted(pointers, key=lambda p: p["ts"])
    bursts = []
    for p in pointers:
        if bursts and p["ts"] - bursts[-1][-1]["ts"] < quiet:
            bursts[-1].append(p)
        else:
            bursts.append([p])
    if bursts and now < bursts[-1][-1]["ts"] + quiet:
        return bursts[:-1], bursts[-1]
    return bursts, []


def move_finished_bursts(agent, source, now):
    """Message the agent every finished burst of its `source` queue. Returns how many."""
    queue = json_files.read(source_queues.queue_file(agent, source), {})
    moved, waiting = 0, {}
    for place, pointers in queue.items():
        finished, rest = split_bursts(pointers, SOURCES[source].QUIET, now)
        for burst in finished:
            messages.job(agent, source, place, burst)
            moved += 1
        if rest:
            waiting[place] = rest
    json_files.write(source_queues.queue_file(agent, source), waiting)
    return moved


def tick(agent, source):
    """One check of `source` for `agent`. Its sources run on separate timers at the same time, so each reads
    and writes only the state keys it owns, under a lock, and never overwrites another's."""
    keys = SOURCES[source].STATE_KEYS
    with state_lock:
        saved = json_files.read(state_file(agent), {})
    mine = {k: saved[k] for k in keys if k in saved}
    try:
        SOURCES[source].poll(mine, agent)
    except Exception as e:  # handled here: the next check tries again
        log.say(f"{agent} poller ({source}) check didn't finish, the next one tries again:", f"{type(e).__name__}: {e}")
    with state_lock:
        saved = json_files.read(state_file(agent), {})
        saved.update(mine)
        json_files.write(state_file(agent), saved)
    moved = move_finished_bursts(agent, source, time.time())
    if moved:
        log.say(agent, source, ":", moved, "finished burst(s) messaged")


def loops(agent):
    """(name, loop) for each check the agent needs, each on its own timer."""
    def loop(source):
        while True:
            tick(agent, source)
            time.sleep(SOURCES[source].INTERVAL)
    return [(f"{agent} poller ({source})", lambda source=source: loop(source)) for source in checks(agent)]
