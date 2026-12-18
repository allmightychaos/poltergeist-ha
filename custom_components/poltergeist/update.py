"""One update entity per PC: shows the Poltergeist version on the PC and installs a newer one on request (Poltergeist 0.7 or newer)."""

from __future__ import annotations

import time
from typing import Any

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import PoltergeistCoordinator, supports_update

INSTALL_TIMEOUT = 15 * 60  # seconds after which "installing" is given up if the PC never reports back


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator: PoltergeistCoordinator = entry.runtime_data
    if supports_update(coordinator.info):
        async_add_entities([PoltergeistUpdate(coordinator)])


class PoltergeistUpdate(CoordinatorEntity[PoltergeistCoordinator], UpdateEntity):
    """Stays available while the PC restarts after a click, so that "installing" is visible."""

    _attr_has_entity_name = True
    _attr_translation_key = "update"
    _attr_supported_features = UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS  # PROGRESS: in_progress comes from the PC, not from the length of the call

    def __init__(self, coordinator: PoltergeistCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.info['id']}_update"
        self._attr_device_info = coordinator.device_info
        self._installing = False
        self._started = 0.0
        self._seen = False  # the PC was seen installing or away since the click
        self._result_time = 0  # time of the newest result the PC had at the click (a newer one ends "installing" even if the PC was never seen installing)

    @property
    def _update(self) -> dict[str, Any] | None:
        update = (self.coordinator.data or {}).get("update")
        return update if isinstance(update, dict) else None

    @property
    def available(self) -> bool:
        return self._installing or (self.coordinator.data["online"] and self._update is not None)

    @property
    def installed_version(self) -> str | None:
        update = self._update
        return (update or {}).get("installed") or self.coordinator.info.get("version")

    @property
    def latest_version(self) -> str | None:
        update = self._update or {}
        return (update.get("latest") if update.get("available") else None) or self.installed_version

    @property
    def release_url(self) -> str | None:
        return (self._update or {}).get("notes_url") or None

    @property
    def in_progress(self) -> bool:
        return self._installing

    def _handle_coordinator_update(self) -> None:
        if self._installing:
            data = self.coordinator.data
            update = self._update
            if not data["online"] or (update or {}).get("state") == "installing":
                self._seen = True
            elif update is not None and update.get("state") == "idle" and (self._seen or self._newer_result(update)):
                self._installing = False  # back with a new version, or with the old one after a failure or rollback
            elif time.monotonic() - self._started > INSTALL_TIMEOUT:
                self._installing = False
        super()._handle_coordinator_update()

    def _newer_result(self, update: dict[str, Any]) -> bool:
        """The PC reports a result (ok, failed, rolled back) that is newer than the one at the click: the install attempt is over, however short it was."""
        result = update.get("result")
        return isinstance(result, dict) and isinstance(result.get("time"), (int, float)) and result["time"] > self._result_time

    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        result = (self._update or {}).get("result")
        self._result_time = result["time"] if isinstance(result, dict) and isinstance(result.get("time"), (int, float)) else 0
        await self.coordinator.async_install_update()  # raises if the PC refuses
        self._installing = True
        self._seen = False
        self._started = time.monotonic()
        self.async_write_ha_state()
