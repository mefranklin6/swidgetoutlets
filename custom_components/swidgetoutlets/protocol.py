"""Typed local outlet protocol based on Swidget's API and device observations."""

import asyncio
import re
from collections.abc import AsyncGenerator, Mapping
from dataclasses import dataclass, field
from ipaddress import IPv6Address
from math import isfinite
from types import MappingProxyType
from typing import Any

from aiohttp import (
    ClientError,
    ClientResponseError,
    ClientSession,
    ClientWebSocketResponse,
    ContentTypeError,
    WSMessage,
    WSMsgType,
)
from yarl import URL

type Document = dict[str, Any]
TIMEOUT = 10


class OutletError(Exception):
    """A safe-to-display local API failure."""


class AuthenticationFailed(OutletError):
    """The device rejected its access key."""


class ConnectionFailed(OutletError):
    """A bounded network operation did not succeed."""


class InvalidDocument(OutletError):
    """A response does not match the supported protocol."""


class UnsupportedOutlet(OutletError):
    """The connected host is outside this integration's scope."""


def address(value: str) -> str:
    """Validate a bare DNS name or IP without accepting a URL or port."""
    value = value.strip()
    if ":" in value:
        IPv6Address(value)
    elif not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?", value):
        raise ValueError("Enter an IP address or hostname")
    return value


def _object(value: Any) -> Document:
    """Require an object at a structural protocol boundary."""
    if not isinstance(value, dict):
        raise InvalidDocument("Expected an API object")
    return value


def _text(value: Any) -> str:
    """Require nonempty metadata without converting arbitrary objects to text."""
    if not isinstance(value, str) or not value.strip():
        raise InvalidDocument("Missing device metadata")
    return value


def _number(value: Any) -> float | None:
    """Preserve zero while rejecting booleans, strings, NaN, and infinity."""
    return (
        float(value)
        if isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
        else None
    )


@dataclass(frozen=True, slots=True)
class Channel:
    """Capabilities of one physical receptacle, taken from summary metadata."""

    key: str
    switches: bool
    meters: bool


@dataclass(frozen=True, slots=True)
class Identity:
    """Stable device identity and its independently advertised channels."""

    mac: str
    model: str
    firmware: str
    kind: str
    channels: tuple[Channel, ...]

    @classmethod
    def decode(cls, payload: Document) -> Identity:
        """Interpret the documented host summary without importing insert features."""
        host = _object(payload.get("host"))
        kind = _text(host.get("type"))
        if kind not in {"outlet", "outlet_20a"}:
            raise UnsupportedOutlet("This host is not a Swidget outlet")
        mac = _text(payload.get("mac")).translate(str.maketrans("", "", ":-")).lower()
        if re.fullmatch(r"[0-9a-f]{12}", mac) is None:
            raise InvalidDocument("Invalid outlet identity")
        descriptors = host.get("components")
        if not isinstance(descriptors, list) or not descriptors:
            raise InvalidDocument("Missing outlet channels")
        channels: dict[str, Channel] = {}
        for descriptor in descriptors:
            component = _object(descriptor)
            key = _text(component.get("id"))
            functions = component.get("functions")
            if (
                key in channels
                or not isinstance(functions, list)
                or any(not isinstance(item, str) for item in functions)
            ):
                raise InvalidDocument("Invalid channel capabilities")
            channels[key] = Channel(key, "toggle" in functions, "power" in functions)
        return cls(
            mac,
            _text(payload.get("model")),
            _text(payload.get("version")),
            kind,
            tuple(channels.values()),
        )


@dataclass(frozen=True, slots=True)
class Reading:
    """Reported channel values; missing values remain unknown."""

    enabled: bool | None = None
    watts: float | None = None

    def updated(self, patch: Document) -> Reading:
        """Apply only function values present in this channel update."""
        enabled, watts = self.enabled, self.watts
        if "toggle" in patch:
            toggle = _object(patch["toggle"])
            if "state" in toggle:
                state = toggle["state"]
                enabled = state == "on" if state in ("on", "off") else None
        if "power" in patch:
            power = _object(patch["power"])
            if "current" in power:
                watts = _number(power["current"])
        return Reading(enabled, watts)


@dataclass(frozen=True, slots=True)
class Snapshot:
    """An immutable view that entities can read without network activity."""

    channels: Mapping[str, Reading] = field(
        default_factory=lambda: MappingProxyType({})
    )
    signal: float | None = None

    def updated(self, identity: Identity, payload: Document) -> Snapshot:
        """Reduce a partial device message without losing unmentioned values."""
        if not any(section in payload for section in ("host", "connection", "insert")):
            raise InvalidDocument("Missing state data")
        host = _object(payload.get("host", {}))
        components = _object(host.get("components", {}))
        connection = _object(payload.get("connection", {}))
        values = {}
        for channel in identity.channels:
            prior = self.channels.get(channel.key, Reading())
            values[channel.key] = prior.updated(
                _object(components.get(channel.key, {}))
            )
        signal = _number(connection["rssi"]) if "rssi" in connection else self.signal
        return Snapshot(MappingProxyType(values), signal)


async def _frame(socket: ClientWebSocketResponse) -> WSMessage:
    """Probe an idle connection without leaving aiohttp heartbeat timers behind."""
    try:
        async with asyncio.timeout(30):
            return await socket.receive()
    except TimeoutError:
        async with asyncio.timeout(TIMEOUT):
            await socket.ping()
            return await socket.receive()


class LocalOutlet:
    """Own protocol state while the caller owns the HTTP session and listener task."""

    def __init__(self, session: ClientSession, host: str, key: str) -> None:
        """Prepare an outlet connection without starting I/O or background work."""
        self._session = session
        self._host = address(host)
        self._key = key
        self.identity: Identity
        self.name = "Swidget outlet"
        self.snapshot = Snapshot()
        self._commands = asyncio.Lock()

    def _endpoint(self, resource: str, *, stream: bool = False) -> URL:
        """Encode host and key independently, including IPv6 and special key characters."""
        url = URL.build(
            scheme="wss" if stream else "https",
            host=self._host,
            path=f"/api/v1/{resource}",
        )
        return url.with_query({"x-secret-key": self._key}) if stream else url

    async def _exchange(
        self, resource: str, command: Document | None = None
    ) -> Document:
        """Perform a nonredirecting request and discard sensitive transport exceptions."""
        try:
            async with asyncio.timeout(TIMEOUT):
                async with self._session.request(
                    "GET" if command is None else "POST",
                    self._endpoint(resource),
                    headers={"x-secret-key": self._key},
                    json=command,
                    ssl=False,
                    allow_redirects=False,
                ) as reply:
                    if reply.status in (401, 403):
                        raise AuthenticationFailed("Access key rejected")
                    if not 200 <= reply.status < 300:
                        raise ConnectionFailed("Outlet request failed")
                    body = await reply.json()
        except ContentTypeError, ValueError, UnicodeError:
            raise InvalidDocument("Outlet did not return valid JSON") from None
        except ClientError, TimeoutError:
            raise ConnectionFailed("Outlet is unreachable") from None
        return _object(body)

    async def open(self) -> None:
        """Validate documented metadata and fetch initial state without a listener."""
        self.identity = Identity.decode(await self._exchange("summary"))
        await self.refresh()
        try:
            name = (await self._exchange("name")).get("name")
        except ConnectionFailed, InvalidDocument:
            return
        if isinstance(name, str) and name.strip():
            self.name = name.strip()

    async def refresh(self) -> Snapshot:
        """Replace the full snapshot; absent HTTP values must not retain stale readings."""
        document = await self._exchange("state")
        self.snapshot = Snapshot().updated(self.identity, document)
        return self.snapshot

    async def switch(self, channel: str, enabled: bool) -> Snapshot:
        """Send one explicit state command, then read back the reported state."""
        if not any(
            item.key == channel and item.switches for item in self.identity.channels
        ):
            raise UnsupportedOutlet("This channel cannot be switched")
        async with self._commands:
            document = await self._exchange(
                "command",
                {
                    "host": {
                        "components": {
                            channel: {"toggle": {"state": "on" if enabled else "off"}}
                        }
                    }
                },
            )
            if document.get("error"):
                raise InvalidDocument("Outlet rejected the command")
            return await self.refresh()

    async def updates(self) -> AsyncGenerator[Snapshot]:
        """Yield immutable state while owning and cleaning up a single WebSocket."""
        try:
            async with asyncio.timeout(TIMEOUT):
                socket = await self._session.ws_connect(
                    self._endpoint("sock", stream=True), ssl=False, autoping=False
                )
            async with socket:
                async with asyncio.timeout(TIMEOUT):
                    await socket.send_json({"type": "state", "request_id": "state"})
                yield await self.refresh()
                while True:
                    message = await _frame(socket)
                    if message.type in (
                        WSMsgType.CLOSE,
                        WSMsgType.CLOSED,
                        WSMsgType.CLOSING,
                    ):
                        break
                    if message.type == WSMsgType.PING:
                        async with asyncio.timeout(TIMEOUT):
                            await socket.pong(message.data)
                        continue
                    if message.type == WSMsgType.ERROR:
                        raise ConnectionFailed("Outlet stream ended")
                    if message.type != WSMsgType.TEXT:
                        continue
                    try:
                        document = _object(message.json())
                    except ValueError, UnicodeError:
                        raise InvalidDocument("Invalid stream JSON") from None
                    self.snapshot = self.snapshot.updated(self.identity, document)
                    yield self.snapshot
        except ClientResponseError as error:
            if error.status in (401, 403):
                raise AuthenticationFailed("Access key rejected") from None
            raise ConnectionFailed("Outlet stream unavailable") from None
        except ClientError, TimeoutError:
            raise ConnectionFailed("Outlet stream unavailable") from None
