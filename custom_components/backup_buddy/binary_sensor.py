"""Is the friend there, and is there room."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import BuddyConfigEntry
from .entity import BuddyEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BuddyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = []
    if coordinator.data.get("send"):
        entities.append(BuddyOnline(coordinator, "buddy_online"))
    if coordinator.data.get("receive"):
        entities.append(ReceivingPaused(coordinator, "receiving_paused"))
    async_add_entities(entities)


class BuddyOnline(BuddyEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get("online")


class ReceivingPaused(BuddyEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self) -> bool | None:
        receive = self.coordinator.data.get("receive")
        return receive["paused"] if receive else None
