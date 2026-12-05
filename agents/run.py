"""Runs an always-running agent, by its folder's name: python3 -I run.py <agent>. Its service, agent@<agent>, does.
Everything about the agent comes from its folder (agents/<agent>: instructions.md and settings.json). It runs, each on
its own: its session (session.py), and its triggers, which message it: its poller (the sources it receives) and its
scheduler (its tasks). An error any of them doesn't catch stops the agent, which stays stopped until it's started again."""
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import poller  # noqa: E402
import prepare  # noqa: E402
import scheduler  # noqa: E402
import session  # noqa: E402

if __name__ == "__main__":
    name = sys.argv[1]
    a = session.agent(name, lambda: prepare.prepare_agent(name))
    parts = [(f"{name} session", lambda: session.run(a)), *poller.loops(name), *scheduler.loops(name)]
    threads = [threading.Thread(target=loop, name=part, daemon=True) for part, loop in parts]
    for t in threads:
        t.start()
    while all(t.is_alive() for t in threads):
        time.sleep(1)
    sys.exit(1)
