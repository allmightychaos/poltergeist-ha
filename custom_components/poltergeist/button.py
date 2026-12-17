"""One button per action."""

from __future__ import annotations

import ipaddress
import logging
import socket

from homeassistant.components import network
from homeassistant.components.button import ButtonEntity

from .coordinator import PoltergeistCoordinator
from .entity import PoltergeistEntity, setup_platform

_LOGGER = logging.getLogger(__name__)
WOL_PORT = 9


def send_magic_packet(macs: list[str], targets: list[str]) -> None:
    """Wake-on-LAN: 6 x 0xFF, then the MAC 16 times, as a UDP broadcast to every target (blocking)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for mac in macs:
            try:
                raw = bytes.fromhex(mac.replace(":", "").replace("-", ""))
            except ValueError:
                continue
            if len(raw) != 6:
                continue
            for target in targets:
                try:
                    sock.sendto(b"\xff" * 6 + raw * 16, (target, WOL_PORT))
                except OSError as err:
                    _LOGGER.debug("Wake-on-LAN to %s failed: %s", target, err)


async def _targets(hass, host: str) -> list[str]:
    """255.255.255.255 and, if the PC's address is in a network of this host, that network's broadcast address."""
    targets = ["255.255.255.255"]
    try:
        address = ipaddress.ip_address(host)
        for adapter in await network.async_get_adapters(hass):
            for ip in adapter["ipv4"]:
                net = ipaddress.ip_network(f"{ip['address']}/{ip['network_prefix']}", strict=False)
                if address in net and str(net.broadcast_address) not in targets:
                    targets.append(str(net.broadcast_address))
    except Exception:  # noqa: BLE001 - the directed broadcast is a bonus, never a reason to fail
        pass
    return targets


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([WakeButton(entry.runtime_data)])
    setup_platform(entry, async_add_entities, "button", PoltergeistButton)


class WakeButton(ButtonEntity):
    """Wake-on-LAN to the MACs the PC reported; belongs to the device, not to an add-on."""

    _attr_has_entity_name = True
    _attr_translation_key = "wake"
    _attr_icon = "mdi:power"

    def __init__(self, coordinator: PoltergeistCoordinator) -> None:
        self._coordinator = coordinator
        self._attr_unique_id = f"{coordinator.info['id']}_wake"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        return bool(self._coordinator.info.get("mac"))

    async def async_press(self) -> None:
        coordinator = self._coordinator
        targets = await _targets(self.hass, coordinator.config_entry.data["host"])
        await self.hass.async_add_executor_job(send_magic_packet, list(coordinator.info.get("mac", [])), targets)
        coordinator.async_woken()


class PoltergeistButton(PoltergeistEntity, ButtonEntity):
    _needs_enabled = True

    async def async_press(self) -> None:
        await self.coordinator.async_run(self._addon, self._spec["name"], self._spec.get("auth"))
