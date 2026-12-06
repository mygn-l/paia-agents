"""Messaging an agent: each always-running agent has its own queue (a folder, one file per message, oldest name
first), and anything can put a message in it: the poller (activity, and the user's messages), the scheduler (tasks),
and other agents (the MCP server's send). The agent reads its own queue (session.py). A message is either a task
(a name, and its text if it has one) or a job about activity somewhere (its source, its place, and pointers to it)."""
import json
import time
import uuid

from general import paths
from general import json_files
from general import mail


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


def pointer_lines(source, pointers):
    """An item's pointers as lines for the agent: links (or email files), nothing else."""
    lines = []
    for p in pointers:
        if source == "email":
            lines.append(f"email {p['id']}: {mail.EMAILS_LIST / (p['id'] + '.txt')}")
        elif source == "github":
            lines.append(f"{p['kind']}: {p['link']}")
        else:
            lines.append(p["link"])
    return lines


JOB_HEADERS = {  # what a job is, by its source, with {place} filled in
    "slack": "New activity in one of the user's Slack conversations ({place}): read it with Slack's read tools.",
    "github": "New GitHub activity on {place}:",
    "email": "New emails in one thread of the user's inbox, saved on this machine: read their files.",
    "forwarded": "Forwarded to you: {place}",
}


def text(name, message):
    """What the agent is given: the task, or what the job is and its pointers, nothing else."""
    if "source" in message:
        return "\n".join([f"[item {name}] " + JOB_HEADERS[message["source"]].format(place=message["place"]),
                          *pointer_lines(message["source"], message["pointers"])])
    return "\n".join(line for line in (f"[item {name}] {message['name']}", message["task"]) if line)
