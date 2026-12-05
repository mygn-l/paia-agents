"""Messaging an agent: each always-running agent has its own queue (a folder, one file per message, oldest name
first), and anything can put a message in it: the poller (activity, and the user's messages), the scheduler (tasks),
and other agents (the MCP server's send). The agent reads its own queue (session.py). A message is either a task
(a name, and its text if it has one) or a job about activity somewhere (its source, its place, and pointers to it)."""
import json
import time
import uuid

import paths
import json_files
import source_queues


def queue(agent):
    return paths.STATE / f"{agent}-queue"


def send(agent, message):
    json_files.write(queue(agent) / f"{time.time_ns():020d}-{uuid.uuid4().hex[:6]}.json", {"added": time.time(), **message})


def task(agent, name, text=""):
    send(agent, {"name": name, "task": text})


def job(agent, source, place, pointers):
    """A job about activity somewhere: pointers only, the agent reads the content itself."""
    send(agent, {"source": source, "place": place, "pointers": pointers})


def forward(agent, note, links):
    """A job one agent sends another: what needs doing, and the links it's about."""
    job(agent, "forwarded", note, [{"ts": time.time(), "link": link} for link in links])


def oldest(agent):
    """(file, message) for the oldest message in the agent's queue, or None when it's empty."""
    files = sorted(queue(agent).glob("*.json")) if queue(agent).exists() else []
    return (files[0], json.loads(files[0].read_text())) if files else None


def text(name, message):
    """What the agent is given: the task, or the job's pointers, nothing else."""
    if "source" in message:
        return "\n".join([f"[item {name}] {message['source']}, {message['place']}",
                          *source_queues.pointer_lines(message["source"], message["pointers"])])
    return "\n".join(line for line in (f"[item {name}] {message['name']}", message["task"]) if line)
