"""What the agents' and the skills' own files say, read the same way by everything that needs it: each agent's
triggers and prepare step, and the MCP server. An agent's settings (agents/<agent>/settings.json)
list what the poller's activity it receives
("receives": "github", "slack", "email", "messages" from the user), the company sites in its sandbox
("company_sites"), the skills it takes ("skills"), the tasks it takes ("tasks": each a skill), and what the MCP
server offers it ("tools", "may_ask", "may_send"). A skill (skills/<skill>) may have settings, with the tools
it brings ("tools"), and a task.json, with its time of day if it's a task that's scheduled (see task_time)."""
import json
from datetime import datetime, timedelta

import paths
import env_files


def read(path):
    return json.loads(path.read_text()) if path.exists() else {}


def agent_settings(agent):
    return read(paths.AGENTS / agent / "settings.json")


def site(skill):
    """The website a skill is for ("site" in its settings): its "folder" in the home folder, where it's installed with
    its .env, and the "url" it runs at. None for a skill that isn't a website's."""
    return skill_settings(skill).get("site")


def sites():
    """Every skill's website, by skill."""
    return {p.name: s for p in sorted(paths.SKILLS.iterdir()) if p.is_dir() and (s := site(p.name))}


def site_env(site):
    """The website's .env: its MONGODB_URI, and the NAME and PASSWORD that sign in to it."""
    return paths.HOME / site["folder"] / ".env"


def installed(skill):
    """A website's skill counts only once that website is installed."""
    s = site(skill)
    return not s or site_env(s).exists()


def taken(settings):
    """Every skill an agent's settings take: its skills, then its tasks, each once, without a website's that isn't installed."""
    return [p for p in dict.fromkeys([*settings.get("skills", []), *settings.get("tasks", [])]) if installed(p)]


def skills_of(agent):
    return taken(agent_settings(agent))


def tasks_of(agent):
    """The tasks `agent` takes."""
    return agent_settings(agent).get("tasks", [])


def task_time(skill):
    """The task's time of day ("HH:MM") if it's scheduled, None if something else hands it out. Its task.json gives
    it as "HH:MM", or as {"profile": KEY, "minutes_before": N} or {"profile": KEY, "minutes_after": N}: N minutes before
    or after the time KEY holds in profile.env."""
    time = read(paths.SKILLS / skill / "task.json").get("time")
    if not isinstance(time, dict):
        return time
    at = datetime.strptime(env_files.profile()[time["profile"]], "%H:%M") + timedelta(minutes=time.get("minutes_after", 0) - time.get("minutes_before", 0))
    return at.strftime("%H:%M")


def skill_settings(skill):
    return read(paths.SKILLS / skill / "settings.json")


def agents():
    """Every agent, by its folder's name."""
    return sorted(p.name for p in paths.AGENTS.iterdir() if (p / "instructions.md").exists())


def runs_always(agent):
    """Every agent runs always, except an on-demand one: its settings say how it's asked ("ask", see asking.py)."""
    return "ask" not in agent_settings(agent)
