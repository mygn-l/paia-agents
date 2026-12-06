"""An agent's scheduler, run by the agent's own service (agents/run.py): once a minute, it messages the agent each of
its scheduled tasks ("tasks" in its settings, each with a time of day and a prompt) when their time comes, once a day,
and the silence check, if it receives it ("silence"), once no agent has had an item for 2 hours."""
import time
from datetime import datetime

from general import paths
from general import clock
from general import json_files
from general import log
from general import config_helper
from general import env_files
from general import messages
from agents import session

CHECK_INTERVAL = 60  # seconds between checks
SILENCE = "silence"  # the silence check's task
SILENCE_TEXT = "No Slack activity, GitHub events or emails have come in for 2 hours, for you or the developer. Judge whether that's weird, for example on a work day. If it's weird, look for the cause yourself, then message __NAME__ what you found. If it's normal, stop without messaging him."
SILENCE_AFTER = 2 * 60 * 60  # seconds without any item for any agent before the silence check


def state_file(agent):
    """The last day each of the agent's scheduled tasks was given, and its last silence check."""
    return paths.STATE / f"{agent}-scheduler.json"


def check(agent):
    """Give every one of the agent's tasks whose time has come today and that wasn't given today yet.
    A task first seen after its time today waits until tomorrow, so turning the
    agent on in the evening doesn't send the morning news."""
    now = datetime.now(clock.timezone())
    today, time_now = now.date().isoformat(), now.strftime("%H:%M")
    state = json_files.read(state_file(agent), {})
    for task, spec in config_helper.tasks_of(agent).items():
        time_of_day = config_helper.task_time(spec)
        if task not in state:
            state[task] = today if time_now >= time_of_day else None
        elif state[task] != today and time_now >= time_of_day:
            messages.task(agent, task, config_helper.task_prompt(spec))
            state[task] = today
            log.say("scheduled task given:", agent, task)
    if SILENCE in config_helper.agent_settings(agent).get("receives", []):
        check_silence(agent, state)
    json_files.write(state_file(agent), state)


def check_silence(agent, state):
    """Give the silence check once no agent has had an item for SILENCE_AFTER seconds, counting from
    the last item any was given or the agent's last silence check, whichever is later. It waits while the
    agent's queue holds anything, and until its 2-quiet-hours compaction ran, so the check never keeps the
    compaction from happening."""
    sessions = {a: json_files.read(session.state_file(a), {}) for a in config_helper.agents() if config_helper.runs_always(a)}
    last = max([s.get("last_item") or 0 for s in sessions.values()] + [state.get(SILENCE) or 0])
    if not last:  # nothing to count from yet: start counting now
        state[SILENCE] = time.time()
        return
    if time.time() - last < SILENCE_AFTER:
        return
    own = sessions[agent]
    if not (own.get("compacted") or not own.get("last_item")) or messages.oldest(agent):
        return
    messages.task(agent, SILENCE, env_files.render(SILENCE_TEXT))
    state[SILENCE] = time.time()
    log.say("scheduled task given:", agent, SILENCE)


def loops(agent):
    """(name, loop): the agent's scheduler, every CHECK_INTERVAL seconds."""
    def loop():
        while True:
            check(agent)
            time.sleep(CHECK_INTERVAL)
    return [(f"{agent} scheduler", loop)]
