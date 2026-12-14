"""The PC reports changes itself (webhook): subscribing, events, pausing while the PC sleeps."""

from __future__ import annotations

import asyncio
import copy
import hashlib
import logging
import re

import pytest

from homeassistant.components.http import ApiConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.setup import async_setup_component

from custom_components.poltergeist.const import DOMAIN

from .fake_pc import INFO, FakePC
from .test_integration import add_pc, dhcp_known, eid, pc, pc2, select_plan, state, tick, unload_all  # noqa: F401


async def report(client_factory, entry, payload=None, *, raw: bytes | None = None, method: str = "post"):
    client = await client_factory()
    url = f"/api/webhook/{entry.data['webhook_id']}"
    resp = await getattr(client, method)(url, **({"data": raw} if raw is not None else {"json": payload}))
    return resp.status


def digest(webhook_id: str) -> str:
    return hashlib.sha256(webhook_id.encode()).hexdigest()[:16]


def interval(entry):
    return entry.runtime_data.update_interval


# ---- Subscribing
async def test_subscribes_once_at_the_first_contact(hass, pc):
    entry = await add_pc(hass, pc)
    assert re.fullmatch("[0-9a-f]{64}", entry.data["webhook_id"])
    assert pc.subscription == {"webhook_id": entry.data["webhook_id"], "port": 8123, "ip": "127.0.0.1"}
    assert pc.count("POST", "/subscribe") == 1
    await tick(hass, 61)
    await tick(hass, 122)
    assert pc.count("POST", "/subscribe") == 1  # "push" matches: nothing more to do


async def test_subscribes_again_when_push_does_not_match(hass, pc):
    entry = await add_pc(hass, pc)
    pc.subscription = None  # the PC lost it (data folder removed)
    await tick(hass, 61)
    assert pc.count("POST", "/subscribe") == 2
    assert pc.subscription["webhook_id"] == entry.data["webhook_id"]
    pc.subscription = {**pc.subscription, "webhook_id": "f" * 64}  # another Home Assistant took over: "push" differs
    await tick(hass, 122)
    assert pc.subscription["webhook_id"] == entry.data["webhook_id"]


async def test_home_assistant_with_https_is_polled_only(hass, pc):
    await async_setup_component(hass, "http", {})  # sets hass.config.api itself (the server is not started in tests)
    hass.config.api = ApiConfig("127.0.0.1", "127.0.0.1", 8443, True)
    await add_pc(hass, pc)
    await tick(hass, 61)
    assert pc.count("POST", "/subscribe") == 0 and pc.subscription is None
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"


async def test_old_host_stays_quiet(hass, pc, caplog):
    caplog.set_level(logging.DEBUG)
    pc.subscribe_status = 404  # answers /status with "push" but does not know /subscribe
    await add_pc(hass, pc)
    caplog.clear()
    assert pc.count("POST", "/subscribe") == 1
    await tick(hass, 61)
    await tick(hass, 122)
    assert pc.count("POST", "/subscribe") == 1  # not asked at every poll
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING], caplog.text
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    # when the PC was away it may have been updated: ask again
    await pc.stop()
    await tick(hass, 183)
    await pc.start()
    await tick(hass, 16 + 183)
    assert pc.count("POST", "/subscribe") == 2


async def test_host_without_push_field_is_never_asked(hass, pc):
    pc.send_push = False
    await add_pc(hass, pc)
    await tick(hass, 61)
    assert pc.count("POST", "/subscribe") == 0


@pytest.mark.parametrize("status", [400, 500])
async def test_subscribe_error_never_fails_a_poll(hass, pc, status, caplog):
    pc.subscribe_status = status
    await add_pc(hass, pc)
    caplog.clear()
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    pc.status["plugins"]["unlock"]["locked"] = False
    await tick(hass, 61)
    assert state(hass, "binary_sensor", pc, "unlock_locked") == "off"  # the poll succeeded
    assert pc.count("POST", "/subscribe") == 2  # tried again with the next poll
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING], caplog.text
    pc.subscribe_status = 200
    await tick(hass, 122)
    assert pc.subscription is not None


async def test_legacy_entry_gets_a_webhook_id_once(hass, pc):
    entry = await add_pc(hass, pc)
    await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(entry, data={k: v for k, v in entry.data.items() if k != "webhook_id"})
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    first = entry.data["webhook_id"]
    assert re.fullmatch("[0-9a-f]{64}", first)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.data["webhook_id"] == first  # survives a reload


async def test_two_pcs_have_their_own_webhooks(hass, hass_client_no_auth, pc, pc2):
    e1 = await add_pc(hass, pc)
    e2 = await add_pc(hass, pc2)
    assert e1.data["webhook_id"] != e2.data["webhook_id"]
    assert pc.subscription["webhook_id"] == e1.data["webhook_id"] and pc2.subscription["webhook_id"] == e2.data["webhook_id"]
    assert await report(hass_client_no_auth, e1, {"event": "suspend"}) == 200
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert state(hass, "binary_sensor", pc2, "connectivity") == "on"
    n = pc2.count("GET", "/status")
    await tick(hass, 61)
    assert pc2.count("GET", "/status") == n + 1 and interval(e2) is not None
    assert interval(e1).total_seconds() == 600


# ---- Events
async def test_changed_polls_at_once(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    pc.status["plugins"]["unlock"]["locked"] = False
    n = pc.count("GET", "/status")
    assert await report(hass_client_no_auth, entry, {"event": "changed", "locked": True}) == 200
    await hass.async_block_till_done(wait_background_tasks=True)
    assert pc.count("GET", "/status") == n + 1
    assert state(hass, "binary_sensor", pc, "unlock_locked") == "off"  # taken from /status, never from the report


async def test_suspend_shows_offline_and_stops_polling_until_the_pc_reports(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    assert await report(hass_client_no_auth, entry, {"event": "suspend"}) == 200
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert state(hass, "button", pc, "unlock_unlock") == "unavailable"
    n = pc.count("GET", "/status")
    await tick(hass, 61)
    await tick(hass, 122)
    await tick(hass, 500)
    assert pc.count("GET", "/status") == n  # not asked until the fallback
    assert interval(entry).total_seconds() == 600
    assert await report(hass_client_no_auth, entry, {"event": "changed"}) == 200  # the PC woke up
    await hass.async_block_till_done(wait_background_tasks=True)
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    assert interval(entry) is not None
    await tick(hass, 61)
    assert pc.count("GET", "/status") == n + 2  # polling runs again


async def test_suspend_fallback_polls_every_10_minutes_and_a_failure_keeps_it(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    await report(hass_client_no_auth, entry, {"event": "suspend"})
    n = pc.count("GET", "/status")
    await pc.stop()
    await tick(hass, 601)  # no answer: still offline, still 10 minutes
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert interval(entry).total_seconds() == 600
    await pc.start()
    await tick(hass, 1202)
    assert pc.count("GET", "/status") >= n + 1
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"  # an answer sets everything back to normal
    assert interval(entry).total_seconds() == 60


@pytest.mark.parametrize("code", [500, 404, 429])
async def test_changed_answered_with_an_error_keeps_polling(hass, hass_client_no_auth, pc, code):
    entry = await add_pc(hass, pc)
    await report(hass_client_no_auth, entry, {"event": "suspend"})
    pc.status_code = code
    await report(hass_client_no_auth, entry, {"event": "changed"})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert interval(entry).total_seconds() == 15  # not stopped
    n = pc.count("GET", "/status")
    await tick(hass, 16)
    assert pc.count("GET", "/status") == n + 1
    pc.status_code = 200
    await tick(hass, 32)
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    assert interval(entry).total_seconds() == 60


async def test_many_reports_at_once_cause_two_polls_at_most(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    pc.gate = asyncio.Event()
    n = pc.count("GET", "/status")
    for _ in range(30):
        entry.runtime_data.async_event("changed")
    for _ in range(100):
        if pc.count("GET", "/status") > n:
            break
        await asyncio.sleep(0.01)
    pc.gate.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert pc.count("GET", "/status") == n + 2
    entry.runtime_data.async_event("changed")  # the follow-up report of the PC after 2 s still polls
    await hass.async_block_till_done(wait_background_tasks=True)
    assert pc.count("GET", "/status") == n + 3


async def test_changed_while_the_pc_is_not_there_yet_polls_every_15_s(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    await report(hass_client_no_auth, entry, {"event": "suspend"})
    await pc.stop()  # woke up, the network is not there yet
    await report(hass_client_no_auth, entry, {"event": "changed"})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert interval(entry).total_seconds() == 15  # does not stay silent
    await pc.start()
    await tick(hass, 16)
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"


async def test_update_entity_wakes_polling_without_wol(hass, hass_client_no_auth, pc):
    await async_setup_component(hass, "homeassistant", {})
    entry = await add_pc(hass, pc)
    await report(hass_client_no_auth, entry, {"event": "suspend"})
    entity = eid(hass, "binary_sensor", pc, "connectivity")
    await pc.stop()
    await hass.services.async_call("homeassistant", "update_entity", {"entity_id": entity}, blocking=True)
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert interval(entry).total_seconds() == 600  # no answer: stays on the fallback
    await pc.start()
    await hass.services.async_call("homeassistant", "update_entity", {"entity_id": entity}, blocking=True)
    await tick(hass, 11)  # Home Assistant's own cooldown between two refresh requests is 10 s
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    assert interval(entry) is not None  # an answer switches polling on again


async def test_suspend_cancels_the_polls_after_an_action(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    await select_plan(hass, pc, "Energiesparen")  # schedules polls after 2, 5, 10, 20 and 30 s
    await report(hass_client_no_auth, entry, {"event": "suspend"})
    n = pc.count("GET", "/status")
    await tick(hass, 31)
    assert pc.count("GET", "/status") == n


async def test_suspend_wins_against_a_poll_that_is_running(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    pc.gate = asyncio.Event()
    n = pc.count("GET", "/status")
    task = hass.async_create_task(entry.runtime_data.async_refresh())
    for _ in range(100):  # the request is on its way and waits at the PC
        if pc.count("GET", "/status") > n:
            break
        await asyncio.sleep(0.01)
    assert pc.count("GET", "/status") == n + 1
    await report(hass_client_no_auth, entry, {"event": "suspend"})
    pc.gate.set()  # the old answer arrives afterwards
    await task
    await hass.async_block_till_done()
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert interval(entry).total_seconds() == 600  # polling did not come back
    await tick(hass, 61)
    assert pc.count("GET", "/status") == n + 1


async def test_shutdown_shows_offline_and_polls_every_15_s(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    await report(hass_client_no_auth, entry, {"event": "shutdown"})
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert interval(entry).total_seconds() == 15
    n = pc.count("GET", "/status")
    await tick(hass, 16)
    assert pc.count("GET", "/status") == n + 1  # still asked


async def test_shutdown_wins_against_a_poll_that_is_running(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    pc.gate = asyncio.Event()
    n = pc.count("GET", "/status")
    task = hass.async_create_task(entry.runtime_data.async_refresh())
    for _ in range(100):
        if pc.count("GET", "/status") > n:
            break
        await asyncio.sleep(0.01)
    await report(hass_client_no_auth, entry, {"event": "shutdown"})
    pc.gate.set()
    await task
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"


@pytest.mark.parametrize(
    "raw",
    [b"not json", b"[]", b"[\"changed\"]", b"{}", b'{"event": "x"}', b'{"event": 5}', b'{"event": ["changed"]}', b'{"event": null}',
     b'{"event": "changed"' + b" " * 2000 + b"}", b"\xff\xfe"],
)
async def test_webhook_ignores_garbage_and_answers_200(hass, hass_client_no_auth, pc, raw):
    entry = await add_pc(hass, pc)
    n = pc.count("GET", "/status")
    assert await report(hass_client_no_auth, entry, raw=raw) == 200
    await hass.async_block_till_done(wait_background_tasks=True)
    assert pc.count("GET", "/status") == n
    assert state(hass, "binary_sensor", pc, "connectivity") == "on" and interval(entry) is not None


async def test_webhook_takes_post_only(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    assert await report(hass_client_no_auth, entry, method="get") == 405


async def test_webhook_survives_a_reload_and_is_removed_on_unload(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    webhook_id = entry.data["webhook_id"]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.data["webhook_id"] == webhook_id
    assert pc.count("POST", "/subscribe") == 2  # once more per setup (the port of Home Assistant may have changed), not at every poll
    await report(hass_client_no_auth, entry, {"event": "suspend"})
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"  # the new coordinator reacts
    await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    n = pc.count("GET", "/status")
    await report(hass_client_no_auth, entry, {"event": "changed"})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert pc.count("GET", "/status") == n  # unregistered: nobody reacts


# ---- Other paths
async def test_setup_and_restart_poll_normally(hass, hass_client_no_auth, pc):
    entry = await add_pc(hass, pc)
    await report(hass_client_no_auth, entry, {"event": "suspend"})
    await hass.config_entries.async_reload(entry.entry_id)  # Home Assistant restart: the pause is forgotten
    await hass.async_block_till_done()
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    n = pc.count("GET", "/status")
    await tick(hass, 61)
    assert pc.count("GET", "/status") == n + 1


async def test_dhcp_with_a_new_address_restarts_polling(hass, hass_client_no_auth, pc):
    await pc.stop()
    await pc.start(host="127.0.0.2")
    entry = await add_pc(hass, pc, host="127.0.0.2")
    await report(hass_client_no_auth, entry, {"event": "suspend"})
    await pc.stop()
    await pc.start(host="127.0.0.1")  # woke up with a new address
    await dhcp_known(hass, "127.0.0.1")
    assert entry.data["host"] == "127.0.0.1"
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    n = pc.count("GET", "/status")
    await tick(hass, 61)
    assert pc.count("GET", "/status") == n + 1
