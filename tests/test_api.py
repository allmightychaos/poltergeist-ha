"""api.py against the simulated PC; without Home Assistant."""

import ast
import base64
import hashlib
from pathlib import Path

import aiohttp
import pytest

from custom_components.poltergeist import api
from custom_components.poltergeist.api import Client, parse_code

from .fake_pc import FakePC, make_code


def test_api_has_no_homeassistant_imports():
    tree = ast.parse(Path(api.__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
        assert not any(n.split(".")[0] == "homeassistant" for n in names)


def test_parse_code_valid():
    assert parse_code(make_code("tok", "sec", 8766)) == ("tok", "sec", 8766)
    assert parse_code("  " + make_code("tok", "sec", 8766) + "\n") == ("tok", "sec", 8766)


def _b64(text: str) -> str:
    return "PG1." + base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


@pytest.mark.parametrize(
    "code",
    [
        "",
        None,
        "garbage",
        "PG1.",
        "PG1.!!!not-base64!!!",
        "PG2." + make_code("t", "s", 1)[4:],
        "PG1.AAAA",
        _b64("not json"),
        _b64("[1,2,3]"),
        _b64('{"t":"a","s":"b"}'),
        _b64('{"t":"","s":"b","p":1}'),
        _b64('{"t":"a","s":"","p":1}'),
        _b64('{"t":1,"s":"b","p":1}'),
        _b64('{"t":"a","s":"b","p":"8766"}'),
        _b64('{"t":"a","s":"b","p":true}'),
        _b64('{"t":"a","s":"b","p":0}'),
        _b64('{"t":"a","s":"b","p":70000}'),
    ],
)
def test_parse_code_garbage(code):
    with pytest.raises(api.InvalidCode):
        parse_code(code)


@pytest.fixture
async def pc():
    pc = FakePC()
    await pc.start()
    yield pc
    await pc.stop()


@pytest.fixture
async def client(pc):
    async with aiohttp.ClientSession() as session:
        yield Client(session, pc.host, "tok", "sec", pc.port)


async def test_info_and_status(client):
    assert (await client.info())["id"] == "a" * 32
    assert (await client.status())["plugins"]["unlock"]["locked"] is True


async def test_challenge_computed_and_sent_once(pc, client):
    await client.action("unlock", "unlock", "challenge")
    assert pc.count("GET", "/challenge") == 1
    posts = [c for c in pc.calls if c[0] == "POST"]
    assert len(posts) == 1
    assert posts[0][1] == "/unlock/unlock"
    assert posts[0][2] == {"response": hashlib.sha256(("sec" + pc.issued[-1]).encode()).hexdigest()}


async def test_wrong_secret_is_not_retried(pc):
    async with aiohttp.ClientSession() as session:
        bad = Client(session, pc.host, "tok", "wrong", pc.port)
        with pytest.raises(api.BadResponse):
            await bad.action("unlock", "unlock", "challenge")
    assert pc.count("GET", "/challenge") == 1
    assert pc.count("POST", "/unlock/unlock") == 1


async def test_body_is_sent(pc, client):
    await client.action("powerplan", "set", None, {"plan": "saver"})
    assert pc.calls[-1] == ("POST", "/powerplan/set", {"plan": "saver"})


async def test_errors(pc, client):
    with pytest.raises(api.Disabled):
        await client.action("gw2", "start")
    pc.rate_limited = True
    with pytest.raises(api.RateLimited):
        await client.action("powerplan", "set", None, {"plan": "saver"})
    pc.rate_limited = False
    pc.busy = True
    with pytest.raises(api.Busy):
        await client.action("powerplan", "set", None, {"plan": "saver"})
    pc.busy, pc.updating = False, True
    with pytest.raises(api.Updating):  # still a Busy for old callers
        await client.action("powerplan", "set", None, {"plan": "saver"})
    pc.updating = False
    with pytest.raises(api.NotFound):
        await client.action("nope", "x")
    pc.old = True
    with pytest.raises(api.NotFound):
        await client.info()


async def test_wrong_token_and_unreachable(pc):
    async with aiohttp.ClientSession() as session:
        with pytest.raises(api.Forbidden):
            await Client(session, pc.host, "bad", "sec", pc.port).status()
        port = pc.port
        await pc.stop()
        with pytest.raises(api.CannotConnect):
            await Client(session, pc.host, "tok", "sec", port).status()
