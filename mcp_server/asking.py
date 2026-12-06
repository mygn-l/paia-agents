"""Asking an on-demand agent: an agent whose settings have "ask" is asked through one tool of the MCP server, and runs
as its own one-off Claude session, prepared from its folder (prepare.py), with its instructions added to Claude's own,
its settings, and its connection to the MCP server; its answer comes back. Its "ask" says:
- "tool", "description", "arguments" (each a JSON schema) and "required": the tool the asking agent sees;
- "prompt": what the agent is given, with each {argument} filled in (an empty one if it wasn't given);
- "folder": the argument that names the folder it runs in; without it, it runs in an empty folder, with nothing to read;
- "builtin_tools": the only Claude tools it has (its settings allow the rest it may use), if it's limited;
- "browse": the argument that names a site on this machine, which it gets a Chrome for that can reach that site only,
  with no other tools than its MCP ones; a site the developer shared from its sandbox is brought out for the time
  of the ask (links.py);
- "timeout_minutes": how long it may take (10 by default).
Run it alone with: main.py ask <agent> key=value ... (true and false are yes and no; a value starting
with [ or { is JSON). It prints the agent's answer."""
import json
import os
import signal
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

from general import paths
from general import config_helper
from agents import prepare
from mcp_server.tools.links import answers, bring, share_command, site_socket

TIMEOUT_MINUTES = 10
PLAYWRIGHT = paths.STATE / "ui-reviewer" / "node_modules" / ".bin" / "playwright-mcp"  # Chrome for an agent that browses, installed by SETUP.md
CHROME = "/usr/bin/google-chrome-stable"  # installed by the base
LOCAL = ("localhost", "127.0.0.1")
NO_PROXY = "http://127.0.0.1:9"  # nothing listens there, so Chrome reaches only what bypasses it: this machine


def browser(url, folder):
    """(the Chrome MCP server for a site on this machine, which reaches that site only, and the process bringing the
    site out of the developer's sandbox, or None if it answers already)."""
    u = urlparse(url)
    if u.scheme not in ("http", "https") or u.hostname not in LOCAL:
        raise ValueError(f"not a site on this machine: {url}")
    port = u.port or (443 if u.scheme == "https" else 80)
    if not answers(port) and not site_socket(port).exists():
        raise RuntimeError(f"nothing answers on port {port}. If the site is in your sandbox, start it together with "
                           f"`{share_command(port)}`, in one background command, then ask again.")
    brought = None if answers(port) else bring(port)
    return {"command": str(PLAYWRIGHT),
            "args": ["--headless", "--isolated", "--executable-path", CHROME, "--output-dir", folder,
                     "--proxy-server", NO_PROXY, "--proxy-bypass", ",".join(LOCAL),
                     "--allowed-origins", f"{u.scheme}://{u.netloc}"]}, brought


def run(agent, args):
    """The agent's answer to `args`, as text. Raises if it fails."""
    ask = config_helper.agent_settings(agent)["ask"]
    prepare.prepare(agent)
    prompt = ask["prompt"].format_map(defaultdict(str, args)).strip()
    flags, env = [], None
    if "builtin_tools" in ask:
        flags += ["--tools", ask["builtin_tools"]]
    brought = None
    with tempfile.TemporaryDirectory() as empty:
        try:
            mcp = paths.STATE / f"{agent}-mcp.json"
            if "browse" in ask:
                servers = json.loads(mcp.read_text())["mcpServers"]
                chrome, brought = browser(args[ask["browse"]], empty)
                mcp = Path(empty, "mcp.json")
                mcp.write_text(json.dumps({"mcpServers": {**servers, "chrome": chrome}}))
                flags += ["--tools", "", "--strict-mcp-config"]
                env = {**os.environ, "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}
            folder = Path(args[ask["folder"]]).expanduser().resolve() if "folder" in ask else empty
            r = subprocess.run(["claude", "-p", prompt,
                                "--append-system-prompt-file", str(paths.AGENTS / agent / "instructions.md"),
                                "--settings", str(paths.STATE / f"{agent}-settings.json"), "--mcp-config", str(mcp), *flags],
                               cwd=folder, capture_output=True, text=True, env=env,
                               timeout=ask.get("timeout_minutes", TIMEOUT_MINUTES) * 60)
        finally:
            if brought:  # socat and its connections: its own process group
                os.killpg(brought.pid, signal.SIGTERM)
    if r.returncode != 0:
        raise RuntimeError(f"{agent} failed: {(r.stderr or r.stdout).strip()[-500:]}")
    return r.stdout.strip() or "Nothing to report."


def tool(agent):
    """The MCP server's tool that asks `agent`."""
    ask = config_helper.agent_settings(agent)["ask"]
    return {"name": ask["tool"], "description": ask["description"], "run": lambda args: run(agent, args),
            "inputSchema": {"type": "object", "required": ask.get("required", []), "properties": ask["arguments"]}}


def main(argv):
    agent, args = argv[0], {}
    for pair in argv[1:]:
        key, _, value = pair.partition("=")
        args[key] = {"true": True, "false": False}.get(value, json.loads(value) if value[:1] in "[{" else value)
    print(run(agent, args))
