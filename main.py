"""Starts any part of the agents: python3 -E -s main.py <part> [arguments]. Each part is a module with main(arguments).
- agent <name>: an always-running agent, with its triggers (agents/run.py); its service, agent@<name>, runs it
- mcp-server: the MCP server (mcp_server/server.py); its service, mcp-server, runs it
- alerts: the alert service (system/alerts.py); its service, alerts, runs it
- status-line: the agents' status line and usage guard (system/usage_guard.py); Claude Code runs it
- ask <agent> key=value ...: ask an on-demand agent yourself (mcp_server/asking.py)
- notify "message": message the user on Slack (mcp_server/tools/notify_me.py)"""
import importlib
import sys

PARTS = {"agent": "agents.run", "mcp-server": "mcp_server.server", "alerts": "system.alerts",
         "status-line": "system.usage_guard", "ask": "mcp_server.asking", "notify": "mcp_server.tools.notify_me"}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in PARTS:
        sys.exit(f"usage: main.py <{'|'.join(PARTS)}> [arguments]")
    importlib.import_module(PARTS[sys.argv[1]]).main(sys.argv[2:])
