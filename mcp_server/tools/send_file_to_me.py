"""Send the user a file on Slack, as the app's bot, with a short note. It always goes to the user and nowhere
else, and the note always starts with "Claude: ". A tool of the MCP server. The server runs outside
the sandbox, so it refuses the files the sandbox keeps from the agents: the secrets."""
from pathlib import Path

from general import paths
from general import env_files
from general import config_helper
from general import slack

SECRETS = [env_files.PROFILE, env_files.COMPANY, paths.BASE / "profile.env", paths.HOME / ".claude" / ".credentials.json", paths.HOME / ".config"]

SECRETS += [config_helper.site_env(s) for s in config_helper.sites().values()]


def send_file_to_me(args):
    path = Path(args["path"]).expanduser().resolve()
    if any(path == s.resolve() or s.resolve() in path.parents for s in SECRETS):
        raise PermissionError(f"{path} holds secrets: it is never sent")
    slack.send_file_to_me(path, args["note"])
    return "file sent to the user on Slack"


TOOLS = [{"name": "send_file_to_me", "run": send_file_to_me,
          "description": "Send the user a file (like a PDF or an image) on Slack, in his DM with the app, with a short note starting with \"Claude: \". It always goes to him and nowhere else.",
          "inputSchema": {"type": "object", "required": ["path", "note"], "properties": {
              "path": {"type": "string", "description": "the file's full path"}, "note": {"type": "string"}}}}]
