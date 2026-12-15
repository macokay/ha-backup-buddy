"""Turn the setup form into add-on options."""

import secrets

from invite import TAG_RE, decode

MODES = ("send", "receive", "both")


def mode_of(options):
    """Return the chosen mode, or None before anything has been set up."""
    send = bool(options.get("send_to"))
    receive = bool(options.get("receive")) and bool(options.get("receive_password"))
    if send and receive:
        return "both"
    if send:
        return "send"
    return "receive" if receive else None


def apply(options, form):
    """Return (new options, relogin) from the form, or raise ValueError with a text key."""
    mode = form.get("mode", "")
    if mode not in MODES:
        raise ValueError("err_mode")
    new = dict(options)
    new["name"] = form.get("name", "").strip()[:40]
    new["language"] = (
        form.get("language") if form.get("language") in ("en", "da") else ""
    )
    relogin = False

    new["receive"] = mode in ("receive", "both")
    if new["receive"]:
        new["receive_password"] = new.get("receive_password") or secrets.token_urlsafe(
            24
        )
        if form.get("invite_key", "").strip():
            new["invite_key"] = form["invite_key"].strip()
        try:
            new["quota_gb"] = min(1000, max(1, int(form.get("quota_gb") or 10)))
        except ValueError:
            raise ValueError("err_quota") from None

    if mode in ("send", "both"):
        code = form.get("code", "").strip()
        if code:
            try:
                friend = decode(code)
            except ValueError:
                raise ValueError("err_code") from None
            relogin = friend["address"] != options.get("send_to")
            new.update(
                send_to=friend["address"],
                send_password=friend["password"],
                send_auth_key=friend["key"],
                send_tag=friend["tag"],
                buddy_name=friend["name"],
            )
        elif not new.get("send_to"):
            raise ValueError("err_need_code")
    else:
        new.update(send_to="", send_password="", send_auth_key="", buddy_name="")

    for field in ("receive_tag", "invite_tag"):
        value = form.get(field, "").strip()
        if value and TAG_RE.match(value):
            new[field] = value
    hostname = form.get("hostname", "").strip().lower()
    if hostname:
        if (
            not all(c.isascii() and (c.isalnum() or c == "-") for c in hostname)
            or len(hostname) > 63
        ):
            raise ValueError("err_hostname")
        new["hostname"] = hostname
    return new, relogin
