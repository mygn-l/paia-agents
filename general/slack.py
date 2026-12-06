"""Slack: calling its API, and messaging the user (a DM from the Slack app's bot)."""
import json
import urllib.parse
import urllib.request
from pathlib import Path

from general import env_files

PREFIX = "Claude: "  # starts every message the system sends, so it's clear it isn't the user's
TIMEOUT = 30


def api(method, token="SLACK_USER_TOKEN", **params):
    """Call Slack, with the user's token unless another is named. Raises if Slack says it failed."""
    req = urllib.request.Request(
        f"https://slack.com/api/{method}", data=urllib.parse.urlencode(params).encode(),
        headers={"Authorization": "Bearer " + env_files.secret(token)})
    data = json.load(urllib.request.urlopen(req, timeout=TIMEOUT))
    if not data.get("ok"):
        raise RuntimeError(f"Slack {method}: {data.get('error')}")
    return data


def my_id():
    """The user's Slack user ID (the user token is his)."""
    return api("auth.test")["user_id"]


def agent_dm():
    """The DM between the user and the Slack app's bot: the only place messages to the user go,
    and where the user's messages to the agent come from. Looked up, so a new app just works."""
    return api("conversations.open", token="SLACK_BOT_TOKEN", users=my_id())["channel"]["id"]


def send_to_me(text):
    """Message the user as the Slack app's bot (so he's notified), starting with "Claude: "."""
    api("chat.postMessage", token="SLACK_BOT_TOKEN", channel=agent_dm(), text=PREFIX + text)


def send_file_to_me(path, note):
    """Upload a file to the user's DM with the app's bot, with a note starting with "Claude: "."""
    data = Path(path).read_bytes()
    up = api("files.getUploadURLExternal", token="SLACK_BOT_TOKEN", filename=Path(path).name, length=len(data))
    urllib.request.urlopen(urllib.request.Request(up["upload_url"], data=data), timeout=TIMEOUT)
    api("files.completeUploadExternal", token="SLACK_BOT_TOKEN", channel_id=agent_dm(),
        files=json.dumps([{"id": up["file_id"], "title": Path(path).name}]),
        initial_comment=PREFIX + note)
