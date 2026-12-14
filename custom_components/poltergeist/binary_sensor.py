"""Yes/no indicators from the description, plus "reachable"."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import PoltergeistCoordinator
from .entity import PoltergeistEntity, setup_platform


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator: PoltergeistCoordinator = entry.runtime_data
    async_add_entities([Connectivity(coordinator)])
    setup_platform(entry, async_add_entities, "binary_sensor", PoltergeistBinarySensor)


class Connectivity(CoordinatorEntity[PoltergeistCoordinator], BinarySensorEntity):
    """Stays available while the PC is off."""

    _attr_has_entity_name = True
    _attr_translation_key = "connectivity"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: PoltergeistCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.info['id']}_connectivity"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.coordinator.last_update_success and self.coordinator.data["online"]


class PoltergeistBinarySensor(PoltergeistEntity, BinarySensorEntity):
    @property
    def is_on(self) -> bool | None:
        value = (self.plugin or {}).get(self._spec["key"])
        return value if isinstance(value, bool) else None
