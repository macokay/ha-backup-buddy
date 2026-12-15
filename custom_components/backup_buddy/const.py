"""Constants for Backup Buddy."""

from collections.abc import Callable
from datetime import timedelta

from homeassistant.util.hass_dict import HassKey

DOMAIN = "backup_buddy"
CONF_TOKEN = "token"
CONF_LANGUAGE = "language"
LANGUAGES = ["en", "da"]
UPDATE_INTERVAL = timedelta(seconds=60)

DATA_BACKUP_AGENT_LISTENERS: HassKey[list[Callable[[], None]]] = HassKey(
    f"{DOMAIN}.backup_agent_listeners"
)

NAMES = {
    "en": {
        "buddy_online": "Buddy online",
        "receiving_paused": "Receiving paused",
        "last_backup": "Last backup from buddy",
        "stored": "Stored for buddy",
    },
    "da": {
        "buddy_online": "Ven online",
        "receiving_paused": "Modtagelse på pause",
        "last_backup": "Seneste backup fra ven",
        "stored": "Gemt for ven",
    },
}
