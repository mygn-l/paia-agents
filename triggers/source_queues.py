"""The source queues, each agent's own: each of its checks (Slack, GitHub, email) puts a pointer to each new thing here,
under its place (a Slack conversation, a PR, an email thread), until its poller messages it the place's finished burst.
Pointers only: the agent reads the content itself (an email's is saved on this machine for it)."""
import paths
import json_files
import mail

SOURCE_QUEUES = paths.STATE / "source-queues"  # <agent>/slack.json, <agent>/github.json, <agent>/email.json


def queue_file(agent, source):
    return SOURCE_QUEUES / agent / f"{source}.json"


def add_pointer(agent, source, place, pointer):
    """Put a pointer ({"ts": seconds, ...}) into the agent's `source` queue, under `place`."""
    queue = json_files.read(queue_file(agent, source), {})
    queue.setdefault(place, []).append(pointer)
    json_files.write(queue_file(agent, source), queue)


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
