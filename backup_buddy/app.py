#!/usr/bin/env python3
"""Backup Buddy: swap encrypted Home Assistant backups with a friend over Tailscale.

The add-on runs its own Tailscale node in userspace mode, so inbound tailnet traffic
only ever reaches this container's 127.0.0.1. The status page and the send port listen
on the container's Home Assistant network address and are not reachable from the tailnet.
"""

import html
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

DATA = Path("/data")
INBOX = DATA / "inbox"
TS_SOCKET = "/tmp/tailscaled.sock"
TS = ["tailscale", f"--socket={TS_SOCKET}"]
USER = "backup"
RECEIVE_PORT = 8080
SEND_PORT = 8081
PAGE_PORT = 8099
INGRESS_PROXY = "172.30.32.2"
TARGET_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9.-]{0,252})(?::(\d{1,5}))?$")

TEXT = {
    "en": {
        "title": "Backup Buddy",
        "state": "Status",
        "running": "Connected",
        "login": "Not connected yet. Open this link and approve the device in the network you want to join:",
        "starting": "Starting",
        "give": "Give this address to your friend (their “Send to”):",
        "webdav": "For your own backups, add the WebDAV integration with this URL, user “backup” and your friend's password:",
        "send_on": "Sending to",
        "nothing": "Turn on “Receive backups” or fill in “Send to” in the add-on configuration.",
        "need_password": "Receiving needs a password of at least 12 characters. Set it in the add-on configuration.",
        "stored": "Stored for your friend",
        "used": "used of",
        "full": "The limit is reached. Receiving is paused until you delete files or raise the limit.",
        "empty": "Nothing stored yet.",
        "download": "Download",
        "delete": "Delete",
        "confirm": "Delete this file?",
        "logout": "Leave this network",
        "logout_confirm": "Disconnect from Tailscale? You will have to log in again.",
    },
    "da": {
        "title": "Backup Buddy",
        "state": "Status",
        "running": "Forbundet",
        "login": "Ikke forbundet endnu. Åbn dette link, og godkend enheden i det netværk, den skal være med i:",
        "starting": "Starter",
        "give": "Giv din ven denne adresse (vennens “Send til”):",
        "webdav": "Til dine egne backups: tilføj WebDAV-integrationen med denne adresse, brugeren “backup” og din vens kodeord:",
        "send_on": "Sender til",
        "nothing": "Slå “Modtag backups” til, eller udfyld “Send til” i add-on'ens konfiguration.",
        "need_password": "Modtagelse kræver et kodeord på mindst 12 tegn. Sæt det i add-on'ens konfiguration.",
        "stored": "Gemt for din ven",
        "used": "brugt af",
        "full": "Grænsen er nået. Modtagelsen holder pause, indtil du sletter filer eller hæver grænsen.",
        "empty": "Der ligger ikke noget endnu.",
        "download": "Hent",
        "delete": "Slet",
        "confirm": "Vil du slette filen?",
        "logout": "Forlad netværket",
        "logout_confirm": "Afbryd forbindelsen til Tailscale? Du skal logge ind igen.",
    },
}


def parse_target(value):
    """Return (host, port) for "host" or "host:port", or None when it is not valid."""
    match = TARGET_RE.match((value or "").strip())
    if not match:
        return None
    port = int(match.group(2) or RECEIVE_PORT)
    return (match.group(1), port) if 0 < port < 65536 else None


def stored_file(name, inbox=INBOX):
    """Return the stored file with this name, never anything outside the inbox."""
    if not name or name != os.path.basename(name) or name.startswith("."):
        return None
    path = inbox / name
    return path if path.is_file() and not path.is_symlink() else None


def used_bytes(inbox=INBOX):
    total = 0
    for root, _, files in os.walk(inbox):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
    return total


def log(message):
    print(message, flush=True)


class Buddy:
    def __init__(self, options):
        self.receive = bool(options.get("receive"))
        self.password = options.get("receive_password") or ""
        self.quota = int(options.get("quota_gb") or 10) * 1024**3
        self.target = parse_target(options.get("send_to"))
        if options.get("send_to") and not self.target:
            log(f"'Send to' is not a valid host:port: {options['send_to']!r}")
        self.hostname = options.get("hostname") or "backup-buddy"
        self.auth_key = options.get("auth_key") or ""
        self.tag = options.get("tag") or ""
        self.address = socket.gethostbyname(socket.gethostname())
        self.tailscaled = None
        self.webdav = None
        self.forwarder = None

    @property
    def can_receive(self):
        return self.receive and len(self.password) >= 12

    def status(self):
        result = subprocess.run([*TS, "status", "--json"], capture_output=True, text=True, timeout=20)
        try:
            return json.loads(result.stdout)
        except ValueError:
            return {}

    def start_tailscale(self):
        (DATA / "ts").mkdir(parents=True, exist_ok=True)
        self.tailscaled = subprocess.Popen(
            ["tailscaled", "--tun=userspace-networking", f"--statedir={DATA / 'ts'}", f"--socket={TS_SOCKET}"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(3)
        command = [
            *TS,
            "up",
            "--reset",
            f"--hostname={self.hostname}",
            "--accept-routes=false",
            "--accept-dns=false",
            "--ssh=false",
            # Without "receive" nothing in the tailnet may connect to this node at all.
            f"--shields-up={'false' if self.receive else 'true'}",
        ]
        if self.tag:
            command.append(f"--advertise-tags={self.tag}")
        if self.auth_key and self.status().get("BackendState") == "NeedsLogin":
            key_file = Path("/tmp/authkey")
            key_file.write_text(self.auth_key)
            key_file.chmod(0o600)
            command.append(f"--auth-key=file:{key_file}")
        # "up" waits until somebody has approved the login, so it runs on its own.
        subprocess.Popen(command)

    def start_webdav(self):
        INBOX.mkdir(parents=True, exist_ok=True)
        htpasswd = DATA / "htpasswd"
        subprocess.run(["htpasswd", "-iBc", str(htpasswd), USER], input=self.password, text=True, check=True, capture_output=True)
        htpasswd.chmod(0o600)
        self.webdav = subprocess.Popen(
            ["rclone", "serve", "webdav", str(INBOX), "--addr", f"127.0.0.1:{RECEIVE_PORT}", "--htpasswd", str(htpasswd)]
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
                f"EXEC:tailscale --socket={TS_SOCKET} nc {host} {port}",
            ]
        )

    def run(self):
        self.start_tailscale()
        if self.receive and not self.can_receive:
            log("Receiving needs a password of at least 12 characters.")
        if self.target:
            self.start_forwarder()
        server = ThreadingHTTPServer((self.address, PAGE_PORT), make_handler(self))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        announced = None
        while True:
            for child in (self.tailscaled, self.forwarder):
                if child and child.poll() is not None:
                    sys.exit(f"{child.args[0]} stopped")
            if self.webdav and self.webdav.poll() is not None:
                sys.exit("rclone stopped")
            if self.can_receive:
                full = used_bytes() > self.quota
                if full and self.webdav:
                    log("Size limit reached, receiving is paused.")
                    self.webdav.terminate()
                    self.webdav.wait()
                    self.webdav = None
                elif not full and not self.webdav:
                    self.start_webdav()
            state = self.status()
            running = state.get("BackendState") == "Running"
            message = f"Connected as {state['Self']['TailscaleIPs'][0]}" if running else state.get("AuthURL") and f"Log in here: {state['AuthURL']}"
            if message and message != announced:
                log(message)
                announced = message
            time.sleep(10)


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
        def text(self):
            return TEXT["da" if self.headers.get("Accept-Language", "").lower().startswith("da") else "en"]

        def do_GET(self):
            if not self.allowed():
                return
            path = unquote(urlsplit(self.path).path)
            if path.startswith("/file/"):
                return self.send_file(path[len("/file/") :])
            body = render(buddy, self.text).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if not self.allowed():
                return
            length = min(int(self.headers.get("Content-Length") or 0), 4096)
            form = parse_qs(self.rfile.read(length).decode())
            path = urlsplit(self.path).path
            if path == "/delete":
                target = stored_file(form.get("name", [""])[0])
                if target:
                    target.unlink()
                    log(f"Deleted {target.name}")
            elif path == "/logout":
                subprocess.run([*TS, "logout"], timeout=30)
                log("Logged out, restarting is needed to log in again.")
                os.kill(os.getpid(), signal.SIGTERM)
            self.send_response(303)
            self.send_header("Location", "./")
            self.end_headers()

        def send_file(self, name):
            target = stored_file(name)
            if not target:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(target.stat().st_size))
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(target.name)}")
            self.end_headers()
            with target.open("rb") as handle:
                shutil.copyfileobj(handle, self.wfile)

    return Handler


def render(buddy, t):
    esc = html.escape
    state = buddy.status()
    parts = [
        "<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width'>",
        "<style>body{font-family:system-ui;max-width:44rem;margin:1.5rem auto;padding:0 1rem;color-scheme:light dark}",
        "code{font-size:1.05rem;padding:.2rem .4rem;border:1px solid #8886;border-radius:.3rem;word-break:break-all}",
        "td{padding:.3rem .6rem .3rem 0;vertical-align:middle;word-break:break-all}form{display:inline}</style>",
        f"<h1>{esc(t['title'])}</h1>",
    ]
    running = state.get("BackendState") == "Running"
    if running:
        ip = state["Self"]["TailscaleIPs"][0]
        parts.append(f"<p><b>{esc(t['state'])}:</b> {esc(t['running'])}</p>")
        if buddy.can_receive:
            parts.append(f"<p>{esc(t['give'])}<br><code>{esc(ip)}:{RECEIVE_PORT}</code></p>")
    elif state.get("AuthURL"):
        url = esc(state["AuthURL"])
        parts.append(f"<p>{esc(t['login'])}<br><a href='{url}' target='_blank' rel='noreferrer'>{url}</a></p>")
    else:
        parts.append(f"<p><b>{esc(t['state'])}:</b> {esc(t['starting'])}</p>")
    if buddy.target:
        url = f"http://{socket.gethostname()}:{SEND_PORT}"
        parts.append(f"<p>{esc(t['webdav'])}<br><code>{esc(url)}</code><br>")
        parts.append(f"{esc(t['send_on'])} {esc(buddy.target[0])}:{buddy.target[1]}</p>")
    if not buddy.receive and not buddy.target:
        parts.append(f"<p>{esc(t['nothing'])}</p>")
    if buddy.receive and not buddy.can_receive:
        parts.append(f"<p>{esc(t['need_password'])}</p>")
    if buddy.receive:
        used = used_bytes()
        parts.append(f"<h2>{esc(t['stored'])}</h2>")
        parts.append(f"<p>{used / 1024**3:.1f} GB {esc(t['used'])} {buddy.quota / 1024**3:.0f} GB</p>")
        if used > buddy.quota:
            parts.append(f"<p><b>{esc(t['full'])}</b></p>")
        files = sorted(p for p in INBOX.glob("*") if p.is_file()) if INBOX.exists() else []
        if not files:
            parts.append(f"<p>{esc(t['empty'])}</p>")
        parts.append("<table>")
        for path in files:
            name = esc(path.name, quote=True)
            confirm = esc(json.dumps(t["confirm"]), quote=True)
            parts.append(
                f"<tr><td>{name}</td><td>{path.stat().st_size / 1024**2:.0f} MB</td>"
                f"<td><a href='file/{quote(path.name)}' download>{esc(t['download'])}</a></td>"
                f"<td><form method='post' action='delete' onsubmit=\"return confirm({confirm})\">"
                f"<input type='hidden' name='name' value='{name}'><button>{esc(t['delete'])}</button></form></td></tr>"
            )
        parts.append("</table>")
    if running:
        confirm = esc(json.dumps(t["logout_confirm"]), quote=True)
        parts.append(
            f"<p><form method='post' action='logout' onsubmit=\"return confirm({confirm})\">"
            f"<button>{esc(t['logout'])}</button></form></p>"
        )
    return "".join(parts)


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    buddy = Buddy(json.loads((DATA / "options.json").read_text()))
    try:
        buddy.run()
    finally:
        for child in (buddy.forwarder, buddy.webdav, buddy.tailscaled):
            if child and child.poll() is None:
                child.terminate()


if __name__ == "__main__":
    main()
