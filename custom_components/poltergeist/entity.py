"""Common base and setup of the entities."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import PoltergeistCoordinator, descriptions, title_of


class PoltergeistEntity(CoordinatorEntity[PoltergeistCoordinator]):
    """Entity of an add-on; available while the PC answers and the add-on is in the status."""

    _attr_has_entity_name = True
    _needs_enabled = False  # actions only work while the function is switched on at the PC

    def __init__(
        self, coordinator: PoltergeistCoordinator, unique_id: str, key: str, addon: str, spec: dict[str, Any]
    ) -> None:
        super().__init__(coordinator)
        self._addon = addon
        self._spec = spec
        self._attr_unique_id = unique_id
        self._attr_name = title_of(coordinator.hass, spec, key)
        self._attr_icon = spec.get("icon")
        self._attr_device_info = coordinator.device_info

    @property
    def plugin(self) -> dict[str, Any] | None:
        return self.coordinator.data["plugins"].get(self._addon)

    @property
    def available(self) -> bool:
        plugin = self.plugin
        return (
            super().available
            and self.coordinator.data["online"]
            and plugin is not None
            and (plugin.get("enabled", True) or not self._needs_enabled)
        )


def setup_platform(
    entry: ConfigEntry, add: AddConfigEntryEntitiesCallback, platform: str, cls: Callable[..., PoltergeistEntity]
) -> None:
    """Create the entities. If the description changes, the coordinator reloads the entry."""
    coordinator: PoltergeistCoordinator = entry.runtime_data
    add(
        [
            cls(coordinator, f"{coordinator.info['id']}_{addon}_{key}", key, addon, spec)
            for key, addon, spec in descriptions(coordinator.info, coordinator.selected, platform)
        ]
    )
