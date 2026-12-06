"""Message the user on Slack, as the app's bot. It always goes to the user and nowhere else, and always
starts with "Claude: ". A tool of the MCP server; it also runs alone: main.py notify "message"
"""
import sys

from general import slack


def notify_me(args):
    slack.send_to_me(args["text"])
    return "sent to the user on Slack"


TOOLS = [{"name": "notify_me", "run": notify_me,
          "description": "Message the user on Slack, in his DM with the app, starting with \"Claude: \". It always goes to him and nowhere else.",
          "inputSchema": {"type": "object", "required": ["text"], "properties": {"text": {"type": "string"}}}}]

def main(args):
    print(notify_me({"text": args[0] if args else sys.stdin.read()}))
