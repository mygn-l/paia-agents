"""What the agents' own files say, read the same way by everything that needs it: each agent's
triggers and prepare step, and the MCP server. An agent's settings (agents/<agent>/settings.json)
list what the poller's activity it receives
("receives": "github", "slack", "email", "messages" from the user, and the "catch-up" and "silence" tasks), the company
sites in its sandbox ("company_sites"), the shared instructions it takes ("instructions": instructions/<name>.md), its
websites ("sites"), its scheduled tasks ("tasks"), and what the MCP server offers it ("tools", "may_ask", "may_send")."""
import json
from datetime import datetime, timedelta

from general import paths
from general import env_files


def read(path):
    return json.loads(path.read_text()) if path.exists() else {}


def agent_settings(agent):
    return read(paths.AGENTS / agent / "settings.json")


def shared_instructions(settings):
    """The shared instructions an agent's settings take. Raises on one that isn't a file in instructions/."""
    unknown = [s for s in settings.get("instructions", []) if not (paths.INSTRUCTIONS / f"{s}.md").exists()]
    if unknown:
        raise SystemExit(f"no such instructions: {', '.join(unknown)} (they are the files in {paths.INSTRUCTIONS})")
    return settings.get("instructions", [])


def sites():
    """Every agent's websites, by name: each one's "folder" in the home folder, where it's installed with its .env,
    and the "url" it runs at."""
    return {name: s for agent in agents() for name, s in agent_settings(agent).get("sites", {}).items()}


def site_env(site):
    """The website's .env: its MONGODB_URI, and the NAME and PASSWORD that sign in to it."""
    return paths.HOME / site["folder"] / ".env"


def tasks_of(agent):
    """The agent's scheduled tasks, by name: each one's "time" (see task_time) and "prompt" (see task_prompt)."""
    return agent_settings(agent).get("tasks", {})


def task_time(task):
    """The task's time of day ("HH:MM"). It's given as "HH:MM", or as {"profile": KEY, "minutes_before": N} or
    {"profile": KEY, "minutes_after": N}: N minutes before or after the time KEY holds in profile.env."""
    time = task["time"]
    if not isinstance(time, dict):
        return time
    at = datetime.strptime(env_files.profile()[time["profile"]], "%H:%M") + timedelta(minutes=time.get("minutes_after", 0) - time.get("minutes_before", 0))
    return at.strftime("%H:%M")


def task_prompt(task):
    """What the agent is given for the task: its "prompt" (a list of lines), with the profile filled in."""
    return env_files.render("\n".join(task["prompt"]))


def agents():
    """Every agent, by its folder's name."""
    return sorted(p.name for p in paths.AGENTS.iterdir() if (p / "instructions.md").exists())


def runs_always(agent):
    """Every agent runs always, except an on-demand one: its settings say how it's asked ("ask", see asking.py)."""
    return "ask" not in agent_settings(agent)
