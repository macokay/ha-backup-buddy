#!/usr/bin/env python3
"""Backup Buddy: swap encrypted Home Assistant backups with a friend over Tailscale.

Receiving and sending each use their own Tailscale node in userspace mode, usually in two
different networks: you receive in your own, and send into your friend's. Inbound tailnet
traffic only ever reaches this container's 127.0.0.1, and the sending node refuses all of
it. The status page and the send port listen on the container's Home Assistant network
address and are not reachable from either tailnet.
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
USER = "backup"
RECEIVE_PORT = 8080
SEND_PORT = 8081
PAGE_PORT = 8099
INGRESS_PROXY = "172.30.32.2"
TARGET_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9.-]{0,252})(?::(\d{1,5}))?$")

TEXT = {
    "en": {
        "title": "Backup Buddy",
        "receive": "Receive",
        "send": "Send",
        "running": "Connected",
        "starting": "Starting",
        "login_receive": "Not connected. Open this link and approve the device in your own network:",
        "login_send": "Not connected. Ask your friend for an auth key with the tag {tag} and put it in “Send auth key”.",
        "login_link": "Or give your friend this link. Your friend must check that the device gets the tag:",
        "give": "Give this address to your friend (their “Send to”):",
        "webdav": "Add the WebDAV integration with this URL, user “backup” and your friend's password:",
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
        "receive": "Modtag",
        "send": "Send",
        "running": "Forbundet",
        "starting": "Starter",
        "login_receive": "Ikke forbundet. Åbn dette link, og godkend enheden i dit eget netværk:",
        "login_send": "Ikke forbundet. Bed din ven om en auth key med tagget {tag}, og sæt den i “Auth key til at sende”.",
        "login_link": "Eller giv din ven dette link. Din ven skal tjekke, at enheden får tagget:",
        "give": "Giv din ven denne adresse (vennens “Send til”):",
        "webdav": "Tilføj WebDAV-integrationen med denne adresse, brugeren “backup” og din vens kodeord:",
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
        result = subprocess.run([*self.cli, "status", "--json"], capture_output=True, text=True, timeout=20)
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
            key_file.write_text(self.auth_key)
            key_file.chmod(0o600)
            command.append(f"--auth-key=file:{key_file}")
        # "up" waits until somebody has approved the login, so it runs on its own.
        subprocess.Popen(command)

    def announce(self):
        state = self.status()
        if state.get("BackendState") == "Running":
            message = f"{self.role}: connected as {state['Self']['TailscaleIPs'][0]}"
        else:
            message = state.get("AuthURL") and f"{self.role}: log in here: {state['AuthURL']}"
        if message and message != self.announced:
            log(message)
            self.announced = message


class Buddy:
    def __init__(self, options):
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

    @property
    def can_receive(self):
        return self.receive and len(self.password) >= 12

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
        server = ThreadingHTTPServer((self.address, PAGE_PORT), make_handler(self))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        while True:
            for child in (*(n.process for n in self.nodes.values()), self.forwarder, self.webdav):
                if child and child.poll() is not None:
                    sys.exit(f"{child.args[0]} stopped")
            if self.can_receive:
                full = used_bytes() > self.quota
                if full and self.webdav:
                    log("Size limit reached, receiving is paused.")
                    self.webdav.terminate()
                    self.webdav.wait()
                    self.webdav = None
                elif not full and not self.webdav:
                    self.start_webdav()
            for node in self.nodes.values():
                node.announce()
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
                node = buddy.nodes.get(form.get("role", [""])[0])
                if node:
                    subprocess.run([*node.cli, "logout"], timeout=30)
                    log(f"{node.role}: logged out, restarting is needed to log in again.")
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


def node_section(buddy, node, t):
    esc = html.escape
    state = node.status()
    running = state.get("BackendState") == "Running"
    parts = [f"<h2>{esc(t[node.role])}</h2>"]
    if running:
        parts.append(f"<p>{esc(t['running'])}</p>")
    elif state.get("AuthURL"):
        url = esc(state["AuthURL"])
        link = f"<a href='{url}' target='_blank' rel='noreferrer'>{url}</a>"
        if node.role == "receive":
            parts.append(f"<p>{esc(t['login_receive'])}<br>{link}</p>")
        else:
            parts.append(f"<p>{esc(t['login_send'].format(tag=node.tag or 'tag:backup-sender'))}</p>")
            parts.append(f"<p>{esc(t['login_link'])}<br>{link}</p>")
    else:
        parts.append(f"<p>{esc(t['starting'])}</p>")
    if node.role == "receive" and running and buddy.can_receive:
        ip = state["Self"]["TailscaleIPs"][0]
        parts.append(f"<p>{esc(t['give'])}<br><code>{esc(ip)}:{RECEIVE_PORT}</code></p>")
    if node.role == "send":
        url = f"http://{socket.gethostname()}:{SEND_PORT}"
        parts.append(f"<p>{esc(t['webdav'])}<br><code>{esc(url)}</code><br>")
        parts.append(f"{esc(t['send_on'])} {esc(buddy.target[0])}:{buddy.target[1]}</p>")
    if running:
        confirm = esc(json.dumps(t["logout_confirm"]), quote=True)
        parts.append(
            f"<form method='post' action='logout' onsubmit=\"return confirm({confirm})\">"
            f"<input type='hidden' name='role' value='{node.role}'><button>{esc(t['logout'])}</button></form>"
        )
    return "".join(parts)


def render(buddy, t):
    esc = html.escape
    parts = [
        "<!doctype html><meta charset='utf-8'><meta name='viewport' content='width=device-width'>",
        "<style>body{font-family:system-ui;max-width:44rem;margin:1.5rem auto;padding:0 1rem;color-scheme:light dark}",
        "code{font-size:1.05rem;padding:.2rem .4rem;border:1px solid #8886;border-radius:.3rem;word-break:break-all}",
        "td{padding:.3rem .6rem .3rem 0;vertical-align:middle;word-break:break-all}form{display:inline}</style>",
        f"<h1>{esc(t['title'])}</h1>",
    ]
    parts.extend(node_section(buddy, node, t) for node in buddy.nodes.values())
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
    return "".join(parts)


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    buddy = Buddy(json.loads((DATA / "options.json").read_text()))
    try:
        buddy.run()
    finally:
        for child in (buddy.forwarder, buddy.webdav, *(n.process for n in buddy.nodes.values())):
            if child and child.poll() is None:
                child.terminate()


if __name__ == "__main__":
    main()
