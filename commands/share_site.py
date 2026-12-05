"""Share a site an agent runs inside its sandbox with what runs outside it (the UI reviewer, open_link). On Linux
each sandboxed command has its own localhost, so a site started there can't be reached from outside. Next to the site,
`share_site.py <port>` passes each connection made to the site's socket file (SITES/<port>.sock) on to the site; outside,
mcp-server/bring_site.py brings it to this machine's localhost. It runs until stopped. Start the site and share it
together, in the background: <start the site> & share_site.py <port>"""
import os
import socket
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402

SITES = paths.STATE / "sites"  # one socket file per shared site, named by its port (bring_site.py brings it from there)
BUFFER = 65536
BACKLOG = 64


def site_socket(port):
    return SITES / f"{port}.sock"


def pipe(src, dst):
    """Copy bytes from src to dst until src closes, then close dst's writing side."""
    try:
        while data := src.recv(BUFFER):
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def pass_on(client, port):
    """Connect one client to the site on this sandbox's localhost, and relay both ways."""
    try:
        site = socket.create_connection(("127.0.0.1", port))
    except OSError:
        client.close()
        return
    threading.Thread(target=pipe, args=(client, site), daemon=True).start()
    pipe(site, client)
    client.close()


def share(port):
    SITES.mkdir(parents=True, exist_ok=True)
    path = site_socket(port)
    path.unlink(missing_ok=True)  # left by a share that was stopped
    listener = socket.socket(socket.AF_UNIX)
    listener.bind(str(path))
    os.chmod(path, 0o600)
    listener.listen(BACKLOG)
    print(f"sharing port {port} at {path}", flush=True)
    while True:
        client, _ = listener.accept()
        threading.Thread(target=pass_on, args=(client, port), daemon=True).start()


if __name__ == "__main__":
    share(int(sys.argv[1]))
