"""What the friend has stored here."""

from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory, UnitOfInformation
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import BuddyConfigEntry
from .entity import BuddyEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BuddyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    if coordinator.data.get("receive"):
        async_add_entities(
            [LastBackup(coordinator, "last_backup"), Stored(coordinator, "stored")]
        )


class LastBackup(BuddyEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        value = (self.coordinator.data.get("receive") or {}).get("last_backup")
        return dt_util.parse_datetime(value) if value else None


class Stored(BuddyEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DATA_SIZE
    _attr_native_unit_of_measurement = UnitOfInformation.BYTES
    _attr_suggested_unit_of_measurement = UnitOfInformation.GIGABYTES
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    @property
    def native_value(self) -> int | None:
        return (self.coordinator.data.get("receive") or {}).get("stored")
