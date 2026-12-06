"""What the developer has been doing, for another agent to look at without talking to it: its recent steps, read from
its conversation file. Only what it said, the items it was given, and what each tool call was for (a command's
description, a file's name): never a command, a file's content or a tool's result, so no code is shown. A tool of the
MCP server."""
import json
from datetime import datetime
from pathlib import Path

from general import clock
from general import json_files
from agents import session

AGENT = "developer"
TAIL_BYTES = 2 * 1024 * 1024  # how much of the conversation's end is read
STEPS, STEPS_MAX = 30, 100  # steps shown unless asked for more, and at most
SAID_MAX = 400  # characters of what it said, per step


def when(timestamp):
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(clock.timezone()).strftime("%H:%M")


def tool_step(block):
    """What a tool call was for, without its command or content."""
    name, args = block.get("name", ""), block.get("input") or {}
    if args.get("description"):
        return f"{name}: {args['description']}"
    if args.get("file_path"):
        return f"{name}: {Path(args['file_path']).name}"
    return name.removeprefix("mcp__agents__")


def steps(rows):
    found = []
    for row in rows:
        content, at = (row.get("message") or {}).get("content"), row.get("timestamp")
        if row.get("type") == "user" and isinstance(content, str) and at:
            found.append(f"{when(at)} given: {content.splitlines()[0][:SAID_MAX]}")
        elif row.get("type") == "assistant" and isinstance(content, list) and at:
            for block in content:
                if block.get("type") == "text" and block["text"].strip():
                    found.append(f"{when(at)} said: {' '.join(block['text'].split())[:SAID_MAX]}")
                elif block.get("type") == "tool_use":
                    found.append(f"{when(at)} used {tool_step(block)}")
    return found


def developer_activity(args):
    count = max(1, min(int(args.get("steps") or STEPS), STEPS_MAX))
    a = session.agent(AGENT)
    state = json_files.read(a["state"], {})
    path = session.transcript(a, state["id"]) if state.get("id") else None
    if path is None or not path.exists():
        return f"The {AGENT} has no conversation yet today."
    with open(path, "rb") as f:
        f.seek(max(0, path.stat().st_size - TAIL_BYTES))
        lines = f.read().decode("utf-8", errors="ignore").splitlines()
    rows = []
    for line in lines:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue  # a line cut by the seek, or still being written
    status = session.agent_status(a) if session.session_alive(a) else "closed"
    return "\n".join([f"The {AGENT} is {status or 'starting'}. Its last {count} steps, oldest first ({clock.timezone()} time):",
                      *steps(rows)[-count:]])


TOOLS = [{"name": "developer_activity", "run": developer_activity,
          "description": "See what the developer has been doing lately, without talking to it: whether it's busy, and its "
                         "recent steps (what it was given, what it said, what each tool call was for). No code is shown.",
          "inputSchema": {"type": "object", "properties": {
              "steps": {"type": "integer", "description": f"how many recent steps, {STEPS} by default, at most {STEPS_MAX}"}}}}]
