"""Simulated PC with the contract of Poltergeist 0.5 to 0.7 (for tests only)."""

from __future__ import annotations

import base64
import copy
import asyncio
import hashlib
import json
import re
import uuid

from aiohttp import web


def make_code(token: str, secret: str, port: int) -> str:
    raw = json.dumps({"t": token, "s": secret, "p": port}).encode()
    return "PG1." + base64.urlsafe_b64encode(raw).decode().rstrip("=")


INFO = {
    "id": "a" * 32,
    "name": "PC-ALPHA",
    "version": "0.5.0",
    "mac": ["aa:bb:cc:dd:ee:ff"],
    "addons": [
        {
            "name": "unlock",
            "title": "Entsperren",
            "title_en": "Unlock",
            "enabled": True,
            "actions": [{"name": "unlock", "title": "Entsperren", "title_en": "Unlock", "icon": "mdi:lock-open-variant", "auth": "challenge"}],
            "sensors": [{"key": "locked", "title": "Gesperrt", "title_en": "Locked", "icon": "mdi:lock"}],
        },
        {
            "name": "powerplan",
            "title": "Energieplan",
            "title_en": "Power plan",
            "enabled": True,
            "actions": [{"name": "set", "title": "Setzen", "title_en": "Set"}],
            "selects": [
                {"title": "Energieplan", "title_en": "Power plan", "icon": "mdi:speedometer", "action": "set", "arg": "plan", "options": "plans", "value": "active"}
            ],
        },
        {
            "name": "gw2",
            "title": "Guild Wars 2",
            "enabled": False,
            "actions": [{"name": "start", "title": "Spiel starten", "title_en": "Start game"}],
        },
    ],
}
STATUS = {
    "plugins": {
        "unlock": {"enabled": True, "locked": True},
        "powerplan": {
            "enabled": True,
            "active": "high",
            "plans": [{"id": "high", "name": "Höchstleistung"}, {"id": "saver", "name": "Energiesparen"}],
        },
        "gw2": {"enabled": False},
    },
    "busy": [],
}


class FakePC:
    def __init__(self, token="tok", secret="sec", host="127.0.0.1", port=0, info=None) -> None:
        self.token, self.secret, self.host, self.port = token, secret, host, port
        self.info = copy.deepcopy(info or INFO)
        self.status = copy.deepcopy(STATUS)
        self.calls: list[tuple[str, str, dict | None]] = []
        self.nonce: str | None = None
        self.issued: list[str] = []
        self.old = False  # /info unknown (Poltergeist < 0.4)
        self.send_hash = True  # /status reports "info" (checksum of the description)
        self.rate_limited = False
        self.send_push = True  # /status reports "push" (host 0.5 or newer)
        self.subscribe_status = 200  # 404: host without /subscribe; anything else: an error
        self.subscription: dict | None = None  # the last accepted subscription, with the address it came from
        self.gate: asyncio.Event | None = None  # while set and not triggered, /status waits (a poll that is still running)
        self.busy = False
        self.updating = False  # the PC installs an update: actions answer 409 "updating"
        self.update: dict | None = None  # Poltergeist 0.7: "update" in /status
        self.install_status = 202  # answer of POST /update/install: 202, 409 (busy), 404 (nothing to install)
        self.status_code = 200  # anything else: /status answers with this error code
        self._runner: web.AppRunner | None = None

    async def start(self, host: str | None = None) -> None:
        self.host = host or self.host
        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", self._handle)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, self.host, self.port)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        if self._runner:
            await self._runner.cleanup()
            self._runner = None

    def info_hash(self) -> str:
        """Like the host: over the add-on description without "enabled", plus the version."""
        addons = [{k: v for k, v in a.items() if k != "enabled"} for a in self.info["addons"]]
        return hashlib.sha256((self.info["version"] + json.dumps(addons)).encode()).hexdigest()[:16]

    def count(self, method: str, path: str) -> int:
        return sum(1 for m, p, _ in self.calls if (m, p) == (method, path))

    async def _handle(self, request: web.Request) -> web.Response:
        body = await request.json() if request.can_read_body else None
        self.calls.append((request.method, request.path, body))
        if request.headers.get("X-Token") != self.token:
            return web.json_response({"error": "forbidden"}, status=403)
        path, method = request.path, request.method
        if (method, path) == ("GET", "/info"):
            if self.old:
                return web.json_response({"error": "not found"}, status=404)
            return web.json_response({**self.info, "update": self.update} if self.update is not None else self.info)
        if (method, path) == ("GET", "/status"):
            if self.gate:
                await self.gate.wait()
            if self.status_code != 200:
                return web.json_response({"error": "x"}, status=self.status_code)
            body = {**self.status, "info": self.info_hash()} if self.send_hash else dict(self.status)
            if self.send_push and not self.old:
                body["push"] = hashlib.sha256(self.subscription["webhook_id"].encode()).hexdigest()[:16] if self.subscription else ""
            if self.update is not None and not self.old:
                body["update"] = self.update
            return web.json_response(body)
        if (method, path) == ("POST", "/update/install"):
            if self.old or self.update is None:
                return web.json_response({"error": "not found"}, status=404)
            if self.install_status != 202:
                return web.json_response({"error": {404: "no_update", 409: "busy", 429: "rate_limited"}.get(self.install_status, "x")}, status=self.install_status)
            return web.json_response({"status": "started"}, status=202)
        if (method, path) == ("POST", "/subscribe"):
            if self.old or self.subscribe_status == 404:
                return web.json_response({"error": "not found"}, status=404)
            valid = (
                isinstance(body, dict)
                and re.fullmatch("[0-9a-f]{64}", str(body.get("webhook_id")))
                and type(body.get("port")) is int
                and 0 < body["port"] < 65536
            )
            if not valid:
                return web.json_response({"error": "bad_request"}, status=400)
            if self.subscribe_status != 200:
                return web.json_response({"error": "x"}, status=self.subscribe_status)
            self.subscription = {**body, "ip": request.remote}  # the address is the one of the request, never from the body
            return web.json_response({"status": "subscribed"})
        if (method, path) == ("GET", "/challenge"):
            self.nonce = uuid.uuid4().hex
            self.issued.append(self.nonce)
            return web.json_response({"nonce": self.nonce})
        parts = path.strip("/").split("/")
        if method != "POST" or len(parts) != 2:
            return web.json_response({"error": "not found"}, status=404)
        addon = next((a for a in self.info["addons"] if a["name"] == parts[0]), None)
        action = next((a for a in (addon or {}).get("actions", []) if a["name"] == parts[1]), None)
        if not action:
            return web.json_response({"error": "not found"}, status=404)
        if not self.status["plugins"].get(parts[0], {}).get("enabled"):
            return web.json_response({"error": "disabled"}, status=403)
        if self.rate_limited:
            return web.json_response({"error": "rate_limited"}, status=429)
        if action.get("auth") == "challenge":
            nonce, self.nonce = self.nonce, None
            expected = hashlib.sha256((self.secret + (nonce or "")).encode()).hexdigest()
            if not nonce or (body or {}).get("response") != expected:
                return web.json_response({"error": "bad_response"}, status=403)
        if self.updating:
            return web.json_response({"error": "updating"}, status=409)
        if self.busy:
            return web.json_response({"status": "busy"})
        if (parts[0], parts[1]) == ("powerplan", "set"):
            self.status["plugins"]["powerplan"]["active"] = body["plan"]
        return web.json_response({"status": "ok"}, status=202)
