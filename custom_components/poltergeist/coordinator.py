"""Polls the PC and runs actions."""

from __future__ import annotations

from datetime import timedelta
import hashlib
import json
import logging
from typing import Any

from aiohttp import web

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
    PoltergeistError,
    RateLimited,
    Updating,
)
from .const import CONF_ADDONS, CONF_HASH, CONF_INFO, CONF_PORT, CONF_SECRET, CONF_TOKEN, CONF_WEBHOOK, DOMAIN

_LOGGER = logging.getLogger(__name__)

OFFLINE: dict[str, Any] = {"online": False, "plugins": {}, "busy": []}
PLATFORMS = ["binary_sensor", "button", "select", "update"]
ONLINE_INTERVAL = timedelta(seconds=60)
OFFLINE_INTERVAL = timedelta(seconds=15)  # a PC that was switched on should soon show as reachable
PAUSE_INTERVAL = timedelta(minutes=10)  # while the PC sleeps: fallback in case the report after waking up is lost
REFRESH_AFTER = (2, 5, 10, 20, 30)  # seconds after an action at which the PC is polled again
EVENTS = ("changed", "suspend", "shutdown")  # what the PC reports to the webhook


def _plain(info: dict[str, Any]) -> dict[str, Any]:
    """Description without "enabled" (on/off at the PC changes neither entities nor device) and without the volatile "update"."""
    return {
        **{k: v for k, v in info.items() if k != "update"},
        "addons": [{k: v for k, v in a.items() if k != "enabled"} for a in info.get("addons", [])],
    }


def supports_update(info: dict[str, Any]) -> bool:
    """Poltergeist 0.7 and newer can update itself (/update/install)."""
    try:
        parts = tuple(int(p) for p in str(info.get("version", "")).split("-")[0].split(".")[:2])
    except ValueError:
        return False
    return parts >= (0, 7)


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
        self._paused = False  # the PC reported "suspend": only the slow fallback poll until it answers or reports
        self._reporting = False  # a poll caused by "changed" is running
        self._queued = False  # another "changed" came meanwhile: poll once more afterwards (never more than one)
        self._announced = False  # subscribed once since this setup (the Home Assistant port may have changed)
        self._epoch = 0  # counts "suspend"/"shutdown": a poll that started before one must not overwrite it
        self._no_push = False  # the PC answered 404 to /subscribe (old host): do not ask again until it was away or changed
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
        epoch = self._epoch
        try:
            status = await self.client.status()
            if epoch != self._epoch:  # "suspend"/"shutdown" came while asking: the answer is older than that report
                return self.data or OFFLINE
            new = status.get("info")  # checksum of the description; if missing, the add-on names are compared
            names = set(status.get("plugins", {}))
            if not self._described or (new != self._hash if new else names != {a["name"] for a in self.info.get("addons", [])}):
                await self._async_refresh_info(new)
                self._described = True
        except CannotConnect:
            if epoch != self._epoch:
                return self.data or OFFLINE
            if self.data is None or self.data["online"]:
                _LOGGER.debug("PC %s is not reachable", self.name)
            self._no_push = False  # it was away: ask for the subscription again when it is back
            if not self._paused:  # a sleeping PC stays on the slow fallback until it answers or reports
                self.update_interval = OFFLINE_INTERVAL
            return OFFLINE
        except Forbidden as err:
            raise ConfigEntryAuthFailed from err
        except (ApiError, NotFound, RateLimited) as err:
            raise UpdateFailed(str(err) or type(err).__name__) from err
        await self._async_subscribe(status)
        if epoch != self._epoch:
            return self.data or OFFLINE
        self._paused = False  # every successful answer switches polling on again
        self.update_interval = ONLINE_INTERVAL
        update = status.get("update")  # only with Poltergeist 0.7 or newer
        return {"online": True, "plugins": status.get("plugins", {}), "busy": status.get("busy", []), "update": update if isinstance(update, dict) else None}

    async def _async_subscribe(self, status: dict[str, Any]) -> None:
        """Let the PC report to our webhook, if it supports that and does not know it yet. Never fails a poll."""
        webhook_id = self.config_entry.data[CONF_WEBHOOK]
        api = self.hass.config.api
        # no "push" field: host older than 0.5. With https the PC could not report (it only speaks plain http): stays polled.
        if self._no_push or api is None or api.use_ssl or "push" not in status:
            return
        if self._announced and status["push"] == hashlib.sha256(webhook_id.encode()).hexdigest()[:16]:
            return
        try:
            await self.client.subscribe(webhook_id, api.port)
            self._announced = True
        except NotFound:
            self._no_push = True
        except PoltergeistError as err:
            _LOGGER.debug("PC %s: subscribing failed (%s), polling goes on", self.name, type(err).__name__)

    async def async_handle_webhook(self, hass: HomeAssistant, webhook_id: str, request: web.Request) -> web.Response:
        """The PC reports an event. Always 200; unknown or malformed content is ignored. The content is never taken as state."""
        try:
            body = await request.read()
            data = json.loads(body) if len(body) <= 1024 else None
        except (ValueError, UnicodeError):
            data = None
        event = data.get("event") if isinstance(data, dict) else None
        if event in EVENTS:
            self.async_event(event)
        return web.Response(status=200)

    def async_event(self, event: str) -> None:
        if event == "changed":  # ask now (the content of a report is never state); this also wakes a paused coordinator
            self._paused = False
            self.update_interval = OFFLINE_INTERVAL  # an error answer must not stop the polling; a good one sets it back
            if self._reporting:  # one more poll at most, however many reports come meanwhile
                self._queued = True
                return
            self._reporting = True
            self.config_entry.async_create_background_task(self.hass, self._report_poll(), f"{DOMAIN} refresh")
            return
        self._epoch += 1
        self._queued = False
        self._cancel_refreshes()
        self._debounced_refresh.async_cancel()
        self._paused = event == "suspend"  # suspend: ask only every 10 minutes; shutdown: ask every 15 s
        self.update_interval = PAUSE_INTERVAL if self._paused else OFFLINE_INTERVAL
        self.async_set_updated_data(OFFLINE)

    async def _report_poll(self) -> None:
        try:
            while True:
                self._queued = False
                await self.async_refresh()
                if not self._queued:
                    return
        finally:
            self._reporting = False

    async def _async_refresh_info(self, new_hash: str | None) -> None:
        """Fetch and remember /info. If the description really changed, the entry is reloaded once (rebuilds the entities, cleans up)."""
        self._no_push = False  # new version or description: the PC may know /subscribe now
        info = {k: v for k, v in (await self.client.info()).items() if k != "update"}  # "update" is volatile: never stored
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
        wanted = {f"{prefix}_connectivity", f"{prefix}_wake"} | ({f"{prefix}_update"} if supports_update(self.info) else set()) | {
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
        except Updating:
            raise self._error("updating") from None
        except Busy:
            raise self._error("busy") from None
        except CannotConnect:
            raise self._error("unreachable") from None
        except (NotFound, ApiError):
            raise self._error("failed") from None
        self._cancel_refreshes()  # a new action restarts the schedule
        self._timers = [async_call_later(self.hass, s, self._refresh_job) for s in REFRESH_AFTER]

    async def async_install_update(self) -> None:
        """Ask the PC to install its update (one attempt) and poll again soon after."""
        try:
            await self.client.install_update()
        except Busy:
            raise self._error("update_busy") from None
        except NotFound:
            raise self._error("no_update") from None
        except Forbidden:
            raise self._error("rejected") from None
        except CannotConnect:
            raise self._error("unreachable") from None
        except RateLimited:
            raise self._error("rate_limited") from None
        except ApiError:
            raise self._error("failed") from None
        self._cancel_refreshes()
        self._timers = [async_call_later(self.hass, s, self._refresh_job) for s in REFRESH_AFTER]

    def async_woken(self) -> None:
        """Wake-on-LAN was sent: ask every 15 s from now on (also out of the 10-minute standby wait), so "Reachable" soon follows."""
        self._paused = False
        self.update_interval = OFFLINE_INTERVAL
        if self._listeners:
            self._schedule_refresh()

    def _cancel_refreshes(self) -> None:
        for cancel in self._timers:
            cancel()
        self._timers = []

    async def _refresh_job(self, _now: Any) -> None:
        await self.async_refresh()

    @staticmethod
    def _error(key: str) -> HomeAssistantError:
        return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)
