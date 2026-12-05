"""Message the user on Slack, as the app's bot. It always goes to the user and nowhere else, and always
starts with "Claude: ". A tool of the MCP server; it also runs alone: notify_me.py "message"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402
import slack  # noqa: E402


def notify_me(args):
    slack.send_to_me(args["text"])
    return "sent to the user on Slack"


TOOLS = [{"name": "notify_me", "run": notify_me,
          "description": "Message the user on Slack, as the app's bot. It always goes to him and nowhere else.",
          "inputSchema": {"type": "object", "required": ["text"], "properties": {"text": {"type": "string"}}}}]

if __name__ == "__main__":
    print(notify_me({"text": sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()}))
