"""Bring a site an agent shared from its sandbox (commands/share_site.py) out to this machine's localhost:<port>, by
passing each connection there into the site's socket file (SITES/<port>.sock, where share_site.py listens). The UI reviewer's asking brings it within the
MCP server; open_link runs it on its own, until the link is closed: python3 -I bring_site.py <port>"""
import socket
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "general"))  # paths.py there finds every folder
import paths  # noqa: E402

SITES = paths.STATE / "sites"  # one socket file per shared site, named by its port (share_site.py listens there)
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


def bring(port):
    """Serve the shared site on this machine's localhost:port, in the background."""
    listener = socket.create_server(("127.0.0.1", port), backlog=BACKLOG)

    def relay(client):
        try:
            site = socket.socket(socket.AF_UNIX)
            site.connect(str(site_socket(port)))
        except OSError:
            client.close()
            return
        threading.Thread(target=pipe, args=(client, site), daemon=True).start()
        pipe(site, client)
        client.close()

    def serve():
        while True:
            client, _ = listener.accept()
            threading.Thread(target=relay, args=(client,), daemon=True).start()
    threading.Thread(target=serve, daemon=True).start()


if __name__ == "__main__":
    bring(int(sys.argv[1]))
    threading.Event().wait()
