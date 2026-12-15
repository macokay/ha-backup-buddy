"""Backup Buddy: keep each other's Home Assistant backups."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback

from .const import DATA_BACKUP_AGENT_LISTENERS
from .coordinator import BuddyConfigEntry, BuddyCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


def _roles(coordinator: BuddyCoordinator) -> tuple[bool, bool]:
    return bool(coordinator.data.get("send")), bool(coordinator.data.get("receive"))


async def async_setup_entry(hass: HomeAssistant, entry: BuddyConfigEntry) -> bool:
    coordinator = BuddyCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    roles = _roles(coordinator)

    @callback
    def reload_if_the_add_on_changed_role() -> None:
        if coordinator.last_update_success and _roles(coordinator) != roles:
            hass.config_entries.async_schedule_reload(entry.entry_id)

    @callback
    def notify_backup() -> None:
        for listener in hass.data.get(DATA_BACKUP_AGENT_LISTENERS, []):
            listener()

    entry.async_on_unload(
        coordinator.async_add_listener(reload_if_the_add_on_changed_role)
    )
    entry.async_on_unload(entry.async_on_state_change(notify_backup))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BuddyConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
