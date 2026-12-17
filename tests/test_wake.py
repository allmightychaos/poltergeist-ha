"""Button "Power on": Wake-on-LAN, with the sending mocked (no packet leaves the test)."""

from __future__ import annotations

import copy
from unittest.mock import patch

import pytest

from custom_components.poltergeist.coordinator import OFFLINE_INTERVAL, PAUSE_INTERVAL

from .fake_pc import INFO, FakePC
from .test_integration import add_pc, eid, state, tick, unload_all  # noqa: F401 (unload_all is an autouse fixture)

SEND = "custom_components.poltergeist.button.send_magic_packet"
TARGETS = "custom_components.poltergeist.button._targets"


@pytest.fixture
async def pc():
    pc = FakePC()
    await pc.start()
    yield pc
    await pc.stop()


async def press(hass, pc):
    await hass.services.async_call("button", "press", {"entity_id": eid(hass, "button", pc, "wake")}, blocking=True)


async def test_press_sends_to_all_macs(hass, pc):
    pc.info["mac"] = ["aa:bb:cc:dd:ee:ff", "11:22:33:44:55:66"]
    await add_pc(hass, pc)
    assert hass.states.get(eid(hass, "button", pc, "wake")).attributes["icon"] == "mdi:power"
    with patch(SEND) as send, patch(TARGETS, return_value=["255.255.255.255", "127.255.255.255"]):
        await press(hass, pc)
    send.assert_called_once_with(["aa:bb:cc:dd:ee:ff", "11:22:33:44:55:66"], ["255.255.255.255", "127.255.255.255"])


async def test_targets_always_contain_global_broadcast(hass, pc):
    await add_pc(hass, pc)
    with patch(SEND) as send:
        await press(hass, pc)
    assert "255.255.255.255" in send.call_args.args[1]


async def test_available_while_pc_is_off_and_no_error_when_it_runs(hass, pc):
    await add_pc(hass, pc)
    with patch(SEND):
        await press(hass, pc)  # PC already runs: no error
    await pc.stop()
    await tick(hass, 61)
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert state(hass, "button", pc, "wake") != "unavailable"
    with patch(SEND) as send:
        await press(hass, pc)
    send.assert_called_once()


async def test_unavailable_without_mac(hass):
    info = copy.deepcopy(INFO)
    info["mac"] = []
    pc = FakePC(info=info)
    await pc.start()
    try:
        await add_pc(hass, pc)
        assert state(hass, "button", pc, "wake") == "unavailable"
    finally:
        await pc.stop()


async def test_press_sets_fast_interval_out_of_standby(hass, pc):
    entry = await add_pc(hass, pc)
    coordinator = entry.runtime_data
    coordinator.async_event("suspend")
    assert coordinator.update_interval == PAUSE_INTERVAL
    with patch(SEND):
        await press(hass, pc)
    assert coordinator.update_interval == OFFLINE_INTERVAL
    assert OFFLINE_INTERVAL.total_seconds() == 15
    assert not coordinator._paused


async def test_names(hass, pc):
    await add_pc(hass, pc)
    assert hass.states.get(eid(hass, "button", pc, "wake")).name.endswith(" Power on")


async def test_name_in_german(hass, pc):
    hass.config.language = "de"
    await add_pc(hass, pc)
    assert hass.states.get(eid(hass, "button", pc, "wake")).name.endswith(" Einschalten")
