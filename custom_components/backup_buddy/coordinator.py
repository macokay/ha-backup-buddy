"""Poll the add-on for what it does and whether the friend answers."""

import logging
from typing import Any

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import BuddyError, WebDav, async_fetch_status
from .const import CONF_TOKEN, DOMAIN, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)

type BuddyConfigEntry = ConfigEntry[BuddyCoordinator]


class BuddyCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    config_entry: BuddyConfigEntry

    def __init__(self, hass: HomeAssistant, entry: BuddyConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.session = async_get_clientsession(hass)

    @property
    def dav(self) -> WebDav:
        """The friend's storage, with the current settings."""
        send = self.data.get("send") if self.data else None
        if not send:
            raise BuddyError("Sending is not set up in the Backup Buddy add-on")
        return WebDav(self.session, send["url"], send["username"], send["password"])

    async def _async_update_data(self) -> dict[str, Any]:
        data = self.config_entry.data
        try:
            status = await async_fetch_status(
                self.session, data[CONF_HOST], data[CONF_PORT], data[CONF_TOKEN]
            )
        except (BuddyError, ClientError, TimeoutError, ValueError) as err:
            raise UpdateFailed(
                f"The Backup Buddy add-on does not answer: {err}"
            ) from err
        status["online"] = None
        if send := status.get("send"):
            try:
                await WebDav(
                    self.session, send["url"], send["username"], send["password"]
                ).list()
                status["online"] = True
            except (BuddyError, ClientError, TimeoutError):
                status["online"] = False
        return status
