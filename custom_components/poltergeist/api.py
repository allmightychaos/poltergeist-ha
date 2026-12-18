"""Client for the Poltergeist HTTP API. No Home Assistant imports."""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
from typing import Any
from urllib.parse import quote

import aiohttp

PREFIX = "PG1."
TIMEOUT = aiohttp.ClientTimeout(total=10)


class PoltergeistError(Exception):
    """Base of all errors."""


class InvalidCode(PoltergeistError):
    """The connection code is not valid."""


class CannotConnect(PoltergeistError):
    """The PC does not answer (off, firewall, wrong address)."""


class Forbidden(PoltergeistError):
    """403: wrong token or, for actions, the answer/token was rejected."""

    def __init__(self, error: str = "") -> None:
        super().__init__(error or "forbidden")
        self.error = error


class Disabled(Forbidden):
    """403 with "disabled": the add-on is switched off on the PC."""


class BadResponse(PoltergeistError):
    """403 "bad_response": the token is right but the challenge answer is not (secret changed), or the nonce expired."""


class RateLimited(PoltergeistError):
    """429."""


class NotFound(PoltergeistError):
    """404."""


class Busy(PoltergeistError):
    """The action is already running."""


class Updating(Busy):
    """409 "updating": the PC is installing a Poltergeist update and starts no actions meanwhile."""


class ApiError(PoltergeistError):
    """Anything else unexpected."""


def parse_code(code: str) -> tuple[str, str, int]:
    """Connection code "PG1.<base64url>" -> (token, secret, port)."""
    code = (code or "").strip()
    if not code.startswith(PREFIX):
        raise InvalidCode
    payload = code[len(PREFIX) :]
    try:
        data = json.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)).decode()
        )
        token, secret, port = data["t"], data["s"], data["p"]
    except (binascii.Error, ValueError, KeyError, TypeError):
        raise InvalidCode from None
    if (
        not isinstance(token, str)
        or not isinstance(secret, str)
        or not token
        or not secret
        or type(port) is not int
        or not 0 < port < 65536
    ):
        raise InvalidCode
    return token, secret, port


class Client:
    """Talks to one PC."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        token: str,
        secret: str,
        port: int,
    ) -> None:
        self._session = session
        self._token = token
        self._secret = secret
        self._base = f"http://{f'[{host}]' if ':' in host else host}:{port}"

    async def _request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Exactly one attempt, never a retry."""
        try:
            async with self._session.request(
                method,
                self._base + path,
                headers={"X-Token": self._token},
                json=body,
                timeout=TIMEOUT,
            ) as resp:
                status = resp.status
                try:
                    data = await resp.json(content_type=None)
                except ValueError:
                    data = None
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as err:
            raise CannotConnect(type(err).__name__) from None
        if not isinstance(data, dict):
            data = {}
        error = str(data.get("error", ""))
        if status == 403 and error == "bad_response":
            raise BadResponse
        if status == 403:
            raise (Disabled if error == "disabled" else Forbidden)(error)
        if status == 409:
            raise Updating if error == "updating" else Busy
        if status == 404:
            raise NotFound
        if status == 429:
            raise RateLimited
        if status not in (200, 202):
            raise ApiError(f"HTTP {status}")
        if data.get("status") == "busy":
            raise Busy
        return data

    async def info(self) -> dict[str, Any]:
        return await self._request("GET", "/info")

    async def status(self) -> dict[str, Any]:
        return await self._request("GET", "/status")

    async def install_update(self) -> None:
        """Ask the PC to install the update it found (Poltergeist 0.7+). Answers at once; the work goes on at the PC. NotFound: none known; Busy: action or update running."""
        await self._request("POST", "/update/install")

    async def subscribe(self, webhook_id: str, port: int) -> None:
        """Ask the PC to report to this webhook (at the address this request comes from). NotFound: old host."""
        await self._request("POST", "/subscribe", {"webhook_id": webhook_id, "port": port})

    async def action(
        self,
        addon: str,
        name: str,
        auth: str | None = None,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = dict(body or {})
        if auth == "challenge":
            nonce = (await self._request("GET", "/challenge")).get("nonce")
            if not isinstance(nonce, str):
                raise ApiError("no nonce")
            body["response"] = hashlib.sha256(
                (self._secret + nonce).encode()
            ).hexdigest()
        return await self._request(
            "POST", f"/{quote(addon, safe='')}/{quote(name, safe='')}", body or None
        )
