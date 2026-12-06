"""Where things are: the repo and its main folders, the agents' state on this machine, and the MCP server."""
from pathlib import Path

HOME = Path.home()
REPO = Path(__file__).resolve().parents[1]  # wherever paia-agents was cloned (this file is in its general folder)
BASE = HOME / "paia"
AGENTS = REPO / "agents"  # one folder per agent
INSTRUCTIONS = REPO / "instructions"  # the instructions agents share, one file each: <name>.md (see agents/prepare.py)
STATE = HOME / ".agent-state"  # the agents' state on this machine: their queues, sessions, settings, saved emails
MCP_NAME = "agents"  # the MCP server's name: its tools reach Claude as mcp__agents__<tool>
MCP_PORT = 8460  # the MCP server's port, on this machine's localhost only
