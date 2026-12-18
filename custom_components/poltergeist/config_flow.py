"""Setup: address + connection code, choose add-ons, reconfigure, re-authenticate."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.util.network import is_host_valid

from .api import CannotConnect, Client, Forbidden, InvalidCode, NotFound, PoltergeistError, parse_code
from .const import CONF_ADDONS, CONF_INFO, CONF_PORT, CONF_SECRET, CONF_TOKEN, DOMAIN
from .coordinator import title_of

CONF_CODE = "code"


def _addon_field(hass: HomeAssistant, info: dict[str, Any], default: list[str]) -> dict[Any, Any]:
    options = [{"value": a["name"], "label": title_of(hass, a, a["name"])} for a in info.get("addons", [])]
    return {
        vol.Required(CONF_ADDONS, default=default): SelectSelector(
            SelectSelectorConfig(options=options, multiple=True)
        )
    }


class PoltergeistConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._info: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> PoltergeistOptionsFlow:
        return PoltergeistOptionsFlow()

    async def _async_check(
        self, host: str, token: str, secret: str, port: int
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Asks /info; result (data, None) or (None, error key)."""
        client = Client(async_get_clientsession(self.hass), host, token, secret, port)
        try:
            info = await client.info()
        except CannotConnect:
            return None, "cannot_connect"
        except Forbidden:
            return None, "invalid_auth"
        except NotFound:
            return None, "too_old"
        except PoltergeistError:
            return None, "unknown"
        if not isinstance(info.get("id"), str) or not isinstance(info.get("name"), str):
            return None, "too_old"
        return {CONF_HOST: host, CONF_TOKEN: token, CONF_SECRET: secret, CONF_PORT: port, CONF_INFO: {k: v for k, v in info.items() if k != "update"}}, None

    async def _async_check_input(self, host: str, code: str) -> tuple[dict[str, Any] | None, str | None]:
        host = host.strip()
        if not is_host_valid(host):
            return None, "invalid_host"
        try:
            token, secret, port = parse_code(code)
        except InvalidCode:
            return None, "invalid_code"
        return await self._async_check(host, token, secret, port)

    # ---- Adding
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data, error = await self._async_check_input(user_input[CONF_HOST], user_input[CONF_CODE])
            if data:
                await self.async_set_unique_id(data[CONF_INFO]["id"])
                self._abort_if_unique_id_configured()
                self._data = data
                return await self.async_step_addons()
            errors["base"] = error or "unknown"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str,
                    vol.Required(CONF_CODE): str,
                }
            ),
            errors=errors,
        )

    async def async_step_addons(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        info = self._data[CONF_INFO]
        if user_input is not None:
            return self.async_create_entry(title=info["name"], data=self._data, options=user_input)
        enabled = [a["name"] for a in info.get("addons", []) if a.get("enabled")]
        return self.async_show_form(step_id="addons", data_schema=vol.Schema(_addon_field(self.hass, info, enabled)))

    # ---- New address via DHCP (known devices only, by MAC)
    async def _async_moved(self, entry: ConfigEntry, ip: str) -> bool:
        """Only if the old address does not answer and the new one reports the same id; otherwise nothing changes."""
        old = Client(
            async_get_clientsession(self.hass), entry.data[CONF_HOST], entry.data[CONF_TOKEN], entry.data[CONF_SECRET], entry.data[CONF_PORT]
        )
        try:
            await old.status()
        except CannotConnect:
            pass
        except PoltergeistError:
            return False  # it answers, just differently: the PC is still there
        else:
            return False
        data, _ = await self._async_check(ip, entry.data[CONF_TOKEN], entry.data[CONF_SECRET], entry.data[CONF_PORT])
        return bool(data) and data[CONF_INFO]["id"] == entry.unique_id

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        mac = dr.format_mac(discovery_info.macaddress)
        for device in dr.async_get(self.hass).async_get_devices(connections={(dr.CONNECTION_NETWORK_MAC, mac)}):
            for entry in self._async_current_entries(include_ignore=False):
                if (
                    entry.entry_id == device.config_entry_id
                    and entry.data[CONF_HOST] != discovery_info.ip
                    and await self._async_moved(entry, discovery_info.ip)
                ):
                    return self.async_update_reload_and_abort(
                        entry, data_updates={CONF_HOST: discovery_info.ip}, reason="already_configured"
                    )
        return self.async_abort(reason="already_configured")

    # ---- Token rejected
    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data, error = await self._async_check_input(entry.data[CONF_HOST], user_input[CONF_CODE])
            if data:
                await self.async_set_unique_id(data[CONF_INFO]["id"])
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(entry, data_updates=data)
            errors["base"] = error or "unknown"
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_CODE): str}),
            description_placeholders={"name": entry.title},
            errors=errors,
        )

    # ---- Change the IP, optionally a new code
    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            code = user_input.get(CONF_CODE, "").strip()
            if code:
                data, error = await self._async_check_input(user_input[CONF_HOST], code)
            elif is_host_valid(user_input[CONF_HOST].strip()):
                data, error = await self._async_check(
                    user_input[CONF_HOST].strip(), entry.data[CONF_TOKEN], entry.data[CONF_SECRET], entry.data[CONF_PORT]
                )
            else:
                data, error = None, "invalid_host"
            if data:
                await self.async_set_unique_id(data[CONF_INFO]["id"])
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(entry, data_updates=data)
            errors["base"] = error or "unknown"
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=(user_input or entry.data)[CONF_HOST]): str,
                    vol.Optional(CONF_CODE, default=""): str,
                }
            ),
            errors=errors,
        )


class PoltergeistOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        info = self.config_entry.data[CONF_INFO]
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        known = {a["name"] for a in info.get("addons", [])}
        current = [n for n in self.config_entry.options.get(CONF_ADDONS, []) if n in known]
        return self.async_show_form(step_id="init", data_schema=vol.Schema(_addon_field(self.hass, info, current)))
