"""Verify HTTP and WebSocket behavior against a local synthetic outlet server."""

import asyncio
from contextlib import aclosing
from copy import deepcopy
from unittest.mock import patch

import pytest
from aiohttp import ClientSession, web

from custom_components.swidgetoutlets.protocol import (
    AuthenticationFailed,
    ConnectionFailed,
    InvalidDocument,
    LocalOutlet,
)

from .conftest import STATE, SUMMARY


async def test_complete_local_roundtrip(aiohttp_server, socket_enabled):
    state = deepcopy(STATE)
    commands = []
    disconnected = asyncio.Event()

    async def http(request):
        assert request.headers["x-secret-key"] == "test+/&key"
        if request.path.endswith("summary"):
            return web.json_response(SUMMARY)
        if request.path.endswith("name"):
            return web.json_response({"name": "Synthetic outlet"})
        if request.method == "POST":
            body = await request.json()
            commands.append(body)
            state["host"]["components"]["0"]["toggle"].update(
                body["host"]["components"]["0"]["toggle"]
            )
        return web.json_response(state)

    async def stream(request):
        assert request.query["x-secret-key"] == "test+/&key"
        websocket = web.WebSocketResponse()
        await websocket.prepare(request)
        assert await websocket.receive_json() == {
            "type": "state",
            "request_id": "state",
        }
        await websocket.send_json({"connection": {"rssi": -45}})
        async for _message in websocket:
            pass
        disconnected.set()
        return websocket

    app = web.Application()
    app.router.add_get("/api/v1/sock", stream)
    app.router.add_route("*", "/api/v1/{resource}", http)
    server = await aiohttp_server(app)

    def endpoint(resource, *, stream=False):
        url = server.make_url(f"/api/v1/{resource}")
        return (
            url.with_scheme("ws").with_query({"x-secret-key": "test+/&key"})
            if stream
            else url
        )

    async with ClientSession() as session:
        outlet = LocalOutlet(session, "192.0.2.50", "test+/&key")
        with patch.object(outlet, "_endpoint", side_effect=endpoint):
            await outlet.open()
            assert outlet.identity.mac == "020000000123"
            assert outlet.snapshot.channels["0"].watts == 0
            assert (await outlet.switch("0", False)).channels["0"].enabled is False
            async with aclosing(outlet.updates()) as events:
                first = await anext(events)
                second = await asyncio.wait_for(anext(events), 2)
                assert first.signal == -57 and second.signal == -45
            await asyncio.wait_for(disconnected.wait(), 2)
        assert not session.closed
    assert commands == [{"host": {"components": {"0": {"toggle": {"state": "off"}}}}}]
    assert session.closed


@pytest.mark.parametrize(
    "status,body,error",
    [
        (401, {}, AuthenticationFailed),
        (403, {}, AuthenticationFailed),
        (500, {}, ConnectionFailed),
        (302, {}, ConnectionFailed),
        (200, [], InvalidDocument),
    ],
)
async def test_actual_http_failures(
    aiohttp_server, socket_enabled, status, body, error
):
    async def respond(_request):
        return web.json_response(body, status=status)

    app = web.Application()
    app.router.add_get("/state", respond)
    server = await aiohttp_server(app)
    async with ClientSession() as session:
        api = LocalOutlet(session, "192.0.2.50", "PRIVATE_KEY")
        with patch.object(
            api,
            "_endpoint",
            side_effect=lambda resource: server.make_url(f"/{resource}"),
        ):
            with pytest.raises(error) as caught:
                await api._exchange("state")
            assert "PRIVATE_KEY" not in str(caught.value)


@pytest.mark.parametrize(
    "content_type,body", [("text/plain", "not json"), ("application/json", "{invalid")]
)
async def test_invalid_wire_json(aiohttp_server, socket_enabled, content_type, body):
    async def respond(_request):
        return web.Response(text=body, content_type=content_type)

    app = web.Application()
    app.router.add_get("/state", respond)
    server = await aiohttp_server(app)
    async with ClientSession() as session:
        api = LocalOutlet(session, "192.0.2.50", "")
        with patch.object(
            api,
            "_endpoint",
            side_effect=lambda resource: server.make_url(f"/{resource}"),
        ):
            with pytest.raises(InvalidDocument):
                await api._exchange("state")
