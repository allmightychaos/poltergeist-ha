"""Polls the PC and runs actions."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo, format_mac
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ApiError,
    BadResponse,
    Busy,
    CannotConnect,
    Client,
    Disabled,
    Forbidden,
    NotFound,
    RateLimited,
)
from .const import CONF_ADDONS, CONF_HASH, CONF_INFO, CONF_PORT, CONF_SECRET, CONF_TOKEN, DOMAIN

_LOGGER = logging.getLogger(__name__)

OFFLINE: dict[str, Any] = {"online": False, "plugins": {}, "busy": []}
PLATFORMS = ["binary_sensor", "button", "select"]
ONLINE_INTERVAL = timedelta(seconds=60)
OFFLINE_INTERVAL = timedelta(seconds=15)  # a PC that was switched on should soon show as reachable
REFRESH_AFTER = (2, 5, 10, 20, 30)  # seconds after an action at which the PC is polled again


def _plain(info: dict[str, Any]) -> dict[str, Any]:
    """Description without "enabled" (on/off at the PC changes neither entities nor device)."""
    return {**info, "addons": [{k: v for k, v in a.items() if k != "enabled"} for a in info.get("addons", [])]}


def title_of(hass: HomeAssistant, spec: dict[str, Any], key: str) -> str:
    """Name in the language of Home Assistant: "title_en" unless it runs in German (de, de-*); falls back to "title", then the key."""
    language = hass.config.language.lower().replace("_", "-")
    english = language != "de" and not language.startswith("de-")
    return (english and spec.get("title_en")) or spec.get("title") or key


def descriptions(
    info: dict[str, Any], selected: list[str], platform: str
) -> list[tuple[str, str, dict[str, Any]]]:
    """(key, add-on, description) of all entities of a platform from the PC description."""
    out = []
    for addon in info.get("addons", []):
        if addon["name"] not in selected:
            continue
        used = {s["action"] for s in addon.get("selects", [])}
        if platform == "button":
            out += [(a["name"], addon["name"], a) for a in addon.get("actions", []) if a["name"] not in used]
        elif platform == "select":
            out += [(f"{s['action']}_{s['arg']}", addon["name"], s) for s in addon.get("selects", [])]
        else:
            out += [(s["key"], addon["name"], s) for s in addon.get("sensors", [])]
    return out


class PoltergeistCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """One polling unit per PC."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=ONLINE_INTERVAL,
        )
        self.client = Client(
            async_get_clientsession(hass),
            entry.data["host"],
            entry.data[CONF_TOKEN],
            entry.data[CONF_SECRET],
            entry.data[CONF_PORT],
        )
        self.info: dict[str, Any] = entry.data[CONF_INFO]
        self._hash: str | None = entry.data.get(CONF_HASH)
        self._described = False  # /info has been fetched once since the start
        self._timers: list[CALLBACK_TYPE] = []
        entry.async_on_unload(self._cancel_refreshes)

    @property
    def selected(self) -> list[str]:
        return self.config_entry.options.get(CONF_ADDONS, [])

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.info["id"])},
            connections={(dr.CONNECTION_NETWORK_MAC, format_mac(m)) for m in self.info.get("mac", [])},
            name=self.info.get("name"),
            manufacturer="Poltergeist",
            sw_version=self.info.get("version"),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            status = await self.client.status()
            new = status.get("info")  # checksum of the description; if missing, the add-on names are compared
            names = set(status.get("plugins", {}))
            if not self._described or (new != self._hash if new else names != {a["name"] for a in self.info.get("addons", [])}):
                await self._async_refresh_info(new)
                self._described = True
        except CannotConnect:
            if self.data is None or self.data["online"]:
                _LOGGER.debug("PC %s is not reachable", self.name)
            self.update_interval = OFFLINE_INTERVAL
            return OFFLINE
        except Forbidden as err:
            raise ConfigEntryAuthFailed from err
        except (ApiError, NotFound, RateLimited) as err:
            raise UpdateFailed(str(err) or type(err).__name__) from err
        self.update_interval = ONLINE_INTERVAL
        return {"online": True, "plugins": status.get("plugins", {}), "busy": status.get("busy", [])}

    async def _async_refresh_info(self, new_hash: str | None) -> None:
        """Fetch and remember /info. If the description really changed, the entry is reloaded once (rebuilds the entities, cleans up)."""
        info = await self.client.info()
        changed = _plain(info) != _plain(self.info)
        data = {**self.config_entry.data, CONF_HASH: new_hash}
        if changed:
            data[CONF_INFO] = info
            self.info = info
        self._hash = new_hash
        if data != dict(self.config_entry.data):
            self.hass.config_entries.async_update_entry(self.config_entry, data=data)
        if changed:
            self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)

    def async_prune(self) -> None:
        """Remove entities that no longer exist according to description and selection."""
        prefix = self.info["id"]
        wanted = {f"{prefix}_connectivity"} | {
            f"{prefix}_{addon}_{key}"
            for platform in PLATFORMS
            for key, addon, _ in descriptions(self.info, self.selected, platform)
        }
        registry = er.async_get(self.hass)
        for ent in er.async_entries_for_config_entry(registry, self.config_entry.entry_id):
            if ent.unique_id not in wanted:
                registry.async_remove(ent.entity_id)

    async def async_run(
        self, addon: str, action: str, auth: str | None = None, body: dict[str, Any] | None = None
    ) -> None:
        """Run an action (one attempt) and poll again soon after."""
        try:
            await self.client.action(addon, action, auth, body)
        except Disabled:
            raise self._error("disabled") from None
        except BadResponse:
            raise self._error("bad_response") from None
        except Forbidden:
            raise self._error("rejected") from None
        except RateLimited:
            raise self._error("rate_limited") from None
        except Busy:
            raise self._error("busy") from None
        except CannotConnect:
            raise self._error("unreachable") from None
        except (NotFound, ApiError):
            raise self._error("failed") from None
        self._cancel_refreshes()  # a new action restarts the schedule
        self._timers = [async_call_later(self.hass, s, self._refresh_job) for s in REFRESH_AFTER]

    def _cancel_refreshes(self) -> None:
        for cancel in self._timers:
            cancel()
        self._timers = []

    async def _refresh_job(self, _now: Any) -> None:
        await self.async_refresh()

    @staticmethod
    def _error(key: str) -> HomeAssistantError:
        return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)
