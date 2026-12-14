"""Optional: the real Poltergeist.exe as host (own data folder, free port, localhost only) against api.py.
Skipped if the built exe or the test dummy is missing (run core\\build-native.ps1 and core\\tests\\test_native.py once).
In host mode the exe shows no window; it is started without a console. Hidden call:
  <python> ..\\core\\tests\\unsichtbar.py -m pytest -q"""

import asyncio
import ctypes
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
from ctypes import wintypes
from pathlib import Path

import aiohttp
import pytest
import pytest_socket

from custom_components.poltergeist import api
from custom_components.poltergeist.api import Client

BUILD = Path(os.environ.get("USERPROFILE", "")) / "pcvalet-build"
EXE = BUILD / "native" / "Poltergeist.exe"
FAKE = BUILD / "work-test" / "fake.exe"  # test add-on from core/tests/fake_addon.cpp
MANIFEST = {
    "title": "Attrappe", "title_en": "Dummy",
    "exe": "fake.exe",
    "defaults": {"enabled": True, "farbe": "rot"},
    "actions": {"echo": {"auth": "challenge", "title": "Echo", "title_en": "Echo", "icon": "mdi:bell"}, "intern": {"hidden": True}},
}

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or not EXE.exists() or not FAKE.exists(), reason="Poltergeist.exe or fake.exe not built"
)


class Counters(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in ("peak", "ws", "a", "b", "c", "d", "e", "f")]


def working_set_mb(proc: subprocess.Popen) -> float:
    c = Counters()
    c.cb = ctypes.sizeof(c)
    psapi = ctypes.WinDLL("psapi")
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    assert psapi.GetProcessMemoryInfo(int(proc._handle), ctypes.byref(c), c.cb)
    return c.ws / 1048576


async def wait_for_host(client: Client) -> None:
    for _ in range(50):
        try:
            await client.status()
            return
        except api.CannotConnect:
            await asyncio.sleep(0.1)
    pytest.fail("Host does not answer")


async def test_real_host(capsys):
    pytest_socket.socket_allow_hosts(["127.0.0.1", "::1"], allow_unix_socket=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    data = Path(tempfile.mkdtemp())
    addon = EXE.parent / "addons" / "e2efake"
    addon.mkdir(parents=True)
    (addon / "addon.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    shutil.copy(FAKE, addon)
    (data / "config.json").write_text(json.dumps({"host": "127.0.0.1", "port": port, "token": "tok", "secret": "sec"}), encoding="utf-8")
    proc = subprocess.Popen([str(EXE), "--host", "--data", str(data)], creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        async with aiohttp.ClientSession() as session:
            client = Client(session, "localhost", "tok", "sec", port)
            await wait_for_host(client)

            info = await client.info()
            assert re.fullmatch("[0-9a-f]{32}", info["id"]) and info["version"] == "0.5.0"
            assert info["name"] == os.environ["COMPUTERNAME"]
            assert all(re.fullmatch("([0-9a-f]{2}:){5}[0-9a-f]{2}", m) for m in info["mac"])
            assert info["addons"] == [
                {
                    "name": "e2efake",
                    "title": "Attrappe", "title_en": "Dummy",
                    "enabled": True,
                    "actions": [{"name": "echo", "title": "Echo", "title_en": "Echo", "icon": "mdi:bell", "auth": "challenge"}],
                }
            ]
            status = await client.status()
            assert status["plugins"]["e2efake"] == {"enabled": True} and re.fullmatch("[0-9a-f]{16}", status["info"])

            before = working_set_mb(proc)
            for _ in range(20):
                await client.info()
                await client.status()
            after = working_set_mb(proc)
            with capsys.disabled():
                print(f"\nHost memory (working set): before {before:.1f} MB, after 20x /info and /status {after:.1f} MB, MAC: {info['mac']}")
            assert after - before < 10

            reply = await client.action("e2efake", "echo", "challenge", {"x": "hallo"})
            assert (reply["set"], reply["arg"]) == ("rot", "hallo")
            with pytest.raises(api.BadResponse):
                await Client(session, "localhost", "tok", "falsch", port).action("e2efake", "echo", "challenge")
            with pytest.raises(api.Forbidden) as err:
                await Client(session, "localhost", "falsch", "sec", port).info()
            assert not isinstance(err.value, api.BadResponse)
            with pytest.raises(api.NotFound):
                await client.action("e2efake", "gibtsnicht")
    finally:
        proc.kill()
        proc.wait()
        shutil.rmtree(addon, ignore_errors=True)
        shutil.rmtree(data, ignore_errors=True)


async def test_real_host_subscribe_and_report():
    """/subscribe against the real exe, then a host restart must report "changed" to a webhook (a small server stands in for Home Assistant)."""
    import hashlib

    from aiohttp import web

    pytest_socket.socket_allow_hosts(["127.0.0.1", "::1"], allow_unix_socket=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        target = s.getsockname()[1]
    data = Path(tempfile.mkdtemp())
    (data / "config.json").write_text(json.dumps({"host": "127.0.0.1", "port": port, "token": "tok", "secret": "sec"}), encoding="utf-8")
    received: list[tuple[str, dict]] = []

    async def hook(request: web.Request) -> web.Response:
        received.append((request.path, await request.json()))
        return web.json_response({})

    app = web.Application()
    app.router.add_post("/api/webhook/{id}", hook)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "localhost", target).start()  # all addresses of "localhost", whichever one the host sees
    webhook_id = "ab" * 32
    procs = []
    try:
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(family=socket.AF_INET)) as session:  # one address: "push" belongs to the address of the request
            client = Client(session, "localhost", "tok", "sec", port)
            for restart in range(2):
                procs.append(subprocess.Popen([str(EXE), "--host", "--data", str(data)], creationflags=subprocess.CREATE_NO_WINDOW))
                await wait_for_host(client)
                if not restart:
                    assert (await client.status())["push"] == ""
                    await client.subscribe(webhook_id, target)
                    await client.subscribe(webhook_id, target)  # same again: fine
                assert (await client.status())["push"] == hashlib.sha256(webhook_id.encode()).hexdigest()[:16]
                if restart:
                    for _ in range(50):
                        if received:
                            break
                        await asyncio.sleep(0.1)
                    break
                procs[-1].kill()
                procs[-1].wait()
            assert received == [(f"/api/webhook/{webhook_id}", {"event": "changed"})], ((data / "webhook.json").read_text(), (data / "poltergeist.log").read_text(encoding="utf-8"))
            with pytest.raises(api.ApiError):  # 400: invalid fields
                await client.subscribe("zz", target)
    finally:
        for p in procs:
            p.kill()
            p.wait()
        await runner.cleanup()
        shutil.rmtree(data, ignore_errors=True)
