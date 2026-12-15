"""Set up Backup Buddy. Everything is configured in the add-on; here it is only added."""

from typing import Any

import voluptuous as vol
from aiohttp import ClientError
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.hassio import is_hassio
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
from homeassistant.helpers.service_info.hassio import HassioServiceInfo

from .client import BuddyError, async_fetch_status
from .const import CONF_LANGUAGE, CONF_TOKEN, DOMAIN, LANGUAGES


def default_language(hass: HomeAssistant) -> str:
    return "da" if hass.config.language.startswith("da") else "en"


async def async_discovered(hass: HomeAssistant) -> dict[str, Any] | None:
    """Ask the Supervisor what the add-on has announced."""
    if not is_hassio(hass):
        return None
    from homeassistant.components.hassio import get_supervisor_client

    for message in await get_supervisor_client(hass).discovery.list():
        if message.service == DOMAIN:
            return message.config
    return None


class BuddyConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._found: dict[str, Any] = {}

    async def async_step_hassio(
        self, discovery_info: HassioServiceInfo
    ) -> ConfigFlowResult:
        return await self._async_offer(discovery_info.config)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not (config := await async_discovered(self.hass)):
            return self.async_abort(reason="not_found")
        return await self._async_offer(config)

    async def _async_offer(self, config: dict[str, Any]) -> ConfigFlowResult:
        self._found = {
            CONF_HOST: config[CONF_HOST],
            CONF_PORT: int(config[CONF_PORT]),
            CONF_TOKEN: config[CONF_TOKEN],
        }
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured(updates=self._found)
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            try:
                status = await async_fetch_status(
                    async_get_clientsession(self.hass),
                    self._found[CONF_HOST],
                    self._found[CONF_PORT],
                    self._found[CONF_TOKEN],
                )
            except (BuddyError, ClientError, TimeoutError, ValueError):
                errors["base"] = "cannot_connect"
            else:
                buddy = status.get("buddy")
                return self.async_create_entry(
                    title=f"Backup Buddy: {buddy}" if buddy else "Backup Buddy",
                    data={**self._found, CONF_LANGUAGE: default_language(self.hass)},
                )
        self._set_confirm_only()
        return self.async_show_form(step_id="confirm", errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(entry, data_updates=user_input)
        schema = vol.Schema(
            {
                vol.Required(CONF_LANGUAGE): SelectSelector(
                    SelectSelectorConfig(
                        options=LANGUAGES,
                        translation_key=CONF_LANGUAGE,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(schema, entry.data),
        )
