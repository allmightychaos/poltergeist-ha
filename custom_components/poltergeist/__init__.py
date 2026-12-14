"""Poltergeist: control a Windows PC from Home Assistant."""

from __future__ import annotations

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_WEBHOOK, DOMAIN
from .coordinator import PLATFORMS, PoltergeistCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if CONF_WEBHOOK not in entry.data:  # made once, survives reloads
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_WEBHOOK: webhook.async_generate_id()})
    webhook_id = entry.data[CONF_WEBHOOK]
    coordinator = PoltergeistCoordinator(hass, entry)
    webhook.async_register(
        hass, DOMAIN, entry.title, webhook_id, coordinator.async_handle_webhook, local_only=True, allowed_methods=["POST"]
    )
    entry.async_on_unload(lambda: webhook.async_unregister(hass, webhook_id))
    await coordinator.async_config_entry_first_refresh()
    coordinator.async_prune()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
