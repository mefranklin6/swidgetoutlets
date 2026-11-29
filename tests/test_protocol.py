"""Exercise typed parsing and protocol operations independently of Home Assistant."""

import asyncio
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp import ClientConnectionError, ClientResponseError, WSMsgType

from custom_components.swidgetoutlets.protocol import (
    AuthenticationFailed,
    ConnectionFailed,
    Identity,
    InvalidDocument,
    LocalOutlet,
    Reading,
    Snapshot,
    UnsupportedOutlet,
    address,
)

from .conftest import STATE, SUMMARY


@pytest.mark.parametrize(
    "value",
    [
        "",
        "user@host",
        "https://host",
        "host/path",
        "host:443",
        "two words",
        "-bad",
        "a?b",
        "[::1]",
    ],
)
def test_invalid_address(value):
    with pytest.raises(ValueError):
        address(value)


@pytest.mark.parametrize(
    "value", ["192.0.2.50", "outlet.local", "::1", "  outlet.local  "]
)
def test_valid_address(value):
    assert address(value) == value.strip()


@pytest.mark.parametrize(
    "changes,error",
    [
        ({"host": None}, InvalidDocument),
        ({"host": {"type": "dimmer"}}, UnsupportedOutlet),
        ({"host": {"type": "outlet", "components": []}}, InvalidDocument),
        ({"host": {"type": "outlet", "components": [None]}}, InvalidDocument),
        (
            {"host": {"type": "outlet", "components": [{"id": "", "functions": []}]}},
            InvalidDocument,
        ),
        (
            {
                "host": {
                    "type": "outlet",
                    "components": [{"id": "0", "functions": "power"}],
                }
            },
            InvalidDocument,
        ),
        (
            {"host": {"type": "outlet", "components": [{"id": "0", "functions": [3]}]}},
            InvalidDocument,
        ),
        (
            {
                "host": {
                    "type": "outlet",
                    "components": [
                        {"id": "0", "functions": []},
                        {"id": "0", "functions": []},
                    ],
                }
            },
            InvalidDocument,
        ),
        ({"mac": "bad"}, InvalidDocument),
        ({"mac": 123}, InvalidDocument),
        ({"model": ""}, InvalidDocument),
        ({"version": None}, InvalidDocument),
    ],
)
def test_invalid_identity(summary, changes, error):
    summary.update(changes)
    with pytest.raises(error):
        Identity.decode(summary)


def test_identity_capabilities_and_mac(summary):
    info = Identity.decode(summary)
    assert info.mac == "020000000123"
    assert info.kind == "outlet_20a"
    assert info.channels[0].switches and info.channels[0].meters
    assert not info.channels[1].switches and info.channels[1].meters
    summary["host"]["type"] = "outlet"
    assert Identity.decode(summary).kind == "outlet"


def test_immutable_partial_state(state):
    hardware = Identity.decode(SUMMARY)
    initial = Snapshot().updated(hardware, state)
    assert initial.channels["0"] == Reading(True, 0)
    assert initial.channels["1"].watts == 12.75
    assert initial.signal == -57
    revised = initial.updated(
        hardware, {"host": {"components": {"0": {"toggle": {"state": "off"}}}}}
    )
    assert revised.channels["0"] == Reading(False, 0)
    assert initial.channels["0"].enabled is True
    assert revised.channels["1"].watts == initial.channels["1"].watts
    assert revised.signal == initial.signal
    assert revised.updated(hardware, {"insert": {"components": {}}}) == revised
    with pytest.raises(TypeError):
        revised.channels["0"] = Reading()


@pytest.mark.parametrize("value", [None, "3", True, float("nan"), float("inf")])
def test_unknown_values(state, value):
    state["connection"]["rssi"] = value
    state["host"]["components"]["0"] = {
        "power": {"current": value},
        "toggle": {"state": value},
    }
    snapshot = Snapshot().updated(Identity.decode(SUMMARY), state)
    assert snapshot.signal is None
    assert snapshot.channels["0"] == Reading()


@pytest.mark.parametrize(
    "document",
    [
        {},
        {"host": []},
        {"host": {"components": []}},
        {"connection": None},
        {"host": {"components": {"0": None}}},
        {"host": {"components": {"0": {"toggle": None}}}},
    ],
)
def test_invalid_state_is_atomic(document):
    original = Snapshot().updated(Identity.decode(SUMMARY), STATE)
    with pytest.raises(InvalidDocument):
        original.updated(Identity.decode(SUMMARY), document)
    assert original.channels["0"].watts == 0


def test_empty_function_patch_preserves_values():
    hardware = Identity.decode(SUMMARY)
    initial = Snapshot().updated(hardware, STATE)
    assert (
        initial.updated(
            hardware, {"host": {"components": {"0": {"power": {}, "toggle": {}}}}}
        )
        == initial
    )


@pytest.fixture
async def api():
    api = LocalOutlet(MagicMock(), "192.0.2.50", "sample+/&key")

    async def exchange(resource, command=None):
        return deepcopy(
            SUMMARY
            if resource == "summary"
            else {"name": " Bench outlet "}
            if resource == "name"
            else STATE
        )

    api._exchange = AsyncMock(side_effect=exchange)
    await api.open()
    return api


async def test_open_and_full_refresh(api):
    assert api.name == "Bench outlet"
    assert api.snapshot.channels["0"].watts == 0
    api._exchange = AsyncMock(
        return_value={"host": {"components": {"0": {"toggle": {"state": "off"}}}}}
    )
    state = await api.refresh()
    assert state.channels["0"] == Reading(False, None)
    assert state.channels["1"] == Reading()


@pytest.mark.parametrize("name", [None, 10, "", "  "])
async def test_invalid_optional_name(name):
    api = LocalOutlet(MagicMock(), "192.0.2.50", "")
    api._exchange = AsyncMock(side_effect=[SUMMARY, STATE, {"name": name}])
    await api.open()
    assert api.name == "Swidget outlet"


@pytest.mark.parametrize("error", [ConnectionFailed(), InvalidDocument()])
async def test_name_endpoint_optional(error):
    api = LocalOutlet(MagicMock(), "192.0.2.50", "")
    api._exchange = AsyncMock(side_effect=[SUMMARY, STATE, error])
    await api.open()
    assert api.name == "Swidget outlet"


@pytest.mark.parametrize("enabled", [True, False])
async def test_switch_wire_format(api, enabled):
    api._exchange = AsyncMock(side_effect=[{}, STATE])
    assert await api.switch("0", enabled) == api.snapshot
    assert api._exchange.await_args_list[0].args == (
        "command",
        {
            "host": {
                "components": {"0": {"toggle": {"state": "on" if enabled else "off"}}}
            }
        },
    )


async def test_no_command_for_power_only_channel(api):
    api._exchange.reset_mock()
    with pytest.raises(UnsupportedOutlet):
        await api.switch("1", False)
    api._exchange.assert_not_called()


async def test_rejected_command_not_retried(api):
    api._exchange = AsyncMock(return_value={"error": "rejected"})
    with pytest.raises(InvalidDocument):
        await api.switch("0", True)
    api._exchange.assert_awaited_once()


def test_url_encoding(api):
    assert api._endpoint("sock", stream=True).query["x-secret-key"] == "sample+/&key"
    assert api._endpoint("state").scheme == "https"
    assert not api._endpoint("state").query


@pytest.mark.parametrize(
    "error", [ClientConnectionError("private-url"), TimeoutError("private-url")]
)
async def test_exchange_transport_error(error):
    session = MagicMock()
    session.request.side_effect = error
    with pytest.raises(ConnectionFailed, match="unreachable"):
        await LocalOutlet(session, "192.0.2.50", "")._exchange("state")


def socket(api, events):
    ws = MagicMock()
    ws.__aenter__ = AsyncMock(return_value=ws)
    ws.__aexit__ = AsyncMock(return_value=False)
    ws.receive = AsyncMock(
        side_effect=[*events, SimpleNamespace(type=WSMsgType.CLOSED)]
    )
    ws.pong = AsyncMock()
    ws.ping = AsyncMock()
    ws.send_json = AsyncMock()
    api._session.ws_connect = AsyncMock(return_value=ws)
    return ws


async def test_updates(api):
    ws = socket(
        api,
        [
            SimpleNamespace(type=WSMsgType.PONG),
            SimpleNamespace(
                type=WSMsgType.TEXT, json=lambda: {"connection": {"rssi": -44}}
            ),
        ],
    )
    values = [value async for value in api.updates()]
    assert len(values) == 2 and values[-1].signal == -44
    ws.send_json.assert_awaited_once_with({"type": "state", "request_id": "state"})
    ws.__aexit__.assert_awaited_once()


@pytest.mark.parametrize(
    "event,error",
    [
        (SimpleNamespace(type=WSMsgType.ERROR), ConnectionFailed),
        (SimpleNamespace(type=WSMsgType.TEXT, json=lambda: []), InvalidDocument),
        (SimpleNamespace(type=WSMsgType.TEXT, json=lambda: {}), InvalidDocument),
    ],
)
async def test_invalid_stream_events(api, event, error):
    ws = socket(api, [event])
    with pytest.raises(error):
        async for _value in api.updates():
            pass
    ws.__aexit__.assert_awaited_once()


async def test_bad_stream_json(api):
    def bad_json():
        raise ValueError("private payload")

    socket(api, [SimpleNamespace(type=WSMsgType.TEXT, json=bad_json)])
    with pytest.raises(InvalidDocument, match="Invalid stream JSON"):
        async for _value in api.updates():
            pass


@pytest.mark.parametrize(
    "status,error",
    [(401, AuthenticationFailed), (403, AuthenticationFailed), (500, ConnectionFailed)],
)
async def test_stream_handshake_failures(api, status, error):
    api._session.ws_connect = AsyncMock(
        side_effect=ClientResponseError(
            MagicMock(), (), status=status, message="private-url"
        )
    )
    with pytest.raises(error) as caught:
        async for _value in api.updates():
            pass
    assert "private-url" not in str(caught.value)


async def test_stream_timeout(api):
    api._session.ws_connect = AsyncMock(side_effect=TimeoutError())
    with pytest.raises(ConnectionFailed):
        async for _value in api.updates():
            pass


async def test_cancel_closes_stream(api):
    ws = socket(api, [])
    entered = asyncio.Event()

    async def wait(*_args):
        entered.set()
        await asyncio.Event().wait()

    ws.send_json.side_effect = wait

    async def consume():
        async for _value in api.updates():
            pass

    task = asyncio.create_task(consume())
    await entered.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    ws.__aexit__.assert_awaited_once()


async def test_idle_keepalive(api):
    from custom_components.swidgetoutlets.protocol import _frame

    ws = MagicMock()
    expected = SimpleNamespace(type=WSMsgType.PONG)
    ws.receive = AsyncMock(side_effect=[TimeoutError(), expected])
    ws.ping = AsyncMock()
    assert await _frame(ws) is expected
    ws.ping.assert_awaited_once()


async def test_answer_peer_ping(api):
    ws = socket(api, [SimpleNamespace(type=WSMsgType.PING, data=b"probe")])
    values = [value async for value in api.updates()]
    assert len(values) == 1
    ws.pong.assert_awaited_once_with(b"probe")
