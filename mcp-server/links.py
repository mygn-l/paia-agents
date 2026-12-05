import email.message
import os
import re
import signal
import socket
import subprocess
import time
from urllib.parse import urlparse

import paths
import config_helper
import env_files
import mail
import slack
from bring_site import site_socket

TUNNEL = paths.BASE / "tunnel.sh"
BRINGS = paths.STATE / "tunnels"
NAMED = {"editor": "code editor", "files": "file manager", "office": "LibreOffice", "obsidian": "Obsidian"}
TIMEOUT = 20 * 60
BRING_WAIT = 1
LOCAL = ("127.0.0.1", "localhost")
TARGET = {"type": "string", "description": "a port number, a website (like internships), or editor, files, office or obsidian"}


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


def bring(port):
    if answers(port) or not site_socket(port).exists():
        return
    BRINGS.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(["python3", "-I", str(paths.REPO / "mcp-server" / "bring_site.py"), str(port)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    (BRINGS / f"{port}.bring.pid").write_text(str(proc.pid))
    time.sleep(BRING_WAIT)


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
    if t not in NAMED:
        bring(int(t))
    shown = tunnel(t)
    link = re.search(r"^Link: (\S+)", shown, re.M).group(1)
    if t not in NAMED:
        slack.send_to_me(f"Link to the site on port {t}: {link} (up until it's stopped or the VM restarts)")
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
            os.kill(int(pidfile.read_text()), signal.SIGTERM)
        except ProcessLookupError:
            pass
        pidfile.unlink()
    return shown
