"""A local relay for programs that can't send a proxy password (like Chrome) inside the
agents' sandbox. It listens on 127.0.0.1, adds the Proxy-Authorization header from
HTTPS_PROXY to each request, and forwards it to the sandbox's proxy. It prints its port,
then serves until it's stopped."""
import base64
import os
import socket
import threading
import time
from urllib.parse import unquote, urlparse

BUFFER = 65536
PARENT_CHECK = 2  # seconds between checks that the launcher is still running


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


def handle(client, upstream, auth):
    """Read one request's head, add the proxy password, forward it, then relay both ways."""
    try:
        head = b""
        while b"\r\n\r\n" not in head:
            data = client.recv(BUFFER)
            if not data:
                return
            head += data
        lines, rest = head.split(b"\r\n\r\n", 1)
        lines = [x for x in lines.split(b"\r\n") if not x.lower().startswith(b"proxy-authorization:")]
        lines.insert(1, b"Proxy-Authorization: Basic " + auth)
        server = socket.create_connection((upstream.hostname, upstream.port))
        server.sendall(b"\r\n".join(lines) + b"\r\n\r\n" + rest)
        threading.Thread(target=pipe, args=(client, server), daemon=True).start()
        pipe(server, client)
    except OSError:
        pass
    finally:
        client.close()


def stop_with_parent():
    """Exit once the launcher (chrome.sh) is gone, even if it was killed without cleaning up."""
    parent = os.getppid()
    while os.getppid() == parent:
        time.sleep(PARENT_CHECK)
    os._exit(0)


def main():
    threading.Thread(target=stop_with_parent, daemon=True).start()
    upstream = urlparse(os.environ.get("HTTPS_PROXY") or os.environ["https_proxy"])
    auth = base64.b64encode(f"{unquote(upstream.username)}:{unquote(upstream.password)}".encode())
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(64)
    print(listener.getsockname()[1], flush=True)
    while True:
        client, _ = listener.accept()
        threading.Thread(target=handle, args=(client, upstream, auth), daemon=True).start()


if __name__ == "__main__":
    main()
