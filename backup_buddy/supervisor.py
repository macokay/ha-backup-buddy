"""The three Supervisor calls the add-on needs, all about itself."""

import json
import os
import urllib.request


def call(path, data=None):
    request = urllib.request.Request(
        f"http://supervisor{path}",
        data=json.dumps(data).encode() if data is not None else b"",
        headers={
            "Authorization": f"Bearer {os.environ.get('SUPERVISOR_TOKEN', '')}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def save_options(options):
    call("/addons/self/options", {"options": options})


def restart():
    call("/addons/self/restart")


def announce(host, port, token):
    """Tell Home Assistant that the integration can be set up."""
    call(
        "/discovery",
        {
            "service": "backup_buddy",
            "config": {"host": host, "port": port, "token": token},
        },
    )
