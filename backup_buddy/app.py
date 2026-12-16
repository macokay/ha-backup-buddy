#!/usr/bin/env python3
"""Backup Buddy: swap encrypted Home Assistant backups with a friend over Tailscale.

Receiving and sending each use their own Tailscale node in userspace mode, usually in two
different networks: you receive in your own, and send into your friend's. Inbound tailnet
traffic only ever reaches this container's 127.0.0.1, and the sending node refuses all of
it. The web page and the send port listen on the container's Home Assistant network
address and are not reachable from either tailnet.
"""

import hmac
import json
import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

sys.path.insert(0, str(Path(__file__).parent))

import page
import quota_proxy
import settings
import supervisor
from invite import parse_target

DATA = Path("/data")
INBOX = DATA / "inbox"
USER = "backup"
RECEIVE_PORT = 8080
FILE_SERVER_SOCKET = "/tmp/file-server.sock"
SEND_PORT = 8081
PAGE_PORT = 8099
INGRESS_PROXY = "172.30.32.2"


def stored_file(name, inbox=INBOX):
    """Return the stored file with this name, never anything outside the inbox."""
    if not name or name.startswith(".") or not inbox.is_dir():
        return None
    # The name is only compared with what is in the folder, never turned into a path.
    for path in inbox.iterdir():
        if path.name == name and path.is_file() and not path.is_symlink():
            return path
    return None


def remove_backup(name, inbox=INBOX):
    """Delete a stored backup together with its details file."""
    removed = False
    for victim in (name, name.removesuffix(".tar") + ".metadata.json"):
        if path := stored_file(victim, inbox):
            path.unlink()
            removed = True
    return removed


def used_bytes(inbox=INBOX):
    total = 0
    for root, _, files in os.walk(inbox):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
    return total


def file_server_answers(path=FILE_SERVER_SOCKET, timeout=5):
    """True if the file server replies. Without a password it says 401, which is enough."""
    try:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(timeout)
            sock.connect(path)
            sock.sendall(
                b"OPTIONS / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
            )
            with sock.makefile("rb") as reply:
                return reply.readline().startswith(b"HTTP/")
    except OSError:
        return False


def log(message):
    print(message, flush=True)


class Node:
    """One userspace tailscaled with its own state, socket and network."""

    def __init__(self, role, hostname, auth_key, tag, shields_up):
        self.role = role
        self.hostname = hostname
        self.auth_key = auth_key
        self.tag = tag
        self.shields_up = shields_up
        self.socket = f"/tmp/tailscaled-{role}.sock"
        self.cli = ["tailscale", f"--socket={self.socket}"]
        self.process = None
        self.announced = None

    def status(self):
        result = subprocess.run(
            [*self.cli, "status", "--json"], capture_output=True, text=True, timeout=20
        )
        try:
            return json.loads(result.stdout)
        except ValueError:
            return {}

    def start(self):
        state_dir = DATA / f"ts-{self.role}"
        state_dir.mkdir(parents=True, exist_ok=True)
        self.process = subprocess.Popen(
            [
                "tailscaled",
                "--tun=userspace-networking",
                "--port=0",
                f"--statedir={state_dir}",
                f"--socket={self.socket}",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(3)
        marker = DATA / f"relogin-{self.role}"
        if marker.exists():
            # A new friend: leave the previous network before using the new key.
            subprocess.run([*self.cli, "logout"], capture_output=True, timeout=30)
            marker.unlink()
        command = [
            *self.cli,
            "up",
            "--reset",
            f"--hostname={self.hostname}",
            "--accept-routes=false",
            "--accept-dns=false",
            "--ssh=false",
            f"--shields-up={'true' if self.shields_up else 'false'}",
        ]
        if self.tag:
            command.append(f"--advertise-tags={self.tag}")
        if self.auth_key and self.status().get("BackendState") == "NeedsLogin":
            key_file = Path(f"/tmp/authkey-{self.role}")
            key_file.unlink(missing_ok=True)
            # tailscale reads the key from a file, so that it does not show in the process list.
            with os.fdopen(
                os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
            ) as handle:
                handle.write(self.auth_key)
            command.append(f"--auth-key=file:{key_file}")
        # "up" waits until somebody has approved the login, so it runs on its own.
        subprocess.Popen(command)

    def announce(self):
        state = self.status()
        if state.get("BackendState") == "Running":
            Path(f"/tmp/authkey-{self.role}").unlink(missing_ok=True)
            message = f"{self.role}: connected as {state['Self']['TailscaleIPs'][0]}"
        else:
            message = (
                state.get("AuthURL") and f"{self.role}: log in here: {state['AuthURL']}"
            )
        if message and message != self.announced:
            log(message)
            self.announced = message


class Buddy:
    def __init__(self, options):
        self.options = options
        self.name = options.get("name") or ""
        self.buddy_name = options.get("buddy_name") or ""
        self.send_password = options.get("send_password") or ""
        self.receive = bool(options.get("receive"))
        self.password = options.get("receive_password") or ""
        self.quota = int(options.get("quota_gb") or 10) * 1024**3
        self.target = parse_target(options.get("send_to"))
        if options.get("send_to") and not self.target:
            log(f"'Send to' is not a valid host:port: {options['send_to']!r}")
        hostname = options.get("hostname") or "backup-buddy"
        self.nodes = {}
        if self.receive:
            self.nodes["receive"] = Node(
                "receive",
                hostname,
                options.get("receive_auth_key") or "",
                options.get("receive_tag") or "",
                shields_up=False,
            )
        if self.target:
            # Shields up: nothing in the friend's network can connect to this node.
            self.nodes["send"] = Node(
                "send",
                f"{hostname}-send",
                options.get("send_auth_key") or "",
                options.get("send_tag") or "",
                shields_up=True,
            )
        self.address = socket.gethostbyname(socket.gethostname())
        self.webdav = None
        self.forwarder = None
        self.paused = False
        self.announced = False
        self.csrf = secrets.token_urlsafe(16)

    @property
    def can_receive(self):
        return self.receive and len(self.password) >= 12

    def start_webdav(self):
        INBOX.mkdir(parents=True, exist_ok=True)
        htpasswd = DATA / "htpasswd"
        subprocess.run(
            ["htpasswd", "-iBc", str(htpasswd), USER],
            input=self.password,
            text=True,
            check=True,
            capture_output=True,
        )
        htpasswd.chmod(0o600)
        Path(FILE_SERVER_SOCKET).unlink(missing_ok=True)
        self.webdav = subprocess.Popen(
            [
                "rclone",
                "serve",
                "webdav",
                # No rclone settings are used, so it should not look for a file.
                "--config",
                "/dev/null",
                str(INBOX),
                "--addr",
                f"unix://{FILE_SERVER_SOCKET}",
                "--htpasswd",
                str(htpasswd),
            ]
        )

    def start_forwarder(self):
        host, port = self.target
        # host and port have passed TARGET_RE, so nothing else can reach the EXEC line.
        self.forwarder = subprocess.Popen(
            [
                "socat",
                "-t",
                "60",
                f"TCP-LISTEN:{SEND_PORT},bind={self.address},fork,reuseaddr",
                f"EXEC:tailscale --socket={self.nodes['send'].socket} nc {host} {port}",
            ]
        )

    def run(self):
        for node in self.nodes.values():
            node.start()
        if self.receive and not self.can_receive:
            log("Receiving needs a password of at least 12 characters.")
        if self.target:
            self.start_forwarder()
        if self.can_receive:
            self.start_webdav()
            for _ in range(50):
                if Path(FILE_SERVER_SOCKET).exists():
                    break
                time.sleep(0.2)
            # Everything the friend sends goes through the guard, which keeps the size limit.
            guard = quota_proxy.Guard(
                ("127.0.0.1", RECEIVE_PORT),
                FILE_SERVER_SOCKET,
                lambda: self.quota - used_bytes(),
                log,
            )
            threading.Thread(target=guard.serve_forever, daemon=True).start()
        self.token = read_token()
        server = ThreadingHTTPServer((self.address, PAGE_PORT), make_handler(self))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        while True:
            for child in (
                *(n.process for n in self.nodes.values()),
                self.forwarder,
                self.webdav,
            ):
                if child and child.poll() is not None:
                    sys.exit(f"{child.args[0]} stopped")
            if self.can_receive:
                full = used_bytes() > self.quota
                if full and not self.paused:
                    log(
                        "Size limit reached, new uploads are refused until there is room."
                    )
                self.paused = full
            for node in self.nodes.values():
                node.announce()
            self.discover()
            time.sleep(10)

    @property
    def can_send(self):
        return bool(self.target) and bool(self.send_password)

    def discover(self):
        if self.announced or not (self.can_send or self.can_receive):
            return
        try:
            supervisor.announce(socket.gethostname(), PAGE_PORT, self.token)
        except OSError as err:
            log(f"Could not announce to Home Assistant, trying again: {err}")
            return
        self.announced = True

    @property
    def added(self):
        """True once the integration has asked for the status."""
        return (DATA / "integration_seen").exists()

    def used(self):
        return used_bytes(INBOX)

    def files(self):
        if not INBOX.exists():
            return []
        return sorted(
            (p.name, p.stat().st_size)
            for p in INBOX.glob("*.tar")
            if p.is_file() and not p.is_symlink()
        )

    def status(self):
        """What the integration needs to know."""
        send = receive = None
        if self.can_send:
            url = f"http://{socket.gethostname()}:{SEND_PORT}"
            send = {"url": url, "username": USER, "password": self.send_password}
        if self.can_receive:
            newest = max((p.stat().st_mtime for p in INBOX.glob("*.tar")), default=None)
            receive = {
                "last_backup": datetime.fromtimestamp(newest, timezone.utc).isoformat()
                if newest
                else None,
                "stored": used_bytes(),
                "paused": self.paused,
            }
        return {
            "name": self.name,
            "buddy": self.buddy_name,
            "send": send,
            "receive": receive,
        }


def read_token():
    """The secret the integration shows to read the status."""
    path = DATA / "api_token"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(32))
        path.chmod(0o600)
    return path.read_text().strip()


def make_handler(buddy):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def allowed(self):
            # Only Home Assistant's ingress proxy, which has already checked the login.
            if self.client_address[0] != INGRESS_PROXY:
                self.send_error(403)
                return False
            return True

        @property
        def language(self):
            if buddy.options.get("language") in page.TEXT:
                return buddy.options["language"]
            return (
                "da"
                if self.headers.get("Accept-Language", "").lower().startswith("da")
                else "en"
            )

        def reply(self, body, content_type, status=200):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def show(self, message=None, error=None):
            body = page.render(
                buddy, self.language, message=message, error=error
            ).encode()
            self.reply(body, "text/html; charset=utf-8")

        def do_GET(self):
            url = urlsplit(self.path)
            path = unquote(url.path)
            if path == "/api/health":
                ok = buddy.webdav is None or file_server_answers()
                return self.reply(
                    b'{"ok":true}' if ok else b'{"ok":false}',
                    "application/json",
                    200 if ok else 503,
                )
            if path == "/api/status":
                return self.send_status()
            if not self.allowed():
                return
            if path.startswith("/file/"):
                return self.send_file(path[len("/file/") :])
            self.show(message="saved" if "saved" in parse_qs(url.query) else None)

        def send_status(self):
            given = self.headers.get("Authorization", "").encode()
            if not hmac.compare_digest(given, f"Bearer {buddy.token}".encode()):
                return self.send_error(401)
            marker = DATA / "integration_seen"
            if not marker.exists():
                marker.touch()
            self.reply(json.dumps(buddy.status()).encode(), "application/json")

        def do_POST(self):
            if not self.allowed():
                return
            length = min(int(self.headers.get("Content-Length") or 0), 8192)
            form = {
                key: values[0]
                for key, values in parse_qs(self.rfile.read(length).decode()).items()
            }
            path = urlsplit(self.path).path
            location = "./"
            # Every form carries a token that only the page itself knows, so another web
            # page cannot make the browser send a delete or a save on its own.
            if not hmac.compare_digest(form.get("_t", ""), buddy.csrf):
                return self.show(error="err_token")
            if path == "/save":
                try:
                    self.save(form)
                except ValueError as err:
                    return self.show(error=str(err))
                except OSError as err:
                    log(f"Could not save: {err}")
                    return self.show(error="err_save")
                location = "./?saved=1"
            elif path == "/delete":
                if remove_backup(form.get("name", "")):
                    log(f"Deleted {form.get('name', '')}")
            elif path == "/logout":
                node = buddy.nodes.get(form.get("role", ""))
                if node:
                    subprocess.run([*node.cli, "logout"], timeout=30)
                    log(
                        f"{node.role}: logged out, restarting is needed to log in again."
                    )
                    os.kill(os.getpid(), signal.SIGTERM)
            self.send_response(303)
            self.send_header("Location", location)
            self.end_headers()

        def save(self, form):
            options, relogin = settings.apply(buddy.options, form)
            supervisor.save_options(options)
            if relogin:
                (DATA / "relogin-send").touch()
            buddy.options = options
            # Give the browser time to load the next page before the container stops.
            threading.Timer(3, supervisor.restart).start()

        def send_file(self, name):
            target = stored_file(name)
            if not target:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(target.stat().st_size))
            self.send_header(
                "Content-Disposition",
                f"attachment; filename*=UTF-8''{quote(target.name)}",
            )
            self.end_headers()
            with target.open("rb") as handle:
                shutil.copyfileobj(handle, self.wfile)

    return Handler


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    buddy = Buddy(json.loads((DATA / "options.json").read_text()))
    try:
        buddy.run()
    finally:
        for child in (
            buddy.forwarder,
            buddy.webdav,
            *(n.process for n in buddy.nodes.values()),
        ):
            if child and child.poll() is None:
                child.terminate()


if __name__ == "__main__":
    main()
