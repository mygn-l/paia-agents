"""The MCP server: one service (mcp-server, set up by SETUP.md: main.py mcp-server) that every agent reaches the outside through.
It listens on this machine's localhost only, and each agent connects at its own address (/<agent>: its MCP
config, written when it starts by agents/prepare.py). It offers each agent only what its settings
(agents/<agent>/settings.json) allow, read on every request:
- "tools": tools from its tools folder (message the user, send a file, reply to an email, open or close a link, ...);
- "may_ask": on-demand agents to ask, each through its tool (its settings' "ask", see asking.py: the reviewers, the advisors);
- "may_send": always-running agents it may send a job to (into their queue: messages.py).
A tool module holds TOOLS: a list of {"name", "description", "inputSchema", "run"}, where run(args) returns the
text the agent gets. Nothing untrusted reaches localhost here: each agent's commands run in their own sandboxed
network, and Docker's containers can't reach this machine's localhost."""
import importlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from general import paths
from general import log
from general import config_helper
from general import messages
from mcp_server import asking

PERMISSION_KEYS = ("tools", "may_ask", "may_send")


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
    tools = []
    for module in allowed["tools"]:  # each one a file in mcp_server/tools, with every tool it offers
        tools += importlib.import_module(f"mcp_server.tools.{module}").TOOLS
    for other in allowed["may_ask"]:
        tools.append(asking.tool(other))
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
        result = {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": {"name": paths.MCP_NAME, "version": "1"}}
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


def main(args):
    log.say("MCP server listening on", f"127.0.0.1:{paths.MCP_PORT}")
    ThreadingHTTPServer(("127.0.0.1", paths.MCP_PORT), Handler).serve_forever()
