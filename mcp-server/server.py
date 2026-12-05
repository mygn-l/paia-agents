"""The MCP server: one service (mcp-server, set up by SETUP.md) that every agent reaches the outside through.
It listens on this machine's localhost only, and each agent connects at its own address (/<agent>: its MCP
config, written when it starts by agents/prepare.py). It offers each agent only what its settings
(agents/<agent>/settings.json) allow, read on every request:
- "tools": tools from its tools folder (message the user, send a file, reply to an email, open or close a link, ...);
- "may_ask": on-demand agents to ask, each through its tool (its settings' "ask", see asking.py: the reviewers, the advisors);
- "may_send": always-running agents it may send a job to (into their queue: messages.py);
- "skills": each skill it takes brings the tools its settings name ("tools" in skills/<skill>/settings.json).
A tool module holds TOOLS: a list of {"name", "description", "inputSchema", "run"}, where run(args) returns the
text the agent gets. Nothing untrusted reaches localhost here: each agent's commands run in their own sandboxed
network, and Docker's containers can't reach this machine's localhost."""
import importlib.util
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import log  # noqa: E402
import config_helper  # noqa: E402
import messages  # noqa: E402
import asking  # noqa: E402

NAME = "agents"  # the server's name: its tools reach Claude as mcp__agents__<tool>
PORT = 8460  # on this machine's localhost only
PERMISSION_KEYS = ("tools", "may_ask", "may_send", "skills")
TOOLS = Path(__file__).resolve().parent / "tools"  # one file per tool module
TOOL_TIMEOUT_MS = 60 * 60 * 1000  # how long Claude waits on a tool: a review takes up to 30 minutes
_modules, _modules_lock = {}, threading.Lock()


def connection(agent):
    """The MCP config that connects `agent` to this server, at its own address."""
    return {"mcpServers": {NAME: {"type": "http", "url": f"http://127.0.0.1:{PORT}/{agent}", "timeout": TOOL_TIMEOUT_MS}}}


def load(path):
    """The TOOLS of the module at `path`, loaded once."""
    with _modules_lock:
        if path not in _modules:
            spec = importlib.util.spec_from_file_location(f"{path.parent.name.replace('-', '_')}_{path.stem}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            _modules[path] = getattr(module, "TOOLS", [])  # machinery behind the tools (like asking.py) offers none
        return _modules[path]


def send_tool(allowed):
    def run(args):
        agent, note, links = args["agent"], args["note"], args.get("links", [])
        if agent not in allowed:
            raise PermissionError(f"you may not send to {agent}")
        messages.forward(agent, note, links)
        return f"sent to the {agent}"
    return {"name": "send", "run": run,
            "description": "Send a job to an always-running agent: what needs doing, and the links it's about "
                           "(Slack messages, GitHub activity, or email files). It's done in its own time; nothing comes back.",
            "inputSchema": {"type": "object", "required": ["agent", "note"], "properties": {
                "agent": {"type": "string", "enum": allowed},
                "note": {"type": "string", "description": "what needs doing"},
                "links": {"type": "array", "items": {"type": "string"}}}}}


def tools_for(agent):
    """Every tool `agent` may use, by name."""
    settings = config_helper.agent_settings(agent)
    allowed = {key: settings.get(key, []) for key in PERMISSION_KEYS}
    allowed["skills"] = config_helper.taken(settings)  # its tasks are skills too
    tools = []
    for module in allowed["tools"]:  # each one a file in TOOLS, with every tool it offers
        tools += load(TOOLS / f"{module}.py")
    for other in allowed["may_ask"]:
        tools.append(asking.tool(other))
    for skill in allowed["skills"]:
        for module in config_helper.skill_settings(skill).get("tools", []):
            tools += load(TOOLS / f"{module}.py")
    if allowed["may_send"]:
        tools.append(send_tool(allowed["may_send"]))
    return {t["name"]: t for t in tools}


def answer(agent, request):
    """The answer to one JSON-RPC message from `agent`, or None for a notification."""
    method, rid = request.get("method"), request.get("id")
    if rid is None:
        return None
    if method == "initialize":
        version = request.get("params", {}).get("protocolVersion", "2025-06-18")
        result = {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": {"name": NAME, "version": "1"}}
    elif method == "tools/list":
        result = {"tools": [{k: t[k] for k in ("name", "description", "inputSchema")} for t in tools_for(agent).values()]}
    elif method == "tools/call":
        params = request.get("params", {})
        tool = tools_for(agent).get(params.get("name"))
        try:
            if tool is None:
                raise PermissionError(f"no tool {params.get('name')} for the {agent}")
            text, failed = tool["run"](params.get("arguments") or {}), False
        except Exception as e:  # the agent gets the failure as the tool's answer and decides what to do
            text, failed = f"{type(e).__name__}: {e}", True
        result = {"content": [{"type": "text", "text": str(text)}], "isError": failed}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"no method {method}"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


class Handler(BaseHTTPRequestHandler):
    """Each request in its own thread (ThreadingHTTPServer), so a long review holds up no one else."""

    def do_POST(self):
        agent = self.path.split("?")[0].strip("/")
        if not agent or not (paths.AGENTS / agent / "settings.json").exists():
            self.send_error(404, f"no agent {agent}")
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        answers = [a for a in (answer(agent, m) for m in (body if isinstance(body, list) else [body])) if a is not None]
        if not answers:  # only notifications
            self.send_response(202)
            self.end_headers()
            return
        data = json.dumps(answers if isinstance(body, list) else answers[0]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # no stream of messages from the server: everything is an answer to a request
        self.send_error(405)

    def log_message(self, *args):  # each request isn't worth a line in the log
        pass


if __name__ == "__main__":
    log.say("MCP server listening on", f"127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
