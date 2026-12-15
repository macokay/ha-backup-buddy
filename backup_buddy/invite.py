"""The invitation code a receiver hands to the friend who is going to send."""

import base64
import binascii
import ipaddress
import json
import re

PREFIX = "BB1-"
TARGET_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9.-]{0,252})(?::(\d{1,5}))?$")
TAG_RE = re.compile(r"^tag:[A-Za-z0-9-]{1,60}$")
KEY_RE = re.compile(r"^tskey-auth-[A-Za-z0-9_-]{8,200}$")
TAILNET = ipaddress.ip_network("100.64.0.0/10")


def parse_target(value, default_port=8080):
    """Return (host, port) for "host" or "host:port", or None when it is not valid."""
    match = TARGET_RE.match((value or "").strip())
    if not match:
        return None
    port = int(match.group(2) or default_port)
    return (match.group(1), port) if 0 < port < 65536 else None


def in_tailnet(host):
    """Return True for a Tailscale address or a MagicDNS name."""
    try:
        return ipaddress.ip_address(host) in TAILNET
    except ValueError:
        return host.lower().endswith(".ts.net")


def encode(name, address, password, key, tag):
    data = {"n": name, "a": address, "p": password, "k": key, "t": tag}
    raw = json.dumps(data, separators=(",", ":")).encode()
    return PREFIX + base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode(code):
    """Return the settings in a code, or raise ValueError. The code comes from somebody else."""
    code = "".join((code or "").split())
    if not code.startswith(PREFIX) or len(code) > 2000:
        raise ValueError("not a code")
    body = code[len(PREFIX) :]
    try:
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        name, address, password, key, tag = (data[field] for field in "napkt")
    except (binascii.Error, KeyError, TypeError, UnicodeDecodeError) as err:
        raise ValueError("damaged code") from err
    if not all(isinstance(value, str) for value in (name, address, password, key, tag)):
        raise ValueError("damaged code")
    target = parse_target(address)
    if not target or not in_tailnet(target[0]):
        raise ValueError("address is not on Tailscale")
    if not 12 <= len(password) <= 128 or not password.isprintable():
        raise ValueError("bad password")
    if not KEY_RE.match(key) or not TAG_RE.match(tag):
        raise ValueError("bad key or tag")
    return {
        "name": "".join(c for c in name if c.isprintable())[:40],
        "address": f"{target[0]}:{target[1]}",
        "password": password,
        "key": key,
        "tag": tag,
    }
