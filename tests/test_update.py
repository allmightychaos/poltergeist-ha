"""The update entity: versions, release notes, install on click, "in progress" until the PC is back, old hosts."""

from __future__ import annotations

import copy
from unittest.mock import patch

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .fake_pc import INFO, FakePC
from .test_integration import add_pc, eid, pc, state, tick, unload_all  # noqa: F401 - fixtures

NEW = {"installed": "0.7.0", "latest": "0.7.1", "available": True, "notes_url": "https://example.test/notes", "state": "idle", "checked": 1}


@pytest.fixture
async def pc7():
    info = copy.deepcopy(INFO)
    info["version"] = "0.7.0"
    pc = FakePC(info=info)
    pc.update = dict(NEW)
    await pc.start()
    yield pc
    await pc.stop()


def entity(hass: HomeAssistant, pc: FakePC) -> str:
    return eid(hass, "update", pc, "update")


async def test_entity_shows_versions_and_release_notes(hass, pc7):
    await add_pc(hass, pc7)
    s = hass.states.get(entity(hass, pc7))
    assert s.state == "on"
    assert s.attributes["installed_version"] == "0.7.0" and s.attributes["latest_version"] == "0.7.1"
    assert s.attributes["release_url"] == "https://example.test/notes"
    assert s.attributes["in_progress"] is False
    assert s.attributes["friendly_name"] == "PC-ALPHA Software"


async def test_up_to_date(hass, pc7):
    pc7.update = {**NEW, "latest": "0.7.0", "available": False, "notes_url": ""}
    await add_pc(hass, pc7)
    s = hass.states.get(entity(hass, pc7))
    assert s.state == "off" and s.attributes["release_url"] is None


async def test_install_posts_once_and_stays_in_progress_until_the_new_version_answers(hass, pc7):
    await add_pc(hass, pc7)
    await hass.services.async_call("update", "install", {"entity_id": entity(hass, pc7)}, blocking=True)
    assert pc7.count("POST", "/update/install") == 1
    assert hass.states.get(entity(hass, pc7)).attributes["in_progress"] is True
    pc7.update = {**NEW, "state": "installing"}
    await tick(hass, 3)
    assert hass.states.get(entity(hass, pc7)).attributes["in_progress"] is True
    await pc7.stop()  # the PC restarts: unavailable is not shown, installing stays
    await tick(hass, 65)
    s = hass.states.get(entity(hass, pc7))
    assert s.state != "unavailable" and s.attributes["in_progress"] is True
    pc7.info["version"] = "0.7.1"
    pc7.update = {**NEW, "installed": "0.7.1", "latest": "0.7.1", "available": False, "notes_url": ""}
    await pc7.start()
    await tick(hass, 20)
    s = hass.states.get(entity(hass, pc7))
    assert s.state == "off" and s.attributes["installed_version"] == "0.7.1" and s.attributes["in_progress"] is False
    assert pc7.count("POST", "/update/install") == 1  # never repeated


async def test_failure_or_rollback_ends_in_progress(hass, pc7):
    await add_pc(hass, pc7)
    await hass.services.async_call("update", "install", {"entity_id": entity(hass, pc7)}, blocking=True)
    pc7.update = {**NEW, "state": "installing"}
    await tick(hass, 3)
    pc7.update = {**NEW, "state": "idle", "result": {"version": "0.7.1", "state": "rolled_back", "message": "no_ack", "time": 5}}
    await tick(hass, 20)
    s = hass.states.get(entity(hass, pc7))
    assert s.attributes["in_progress"] is False and s.attributes["installed_version"] == "0.7.0" and s.state == "on"


async def test_short_failure_between_two_polls_ends_in_progress(hass, pc7):
    old = {"version": "0.7.1", "state": "failed", "message": "hash", "time": 100}
    pc7.update = {**NEW, "result": old}
    await add_pc(hass, pc7)
    await hass.services.async_call("update", "install", {"entity_id": entity(hass, pc7)}, blocking=True)
    await tick(hass, 3)
    assert hass.states.get(entity(hass, pc7)).attributes["in_progress"] is True  # the old result is not an answer to this click
    pc7.update = {**NEW, "result": {**old, "message": "signature", "time": 160}}  # installing was never seen: the PC failed within one poll
    await tick(hass, 65)
    assert hass.states.get(entity(hass, pc7)).attributes["in_progress"] is False


@pytest.mark.parametrize("code, key", [(409, "busy"), (404, "no_update"), (429, "rate_limited")])
async def test_refusals_raise_and_do_not_show_progress(hass, pc7, code, key):
    await add_pc(hass, pc7)
    pc7.install_status = code
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call("update", "install", {"entity_id": entity(hass, pc7)}, blocking=True)
    assert err.value.translation_key == {"busy": "update_busy", "no_update": "no_update", "rate_limited": "rate_limited"}[key]
    assert hass.states.get(entity(hass, pc7)).attributes["in_progress"] is False


async def test_old_host_has_no_update_entity(hass, pc):
    await add_pc(hass, pc)  # version 0.5.0, no "update" in /status
    assert eid(hass, "update", pc, "update") is None


async def test_host_07_without_update_field_is_unavailable(hass, pc7):
    pc7.update = None
    await add_pc(hass, pc7)
    assert hass.states.get(entity(hass, pc7)).state == "unavailable"


async def test_pc_off_makes_it_unavailable_when_not_installing(hass, pc7):
    await add_pc(hass, pc7)
    await pc7.stop()
    await tick(hass, 65)
    assert hass.states.get(entity(hass, pc7)).state == "unavailable"


async def test_latest_version_is_installed_when_nothing_is_available(hass, pc7):
    pc7.update = {**NEW, "available": False}  # a newer "latest" that the PC cannot install
    await add_pc(hass, pc7)
    s = hass.states.get(entity(hass, pc7))
    assert s.state == "off" and s.attributes["latest_version"] == "0.7.0"


async def test_update_in_info_is_not_stored_and_does_not_reload(hass, pc7):
    entry = await add_pc(hass, pc7)
    assert "update" not in entry.data["info"]
    await hass.config_entries.async_unload(entry.entry_id)
    pc7.update = {**NEW, "latest": "0.7.2", "checked": 99}  # volatile; /info carries it like the real host
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        await tick(hass, 61)
        assert reload.call_count == 0
    assert pc7.count("GET", "/info") >= 2 and "update" not in entry.data["info"]
