"""Runs an always-running agent, by its folder's name: main.py agent <agent>. Its service, agent@<agent>, does.
Everything about the agent comes from its folder (agents/<agent>: instructions.md and settings.json). It runs, each on
its own: its session (session.py), and its triggers, which message it: its poller (the sources it receives) and its
scheduler (its tasks). An error any of them doesn't catch stops the agent, which stays stopped until it's started again."""
import sys
import threading
import time

from triggers import poller
from agents import prepare
from triggers import scheduler
from agents import session


def main(args):
    name = args[0]
    a = session.agent(name, lambda: prepare.prepare_agent(name))
    parts = [(f"{name} session", lambda: session.run(a)), *poller.loops(name), *scheduler.loops(name)]
    threads = [threading.Thread(target=loop, name=part, daemon=True) for part, loop in parts]
    for t in threads:
        t.start()
    while all(t.is_alive() for t in threads):
        time.sleep(1)
    sys.exit(1)
