"""Integration in a real Home Assistant (test package) against simulated PCs."""

from __future__ import annotations

import copy
from datetime import timedelta
import hashlib
import logging
from unittest.mock import patch

import pytest

from homeassistant.config_entries import SOURCE_DHCP, SOURCE_REAUTH, SOURCE_RECONFIGURE, SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.util import dt as dt_util

from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.poltergeist.const import DOMAIN

from .fake_pc import INFO, FakePC, make_code


@pytest.fixture
async def pc():
    pc = FakePC()
    await pc.start()
    yield pc
    await pc.stop()


@pytest.fixture
async def pc2():
    info = copy.deepcopy(INFO)
    info.update(id="b" * 32, name="PC-BETA", mac=["11:22:33:44:55:66"])
    pc = FakePC(token="tok2", secret="sec2", info=info)
    await pc.start()
    yield pc
    await pc.stop()


@pytest.fixture(autouse=True)
async def unload_all(hass: HomeAssistant):
    yield
    for entry in hass.config_entries.async_entries(DOMAIN):
        await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


def code_of(pc: FakePC) -> str:
    return make_code(pc.token, pc.secret, pc.port)


async def tick(hass: HomeAssistant, seconds: int) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done(wait_background_tasks=True)


async def add_pc(hass: HomeAssistant, pc: FakePC, host: str | None = None, addons: list[str] | None = None):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": host or pc.host, "code": code_of(pc)}
    )
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "addons"
    chosen = addons if addons is not None else result["data_schema"]({})["addons"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"addons": chosen})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return result["result"]


async def start_reconfigure(hass: HomeAssistant, entry):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )


def eid(hass: HomeAssistant, platform: str, pc: FakePC, suffix: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{pc.info['id']}_{suffix}")


def state(hass: HomeAssistant, platform: str, pc: FakePC, suffix: str) -> str:
    return hass.states.get(eid(hass, platform, pc, suffix)).state


async def test_add_pc_builds_entities_from_description(hass, pc):
    entry = await add_pc(hass, pc)
    assert entry.title == "PC-ALPHA"
    assert entry.unique_id == "a" * 32
    assert entry.options["addons"] == ["unlock", "powerplan"]  # only switched-on ones preselected
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    assert state(hass, "binary_sensor", pc, "unlock_locked") == "on"
    assert state(hass, "button", pc, "unlock_unlock") != "unavailable"
    assert state(hass, "select", pc, "powerplan_set_plan") == "Höchstleistung"
    assert eid(hass, "button", pc, "powerplan_set") is None  # used by the select: no button
    assert eid(hass, "button", pc, "gw2_start") is None  # not chosen
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, "a" * 32), entry.entry_id)
    assert device.name == "PC-ALPHA" and device.sw_version == "0.5.0"
    assert (dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:ff") in device.connections


async def test_duplicate_pc_is_refused(hass, pc):
    await add_pc(hass, pc)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": pc.host, "code": code_of(pc)})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "already_configured"


async def test_user_flow_errors(hass, pc):
    async def attempt(host, code):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": host, "code": code})
        assert result["type"] is FlowResultType.FORM and result["step_id"] == "user"
        return result["errors"]["base"]

    assert await attempt(pc.host, "garbage") == "invalid_code"
    assert await attempt("bad host!", code_of(pc)) == "invalid_host"
    assert await attempt(pc.host, make_code("wrong", pc.secret, pc.port)) == "invalid_auth"
    pc.old = True
    assert await attempt(pc.host, code_of(pc)) == "too_old"
    pc.old = False
    code = code_of(pc)
    await pc.stop()
    assert await attempt(pc.host, code) == "cannot_connect"


async def test_two_pcs(hass, pc, pc2):
    e1 = await add_pc(hass, pc)
    e2 = await add_pc(hass, pc2)
    assert e1.entry_id != e2.entry_id and e2.title == "PC-BETA"
    for p in (pc, pc2):
        assert state(hass, "binary_sensor", p, "connectivity") == "on"
        assert state(hass, "select", p, "powerplan_set_plan") == "Höchstleistung"
    # A click affects only its own PC
    await hass.services.async_call("select", "select_option", {"entity_id": eid(hass, "select", pc2, "powerplan_set_plan"), "option": "Energiesparen"}, blocking=True)
    await tick(hass, 3)
    assert state(hass, "select", pc2, "powerplan_set_plan") == "Energiesparen"
    assert state(hass, "select", pc, "powerplan_set_plan") == "Höchstleistung"
    assert pc.count("POST", "/powerplan/set") == 0


async def test_unlock_sends_challenge_once(hass, pc):
    await add_pc(hass, pc)
    await hass.services.async_call("button", "press", {"entity_id": eid(hass, "button", pc, "unlock_unlock")}, blocking=True)
    assert pc.count("GET", "/challenge") == 1 and pc.count("POST", "/unlock/unlock") == 1
    post = [c for c in pc.calls if c[:2] == ("POST", "/unlock/unlock")][0]
    assert post[2] == {"response": hashlib.sha256(("sec" + pc.issued[-1]).encode()).hexdigest()}
    await tick(hass, 3)


async def test_wrong_secret_is_rejected_without_retry(hass, pc):
    await add_pc(hass, pc)
    pc.secret = "changed"
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call("button", "press", {"entity_id": eid(hass, "button", pc, "unlock_unlock")}, blocking=True)
    assert err.value.translation_key == "bad_response"
    assert hass.config_entries.async_entries(DOMAIN)[0].state is ConfigEntryState.LOADED
    assert not list(hass.config_entries.flow.async_progress_by_handler(DOMAIN))  # no new sign-in
    await tick(hass, 3)
    await tick(hass, 120)  # later polls do not repeat the action either
    assert pc.count("GET", "/challenge") == 1 and pc.count("POST", "/unlock/unlock") == 1


@pytest.mark.parametrize(("flag", "key"), [("rate_limited", "rate_limited"), ("busy", "busy"), ("updating", "updating")])
async def test_action_errors(hass, pc, flag, key):
    await add_pc(hass, pc)
    setattr(pc, flag, True)
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call("select", "select_option", {"entity_id": eid(hass, "select", pc, "powerplan_set_plan"), "option": "Energiesparen"}, blocking=True)
    assert err.value.translation_key == key
    await tick(hass, 3)


async def test_disabled_addon_is_unavailable(hass, pc):
    await add_pc(hass, pc, addons=["unlock", "powerplan", "gw2"])
    assert state(hass, "button", pc, "gw2_start") == "unavailable"  # switched off on the PC
    pc.status["plugins"]["gw2"]["enabled"] = True
    await tick(hass, 61)
    assert state(hass, "button", pc, "gw2_start") != "unavailable"
    pc.status["plugins"]["gw2"]["enabled"] = False  # switched off just before the next poll
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call("button", "press", {"entity_id": eid(hass, "button", pc, "gw2_start")}, blocking=True)
    assert err.value.translation_key == "disabled"
    pc.status["plugins"]["powerplan"]["enabled"] = False
    await tick(hass, 61)
    assert state(hass, "button", pc, "gw2_start") == "unavailable"
    assert state(hass, "select", pc, "powerplan_set_plan") == "unavailable"
    assert state(hass, "binary_sensor", pc, "unlock_locked") == "on"  # indicators stay
    assert state(hass, "button", pc, "unlock_unlock") != "unavailable"


async def test_select_change(hass, pc):
    await add_pc(hass, pc)
    entity = eid(hass, "select", pc, "powerplan_set_plan")
    assert hass.states.get(entity).attributes["options"] == ["Höchstleistung", "Energiesparen"]
    await hass.services.async_call("select", "select_option", {"entity_id": entity, "option": "Energiesparen"}, blocking=True)
    assert pc.calls[-1] == ("POST", "/powerplan/set", {"plan": "saver"})
    await tick(hass, 3)  # poll about 2 s after the action
    assert state(hass, "select", pc, "powerplan_set_plan") == "Energiesparen"


async def test_sensor_follows_status(hass, pc):
    await add_pc(hass, pc)
    pc.status["plugins"]["unlock"]["locked"] = False
    await tick(hass, 61)
    assert state(hass, "binary_sensor", pc, "unlock_locked") == "off"


async def test_pc_off_and_on(hass, pc, caplog):
    caplog.set_level(logging.WARNING)
    await add_pc(hass, pc)
    caplog.clear()
    await pc.stop()
    await tick(hass, 61)
    await tick(hass, 122)
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert state(hass, "binary_sensor", pc, "unlock_locked") == "unavailable"
    assert state(hass, "button", pc, "unlock_unlock") == "unavailable"
    assert state(hass, "select", pc, "powerplan_set_plan") == "unavailable"
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING], caplog.text
    infos = pc.count("GET", "/info")
    await pc.start()
    await tick(hass, 183)
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    assert state(hass, "select", pc, "powerplan_set_plan") == "Höchstleistung"
    assert pc.count("GET", "/info") == infos  # checksum unchanged: not described again


async def test_pc_off_at_start_keeps_entities(hass, pc):
    entry = await add_pc(hass, pc)
    await hass.config_entries.async_unload(entry.entry_id)
    await pc.stop()
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    assert state(hass, "button", pc, "unlock_unlock") == "unavailable"


async def test_wrong_token_starts_reauth(hass, pc):
    entry = await add_pc(hass, pc)
    pc.token = "rotated"
    await tick(hass, 61)
    flows = [f for f in hass.config_entries.flow.async_progress() if f["context"]["source"] == SOURCE_REAUTH]
    assert len(flows) == 1
    result = await hass.config_entries.flow.async_configure(flows[0]["flow_id"], {"code": make_code("bad", "x", pc.port)})
    assert result["errors"]["base"] == "invalid_auth"
    result = await hass.config_entries.flow.async_configure(flows[0]["flow_id"], {"code": code_of(pc)})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.data["token"] == "rotated"
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    assert state(hass, "button", pc, "unlock_unlock") != "unavailable"


async def test_reconfigure_changes_ip(hass, pc):
    await pc.stop()
    await pc.start(host="127.0.0.2")
    entry = await add_pc(hass, pc, host="127.0.0.2")  # the PC listens on 127.0.0.2 at first
    await pc.stop()
    await pc.start(host="127.0.0.1")  # new address, same PC
    await tick(hass, 61)
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    result = await start_reconfigure(hass, entry)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": "127.0.0.1", "code": ""})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data["host"] == "127.0.0.1"
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_reconfigure_refuses_other_pc(hass, pc, pc2):
    entry = await add_pc(hass, pc)
    result = await start_reconfigure(hass, entry)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": pc2.host, "code": code_of(pc2)})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "unique_id_mismatch"
    assert entry.data["port"] == pc.port


async def test_dhcp_updates_known_pc_only(hass, pc):
    await pc.stop()
    await pc.start(host="127.0.0.2")
    entry = await add_pc(hass, pc, host="127.0.0.2")
    await pc.stop()
    await pc.start(host="127.0.0.1")
    unknown = DhcpServiceInfo(ip="127.0.0.9", hostname="x", macaddress="112233445566")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=unknown)
    assert result["type"] is FlowResultType.ABORT and entry.data["host"] == "127.0.0.2"
    known = DhcpServiceInfo(ip="127.0.0.1", hostname="pc-alpha", macaddress="aabbccddeeff")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=known)
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()
    assert entry.data["host"] == "127.0.0.1"
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"


@pytest.mark.parametrize("send_hash", [True, False])  # without a checksum the coordinator compares the names
async def test_addon_gone_removes_entities(hass, pc, send_hash):
    pc.send_hash = send_hash
    await add_pc(hass, pc)
    assert eid(hass, "select", pc, "powerplan_set_plan")
    pc.info["addons"] = [a for a in pc.info["addons"] if a["name"] != "powerplan"]
    del pc.status["plugins"]["powerplan"]
    await tick(hass, 61)
    assert eid(hass, "select", pc, "powerplan_set_plan") is None
    assert eid(hass, "button", pc, "unlock_unlock")
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"


async def test_options_deselect_addon(hass, pc):
    entry = await add_pc(hass, pc)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["data_schema"]({})["addons"] == ["unlock", "powerplan"]
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"addons": ["unlock"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert eid(hass, "select", pc, "powerplan_set_plan") is None
    assert eid(hass, "button", pc, "unlock_unlock")
    # add it again
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(result["flow_id"], {"addons": ["unlock", "powerplan"]})
    await hass.async_block_till_done()
    assert state(hass, "select", pc, "powerplan_set_plan") == "Höchstleistung"


async def test_pc_with_old_version_after_restart_gives_no_traceback(hass, pc, caplog):
    await add_pc(hass, pc)
    await pc.stop()
    await tick(hass, 61)
    pc.old = True  # comes back with a version without /info (and without a checksum, with other add-ons)
    pc.send_hash = False
    del pc.status["plugins"]["gw2"]
    await pc.start()
    caplog.clear()
    await tick(hass, 122)
    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1 and not errors[0].exc_info  # one line, no traceback
    assert state(hass, "binary_sensor", pc, "connectivity") != "on"


async def test_info_fetched_once_at_start_then_only_on_change(hass, pc):
    entry = await add_pc(hass, pc)
    assert pc.count("GET", "/info") == 2  # when adding and once at start
    assert entry.data["info_hash"] == pc.info_hash()
    await tick(hass, 61)
    await tick(hass, 122)
    assert pc.count("GET", "/info") == 2


async def test_changed_description_reloads_once(hass, pc):
    entry = await add_pc(hass, pc)
    assert eid(hass, "button", pc, "unlock_extra") is None
    pc.info["addons"][0]["actions"].append({"name": "extra", "title": "Extra"})
    with patch.object(hass.config_entries, "async_schedule_reload", wraps=hass.config_entries.async_schedule_reload) as reload:
        await tick(hass, 61)
        assert eid(hass, "button", pc, "unlock_extra")
        await tick(hass, 122)
        await tick(hass, 183)
        assert reload.call_count == 1  # no reload loop
    assert entry.data["info"]["addons"][0]["actions"][-1]["name"] == "extra"
    assert entry.data["info_hash"] == pc.info_hash()


async def test_changed_description_at_start_reloads_once(hass, pc):
    entry = await add_pc(hass, pc)
    await hass.config_entries.async_unload(entry.entry_id)
    pc.info["addons"][0]["actions"].append({"name": "extra", "title": "Extra"})  # updated on the PC while HA was off
    with patch.object(hass.config_entries, "async_schedule_reload", wraps=hass.config_entries.async_schedule_reload) as reload:
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        await tick(hass, 61)
        assert reload.call_count == 1
    assert eid(hass, "button", pc, "unlock_extra")


async def test_enabled_change_does_not_reload(hass, pc):
    await add_pc(hass, pc)
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        pc.info["addons"][2]["enabled"] = True
        pc.status["plugins"]["gw2"]["enabled"] = True
        await tick(hass, 61)
        assert reload.call_count == 0


async def select_plan(hass, pc, option):
    await hass.services.async_call(
        "select", "select_option", {"entity_id": eid(hass, "select", pc, "powerplan_set_plan"), "option": option}, blocking=True
    )


async def test_refresh_schedule_after_action(hass, pc):
    entry = await add_pc(hass, pc)
    n = pc.count("GET", "/status")
    await select_plan(hass, pc, "Energiesparen")
    await tick(hass, 3)
    assert pc.count("GET", "/status") == n + 1  # after 2 s
    await tick(hass, 31)
    assert pc.count("GET", "/status") == n + 5  # 5, 10, 20 and 30 s
    assert pc.count("POST", "/powerplan/set") == 1  # the action itself never again
    await select_plan(hass, pc, "Höchstleistung")  # new action: the schedule starts over
    await tick(hass, 3)
    await select_plan(hass, pc, "Energiesparen")
    await tick(hass, 31)
    assert pc.count("GET", "/status") == n + 5 + 1 + 5  # the remaining polls of the second action were dropped
    assert entry.state is ConfigEntryState.LOADED


async def test_refresh_schedule_is_cancelled_on_unload(hass, pc):
    entry = await add_pc(hass, pc)
    await select_plan(hass, pc, "Energiesparen")
    await hass.config_entries.async_unload(entry.entry_id)
    n = pc.count("GET", "/status")
    await tick(hass, 31)
    assert pc.count("GET", "/status") == n


async def test_poll_interval_online_60_offline_15(hass, pc):
    await add_pc(hass, pc)
    n = pc.count("GET", "/status")
    await tick(hass, 16)
    assert pc.count("GET", "/status") == n  # online: only once a minute
    await tick(hass, 61)
    assert pc.count("GET", "/status") == n + 1
    await pc.stop()
    await tick(hass, 122)
    assert state(hass, "binary_sensor", pc, "connectivity") == "off"
    await pc.start()
    await tick(hass, 16)  # only 15 s after the last poll
    assert state(hass, "binary_sensor", pc, "connectivity") == "on"


async def test_select_with_duplicate_names(hass, pc):
    pc.status["plugins"]["powerplan"].update(
        plans=[{"id": "g1", "name": "Ausbalanciert"}, {"id": "g2", "name": "Ausbalanciert"}, {"id": "g3", "name": "Sparen"}], active="g2"
    )
    await add_pc(hass, pc)
    entity = eid(hass, "select", pc, "powerplan_set_plan")
    assert hass.states.get(entity).attributes["options"] == ["Ausbalanciert (g1)", "Ausbalanciert (g2)", "Sparen"]
    assert hass.states.get(entity).state == "Ausbalanciert (g2)"
    await select_plan(hass, pc, "Ausbalanciert (g1)")
    assert pc.calls[-1] == ("POST", "/powerplan/set", {"plan": "g1"})
    await tick(hass, 3)
    assert hass.states.get(entity).state == "Ausbalanciert (g1)"


async def test_reauth_with_new_token_and_secret_same_id(hass, pc):
    entry = await add_pc(hass, pc)
    pc.token, pc.secret = "new-token", "new-secret"  # reinstall: same id, everything else new
    await tick(hass, 61)
    flows = [f for f in hass.config_entries.flow.async_progress() if f["context"]["source"] == SOURCE_REAUTH]
    assert len(flows) == 1
    result = await hass.config_entries.flow.async_configure(flows[0]["flow_id"], {"code": code_of(pc)})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert (entry.data["token"], entry.data["secret"]) == ("new-token", "new-secret")
    await hass.services.async_call("button", "press", {"entity_id": eid(hass, "button", pc, "unlock_unlock")}, blocking=True)
    post = [c for c in pc.calls if c[:2] == ("POST", "/unlock/unlock")][-1]
    assert post[2] == {"response": hashlib.sha256(("new-secret" + pc.issued[-1]).encode()).hexdigest()}
    await tick(hass, 3)


async def dhcp_known(hass, ip):
    known = DhcpServiceInfo(ip=ip, hostname="pc-alpha", macaddress="aabbccddeeff")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=known)
    assert result["type"] is FlowResultType.ABORT
    await hass.async_block_till_done()


async def test_dhcp_keeps_address_while_the_old_one_answers(hass, pc):
    await pc.stop()
    await pc.start(host="127.0.0.2")
    entry = await add_pc(hass, pc, host="127.0.0.2")
    twin = FakePC(token=pc.token, secret=pc.secret, host="127.0.0.1", port=pc.port)  # same id at the new address
    await twin.start()
    try:
        await dhcp_known(hass, "127.0.0.1")
        assert entry.data["host"] == "127.0.0.2"
    finally:
        await twin.stop()


async def test_dhcp_ignores_other_pc_on_the_new_address(hass, pc):
    await pc.stop()
    await pc.start(host="127.0.0.2")
    entry = await add_pc(hass, pc, host="127.0.0.2")
    await pc.stop()  # the old address no longer answers
    info = copy.deepcopy(INFO)
    info.update(id="b" * 32, name="PC-BETA")
    other = FakePC(token=pc.token, secret=pc.secret, host="127.0.0.1", port=pc.port, info=info)  # same code, other PC
    await other.start()
    try:
        await dhcp_known(hass, "127.0.0.1")
        assert entry.data["host"] == "127.0.0.2"
        assert not list(hass.config_entries.flow.async_progress_by_handler(DOMAIN))
    finally:
        await other.stop()


def friendly(hass: HomeAssistant, platform: str, pc: FakePC, suffix: str) -> str:
    return hass.states.get(eid(hass, platform, pc, suffix)).attributes["friendly_name"]


def labels(result) -> list[str]:
    selector = next(v for k, v in result["data_schema"].schema.items() if k == "addons")
    return [o["label"] for o in selector.config["options"]]


@pytest.mark.parametrize(
    ("language", "unlock", "locked", "plan"),
    [
        ("en", "Unlock", "Locked", "Power plan"),
        ("de", "Entsperren", "Gesperrt", "Energieplan"),
        ("de-AT", "Entsperren", "Gesperrt", "Energieplan"),
        ("fr", "Unlock", "Locked", "Power plan"),  # any language other than German gets title_en
    ],
)
async def test_names_follow_the_language(hass, pc, language, unlock, locked, plan):
    hass.config.language = language
    await add_pc(hass, pc)
    assert friendly(hass, "button", pc, "unlock_unlock") == f"PC-ALPHA {unlock}"
    assert friendly(hass, "binary_sensor", pc, "unlock_locked") == f"PC-ALPHA {locked}"
    assert friendly(hass, "select", pc, "powerplan_set_plan") == f"PC-ALPHA {plan}"


async def test_own_names_come_from_translations(hass, pc):
    await add_pc(hass, pc)
    assert friendly(hass, "binary_sensor", pc, "connectivity") == "PC-ALPHA Reachable"
    await hass.config_entries.async_unload(hass.config_entries.async_entries(DOMAIN)[0].entry_id)
    hass.config.language = "de"
    await hass.config_entries.async_setup(hass.config_entries.async_entries(DOMAIN)[0].entry_id)
    await hass.async_block_till_done()
    assert friendly(hass, "binary_sensor", pc, "connectivity") == "PC-ALPHA Erreichbar"


async def test_missing_title_en_falls_back_to_title_then_key(hass, pc):
    del pc.info["addons"][0]["actions"][0]["title_en"]  # old host or add-on without title_en
    del pc.info["addons"][0]["sensors"][0]["title_en"]
    del pc.info["addons"][0]["sensors"][0]["title"]  # not even a title: the key
    await add_pc(hass, pc)
    assert friendly(hass, "button", pc, "unlock_unlock") == "PC-ALPHA Entsperren"
    assert friendly(hass, "binary_sensor", pc, "unlock_locked") == "PC-ALPHA locked"


async def test_entity_ids_and_unique_ids_stay_when_the_language_changes(hass, pc):
    hass.config.language = "de"
    entry = await add_pc(hass, pc)
    entity = eid(hass, "button", pc, "unlock_unlock")
    assert entity == "button.pc_alpha_entsperren"
    await hass.config_entries.async_unload(entry.entry_id)
    hass.config.language = "en"
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert eid(hass, "button", pc, "unlock_unlock") == entity  # same entity id, same unique id
    assert friendly(hass, "button", pc, "unlock_unlock") == "PC-ALPHA Unlock"


async def test_function_list_follows_the_language(hass, pc):
    hass.config.language = "en"
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": pc.host, "code": code_of(pc)})
    assert labels(result) == ["Unlock", "Power plan", "Guild Wars 2"]
    hass.config_entries.flow.async_abort(result["flow_id"])
    hass.config.language = "de"
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": pc.host, "code": code_of(pc)})
    assert labels(result) == ["Entsperren", "Energieplan", "Guild Wars 2"]
    hass.config_entries.flow.async_abort(result["flow_id"])
    entry = await add_pc(hass, pc)
    hass.config.language = "en"
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert labels(result) == ["Unlock", "Power plan", "Guild Wars 2"]


async def test_title_en_change_reloads_once(hass, pc):
    entry = await add_pc(hass, pc)
    pc.info["addons"][0]["actions"][0]["title_en"] = "Open the lock"
    with patch.object(hass.config_entries, "async_schedule_reload", wraps=hass.config_entries.async_schedule_reload) as reload:
        await tick(hass, 61)
        await tick(hass, 122)
        assert reload.call_count == 1
    assert friendly(hass, "button", pc, "unlock_unlock") == "PC-ALPHA Open the lock"
    assert entry.data["info_hash"] == pc.info_hash()
