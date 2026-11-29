"""Test reconnect control flow and explicit refresh errors."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant.common import MockConfigEntry

from custom_components.swidgetoutlets.const import DOMAIN
from custom_components.swidgetoutlets.protocol import (
    AuthenticationFailed,
    ConnectionFailed,
    Snapshot,
)
from custom_components.swidgetoutlets.runtime import OutletRuntime


@pytest.fixture
def runtime(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    api = MagicMock(snapshot=Snapshot())
    api.refresh = AsyncMock(return_value=api.snapshot)
    return OutletRuntime(hass, entry, api)


async def test_refresh(runtime):
    assert await runtime._async_update_data() == Snapshot()
    runtime.api.refresh.assert_awaited_once()


@pytest.mark.parametrize(
    "error,expected",
    [
        (AuthenticationFailed(), ConfigEntryAuthFailed),
        (ConnectionFailed(), UpdateFailed),
    ],
)
async def test_refresh_failure(runtime, error, expected):
    runtime.api.refresh.side_effect = error
    with pytest.raises(expected):
        await runtime._async_update_data()


async def test_backoff_and_recovery(runtime, caplog):
    attempts = 0

    async def updates():
        nonlocal attempts
        attempts += 1
        if attempts == 9:
            yield Snapshot()
        if attempts == 10:
            raise asyncio.CancelledError
        raise ConnectionFailed()

    runtime.api.updates = updates
    sleep = AsyncMock()
    with patch("custom_components.swidgetoutlets.runtime.asyncio.sleep", sleep):
        with pytest.raises(asyncio.CancelledError):
            await runtime._receive()
    assert [call.args[0] for call in sleep.await_args_list] == [
        1,
        2,
        4,
        8,
        16,
        32,
        60,
        60,
        1,
    ]
    assert caplog.text.count("Outlet connection interrupted") == 2
    assert caplog.text.count("Outlet connection recovered") == 1


async def test_orderly_eof_reconnects(runtime):
    async def updates():
        if False:
            yield Snapshot()

    runtime.api.updates = updates
    with patch(
        "custom_components.swidgetoutlets.runtime.asyncio.sleep",
        side_effect=asyncio.CancelledError,
    ):
        with pytest.raises(asyncio.CancelledError):
            await runtime._receive()
    assert not runtime.last_update_success


async def test_auth_stops_and_requests_reauth(runtime, hass):
    async def updates():
        if False:
            yield Snapshot()
        raise AuthenticationFailed()

    runtime.api.updates = updates
    with patch.object(type(runtime.config_entry), "async_start_reauth") as reauth:
        await runtime._receive()
    reauth.assert_called_once_with(hass)


async def test_listener_start_and_shutdown_idempotent(runtime):
    ready = asyncio.Event()
    closed = asyncio.Event()

    async def updates():
        try:
            ready.set()
            await asyncio.Event().wait()
            yield Snapshot()
        finally:
            closed.set()

    runtime.api.updates = updates
    runtime.start()
    task = runtime._listener
    runtime.start()
    assert runtime._listener is task
    await ready.wait()
    await runtime.async_shutdown()
    assert closed.is_set()
    assert task.cancelled()
    await runtime.async_shutdown()
