"""The Slack check, for an agent that receives Slack activity ("slack") or the user's messages ("messages"): every new
message in the user's conversations becomes a pointer in the agent's Slack source queue, and a message the user sends
the Slack app's DM goes straight to the agent. After the agent was off or couldn't reach Slack (no good check for
CATCH_UP_AFTER), the Slack activity it missed goes to it as one catch-up task, if it receives it ("catch-up"), instead of one
task per burst."""
import time
from datetime import datetime

from general import clock
from general import config_helper
from general import env_files
from general import messages
from general import slack

INTERVAL = 10  # seconds between checks
QUIET = 10  # seconds of quiet that finish a burst
STATE_KEYS = ("slack_since", "slack_checked")  # the poller state this check owns
CONVERSATIONS_REFRESH = 300  # seconds the user's list of Slack conversations is remembered
UNKNOWN_CONVERSATION_REFRESH = 30  # least seconds between list refreshes forced by a message from a conversation not in it
CATCH_UP_AFTER = 60 * 60  # seconds without a good Slack check after which missed activity is one catch-up task
CATCH_UP = "catch-up"  # the catch-up task, for the agents that receive it
CATCH_UP_TEXT = ("Slack couldn't be checked from {since} until now. The activity missed in __NAME__'s conversations, one line per conversation:\n"
                 "{conversations}\n"
                 "Read it all, then send __NAME__ one message on Slack: what needs him first, then anything else worth knowing, in a few lines. Leave out what's already handled or doesn't concern him. If some of it needs the code, forward it to the developer as one item.")
PAGE_SIZE = 10


def my_conversations():
    """IDs of every conversation the user is in: channels, private channels, group DMs, DMs."""
    ids, cursor = set(), ""
    while True:
        data = slack.api("users.conversations", types="public_channel,private_channel,mpim,im",
                         exclude_archived="true", limit=200, cursor=cursor)
        ids |= {c["id"] for c in data["channels"]}
        cursor = data.get("response_metadata", {}).get("next_cursor")
        if not cursor:
            return ids


_memory = {"ids": None, "conversations": set(), "fetched": 0.0}


def slack_ids():
    """The user's Slack ID and the agent DM's ID. They never change, so they're looked up once."""
    if _memory["ids"] is None:
        _memory["ids"] = (slack.my_id(), slack.agent_dm())
    return _memory["ids"]


def remembered_conversations(now, force=False):
    """The user's conversations, remembered for CONVERSATIONS_REFRESH seconds. `force` (a message
    came from one not in the list: the user may have just joined it) refreshes sooner, but not
    more often than UNKNOWN_CONVERSATION_REFRESH."""
    age = now - _memory["fetched"]
    if age >= CONVERSATIONS_REFRESH or (force and age >= UNKNOWN_CONVERSATION_REFRESH):
        _memory["conversations"] = my_conversations()
        _memory["fetched"] = now
    return _memory["conversations"]


def new_messages(since):
    """Messages newer than `since` (Slack timestamp), newest first, from one search
    over everything the user can see. Threads included."""
    day = time.strftime("%Y-%m-%d", time.gmtime(float(since) - 2 * 86400))  # 'after:' is by day, in the user's time zone
    found, page = [], 1
    while True:
        data = slack.api("search.messages", query=f"after:{day}", sort="timestamp",
                         sort_dir="desc", count=PAGE_SIZE, page=page)
        matches = data["messages"]["matches"]
        newer = [m for m in matches if float(m["ts"]) > float(since)]
        found += newer
        pages = data["messages"].get("paging", {}).get("pages", 1)
        if len(newer) < len(matches) or page >= pages:
            return found
        page += 1


def catch_up_text(checked, missed):
    """The catch-up task: when Slack was last checked, then per conversation how many
    messages it missed and a link to the first."""
    since = datetime.fromtimestamp(checked, clock.timezone()).strftime("%Y-%m-%d %H:%M %Z")
    lines = []
    for pointers in missed.values():
        first = min(pointers, key=lambda p: p["ts"])
        lines.append(f"- {len(pointers)} message{'s' if len(pointers) > 1 else ''}, from {first['link']}")
    return env_files.render(CATCH_UP_TEXT).format(since=since, conversations="\n".join(lines))


def poll(state, agent, add):
    """First run only records where 'now' is, so old messages aren't replayed. After
    CATCH_UP_AFTER without a check, the missed activity becomes one catch-up task."""
    now = time.time()
    receives = config_helper.agent_settings(agent).get("receives", [])
    since = state.get("slack_since")
    if since is None:
        state.update({"slack_since": f"{now:.6f}", "slack_checked": now})
        return
    checked = state.get("slack_checked")  # absent until the first check that records it
    catching_up = checked is not None and now - checked >= CATCH_UP_AFTER
    missed = {}  # conversation -> pointers, while catching up
    mine = remembered_conversations(now)
    me, agent_dm = slack_ids()
    newest = since
    for m in new_messages(since):
        newest = max(newest, m["ts"], key=float)
        channel = m["channel"]["id"]
        pointer = {"ts": float(m["ts"]), "link": m["permalink"]}
        if channel == agent_dm:
            if m.get("user") == me and "messages" in receives:  # only the user's; the system's own (even a long one Slack split) never come back
                messages.task(agent, "message from the user", f"The user messaged you on Slack: {pointer['link']}")  # no burst: right away
        elif "slack" in receives:
            if channel not in mine:
                mine = remembered_conversations(time.time(), force=True)
            if channel in mine and catching_up:
                missed.setdefault(channel, []).append(pointer)
            elif channel in mine:
                add(channel, pointer)
    if missed and CATCH_UP in receives:
        messages.task(agent, CATCH_UP, catch_up_text(checked, missed))
    state.update({"slack_since": newest, "slack_checked": now})
