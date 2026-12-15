"""A guard in front of the file server that keeps the friend inside the size limit.

The file server listens on a unix socket, so the guard is the only thing in the add-on that
the friend can reach over Tailscale. Anything else on a TCP port would be open to the friend too.

It reads the first line and headers of each request and nothing else. Writes that do not
fit are refused with 507 at once. Everything else, including reading and deleting, always
goes through, so a full disk can be emptied from the other side. The body is passed on as
bytes, so uploads of any kind (also chunked) are not touched.
"""

import socket
import socketserver
import threading

WRITE_METHODS = {"PUT", "MKCOL", "COPY", "MOVE", "PROPPATCH", "LOCK"}
MAX_HEAD = 16384
REFUSAL = (
    b"HTTP/1.1 507 Insufficient Storage\r\n"
    b"Content-Length: 0\r\nConnection: close\r\n\r\n"
)


def read_head(sock):
    """Return (head, rest): the request up to the empty line, and what came after it."""
    data = b""
    while b"\r\n\r\n" not in data:
        if len(data) > MAX_HEAD:
            return None, b""
        chunk = sock.recv(4096)
        if not chunk:
            return None, b""
        data += chunk
    head, _, rest = data.partition(b"\r\n\r\n")
    return head, rest


def parse(head):
    """Return (method, lowercase headers) of a request head."""
    lines = head.decode("latin-1").split("\r\n")
    method = lines[0].split(" ", 1)[0].upper()
    headers = {}
    for line in lines[1:]:
        name, _, value = line.partition(":")
        headers[name.strip().lower()] = value.strip()
    return method, headers


def one_request_only(head):
    """Force the connection to close after this request, so every request is checked."""
    lines = head.decode("latin-1").split("\r\n")
    kept = [lines[0]] + [
        line
        for line in lines[1:]
        if line.split(":", 1)[0].strip().lower() != "connection"
    ]
    return ("\r\n".join(kept) + "\r\nConnection: close\r\n\r\n").encode("latin-1")


def connect(upstream):
    """Open the file server: a unix socket path, or a (host, port) pair."""
    if isinstance(upstream, str):
        sock = socket.socket(socket.AF_UNIX)
        sock.settimeout(10)
        try:
            sock.connect(upstream)
        except OSError:
            sock.close()
            raise
        return sock
    return socket.create_connection(upstream, timeout=10)


def pump(source, target, budget=None, already=0, room=None, every=0):
    """Copy bytes until one side ends, or the upload is over the limit. True if it was.

    The budget is the room this upload had when it started. The room check also looks at the
    disk every so often, which catches several uploads that together run over the limit.
    """
    sent = already
    since = 0
    try:
        while chunk := source.recv(65536):
            sent += len(chunk)
            since += len(chunk)
            if budget is not None and sent > budget:
                return True
            if room and every and since >= every:
                since = 0
                if room() <= 0:
                    return True
            target.sendall(chunk)
    except OSError:
        pass
    return False


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        client = self.request
        client.settimeout(600)
        head, rest = read_head(client)
        if head is None:
            return
        method, headers = parse(head)
        budget = None
        if method in WRITE_METHODS:
            room = self.server.room()
            length = headers.get("content-length", "")
            if (
                room <= 0
                or (length.isdigit() and int(length) > room)
                or len(rest) > room
            ):
                self.server.log(
                    "Refused an upload from your friend: not enough room "
                    f"({max(room, 0) / 1024**3:.1f} GB left)."
                )
                client.sendall(REFUSAL)
                return
            budget = room
        try:
            upstream = connect(self.server.upstream)
        except OSError:
            return
        with upstream:
            upstream.settimeout(600)
            upstream.sendall(one_request_only(head) + rest)

            def end_both():
                for sock in (client, upstream):
                    try:
                        sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass

            def upload():
                if pump(
                    client,
                    upstream,
                    budget,
                    len(rest),
                    self.server.room if budget is not None else None,
                    self.server.recheck_bytes,
                ):
                    # More came than there was room for: cut the upload off.
                    self.server.log(
                        "Cut off an upload from your friend: it ran over the size limit."
                    )
                    end_both()

            writer = threading.Thread(target=upload, daemon=True)
            writer.start()
            pump(upstream, client)
            # The answer is complete, or the upload was cut off: end both directions.
            end_both()
            writer.join(5)


class Guard(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    # How much of an upload goes by between two looks at the disk.
    recheck_bytes = 16 * 1024 * 1024

    def __init__(self, listen, upstream, room, log=lambda message: None):
        super().__init__(listen, Handler)
        self.upstream = upstream
        self.room = room
        self.log = log
