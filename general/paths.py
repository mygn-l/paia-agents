"""Where things are: the repo and its main folders, the agents' state on this machine, and every folder code can
be in. Importing this lets every part import the code in every other folder, so every entry point imports it first."""
import sys
from pathlib import Path

HOME = Path.home()
REPO = Path(__file__).resolve().parents[1]  # wherever paia-agents was cloned (this file is in its general folder)
BASE = HOME / "paia"
AGENTS = REPO / "agents"  # one folder per agent
SKILLS = REPO / "skills"  # one folder per skill: what it adds to an agent (see agents/prepare.py)
STATE = HOME / ".agent-state"  # the agents' state on this machine: their queues, sessions, settings, saved emails
FOLDERS = [REPO / "general", AGENTS, REPO / "triggers", REPO / "usage-guard",
           REPO / "alerts", REPO / "mcp-server", REPO / "mcp-server" / "tools", REPO / "commands",
           *sorted(p for p in [*AGENTS.iterdir(), *SKILLS.iterdir()] if p.is_dir() and p.name != "__pycache__")]  # where code can be
for folder in FOLDERS:
    if str(folder) not in sys.path:
        sys.path.append(str(folder))
