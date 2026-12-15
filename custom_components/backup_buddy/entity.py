"""What the sensors have in common."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_LANGUAGE, DOMAIN, NAMES
from .coordinator import BuddyCoordinator


class BuddyEntity(CoordinatorEntity[BuddyCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: BuddyCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = NAMES[entry.data.get(CONF_LANGUAGE, "en")][key]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Backup Buddy",
            manufacturer="Mac O Kay",
            entry_type=DeviceEntryType.SERVICE,
        )
