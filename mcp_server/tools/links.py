"""Public links to what runs on this machine: a port, a website, or the code editor, file manager, LibreOffice or
Obsidian (through the base's tunnel.sh). A site shared from an agent's sandbox is brought out first (see bring).
Tools of the MCP server: open_link and close_link."""
import email.message
import os
import re
import signal
import socket
import subprocess
import time
from urllib.parse import urlparse

from general import paths
from general import config_helper
from general import env_files
from general import mail
from general import slack

TUNNEL = paths.BASE / "tunnel.sh"
BRINGS = paths.STATE / "tunnels"  # the pid of each brought-out site's socat, until its link is closed
SITES = paths.STATE / "sites"  # one socket file per site shared from an agent's sandbox, named by its port
NAMED = {"editor": "code editor", "files": "file manager", "office": "LibreOffice", "obsidian": "Obsidian"}
TIMEOUT = 20 * 60
BRING_WAIT = 5  # seconds a brought-out site gets to answer
LOCAL = ("127.0.0.1", "localhost")
TARGET = {"type": "string", "description": "a port number, a website (like internships), or editor (code-server), files (File Browser, his home folder), office (LibreOffice) or obsidian (his notes, ~/obsidian)"}


def target(args):
    t = str(args["target"])
    if t not in NAMED and t not in config_helper.sites() and not re.fullmatch(r"\d{1,5}", t):
        raise ValueError(f"not a port, a website ({', '.join(config_helper.sites())}) or one of {', '.join(NAMED)}: {t}")
    return t


def site_port(t):
    """The port a website runs at on this machine, or None if it runs elsewhere."""
    url = urlparse(config_helper.sites()[t]["url"])
    return str(url.port or 80) if url.hostname in LOCAL else None


def tunnel(*args):
    r = subprocess.run(["bash", str(TUNNEL), *args], capture_output=True, text=True, timeout=TIMEOUT)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-500:])
    return r.stdout.strip()


def answers(port):
    try:
        socket.create_connection(("127.0.0.1", port), timeout=2).close()
        return True
    except OSError:
        return False


def site_socket(port):
    return SITES / f"{port}.sock"


def share_command(port):
    """The command that shares a site from the agent's sandbox: next to the site, it passes each connection made to the
    site's socket file on to the site."""
    SITES.mkdir(parents=True, exist_ok=True)
    return f"socat UNIX-LISTEN:{site_socket(port)},fork TCP:127.0.0.1:{port}"


def bring(port):
    """Bring a site shared from an agent's sandbox out to this machine's localhost:port, with a socat that passes each
    connection into the site's socket file, once the agent shares it (share_command). Returns that socat's process."""
    proc = subprocess.Popen(["socat", f"TCP-LISTEN:{port},bind=127.0.0.1,fork,reuseaddr", f"UNIX-CONNECT:{site_socket(port)}"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(BRING_WAIT * 10):
        if answers(port):
            return proc
        time.sleep(0.1)
    os.killpg(proc.pid, signal.SIGTERM)
    raise RuntimeError(f"couldn't open port {port} on this machine")


def open_link(t):
    if t in config_helper.sites():
        port = site_port(t)
        if port is None:
            slack.send_to_me(f"Your {t} site: {config_helper.sites()[t]['url']}")
            return "link sent"
        shown = tunnel(port)
        link = re.search(r"^Link: (\S+)", shown, re.M).group(1)
        slack.send_to_me(f"Link to your {t} site: {link} (up until it's stopped or the VM restarts)")
        return f"link sent: {link}"
    brought = t not in NAMED and not answers(int(t))
    if brought:  # nothing runs there on this machine: maybe a site in the agent's sandbox, shared once it runs this
        BRINGS.mkdir(parents=True, exist_ok=True)
        (BRINGS / f"{t}.bring.pid").write_text(str(bring(int(t)).pid))
    shown = tunnel(t)
    link = re.search(r"^Link: (\S+)", shown, re.M).group(1)
    if t not in NAMED:
        slack.send_to_me(f"Link to the site on port {t}: {link} (up until it's stopped or the VM restarts)")
        if brought and not site_socket(t).exists():
            return (f"link sent: {link}. It reaches a site in your sandbox once you share it: start the site together "
                    f"with `{share_command(t)}`, in one background command (each command has its own localhost).")
        return f"link sent: {link}"
    msg = email.message.EmailMessage()
    msg["From"], msg["To"] = mail.me(), env_files.profile()["WORK_EMAIL"]
    msg["Subject"] = f"Your {NAMED[t]}: link and login"
    msg.set_content(shown + "\n")
    mail.send_email(msg)
    slack.send_to_me(f"The link to your {NAMED[t]} and how to log in are in your work email")
    return f"{NAMED[t]} link and login sent to the work email"


def close_link(t):
    if t in config_helper.sites():
        t = site_port(t)
        if t is None:
            return "that site doesn't run on this machine: there's no link to stop"
    shown = tunnel("stop", t)
    pidfile = BRINGS / f"{t}.bring.pid"
    if pidfile.exists():
        try:
            os.killpg(int(pidfile.read_text()), signal.SIGTERM)  # socat and its connections: its own process group
        except ProcessLookupError:
            pass
        pidfile.unlink()
    return shown


TOOLS = [{"name": "open_link", "run": lambda args: open_link(target(args)),
          "description": "Give the user a public link to a site running on this VM (by its port), to one of his websites (by its name), or to his code editor, "
                         "file manager, LibreOffice or Obsidian (editor, files, office, obsidian): the link goes to him on "
                         "Slack, or with how to log in to his work email. If it's already up, the link is sent again.",
          "inputSchema": {"type": "object", "required": ["target"], "properties": {"target": TARGET}}},
         {"name": "close_link", "run": lambda args: close_link(target(args)),
          "description": "Stop a public link once the user is done with it.",
          "inputSchema": {"type": "object", "required": ["target"], "properties": {"target": TARGET}}}]
