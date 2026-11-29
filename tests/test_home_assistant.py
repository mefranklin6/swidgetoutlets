"""Check real entity registration, UI commands, diagnostics, and lifecycle cleanup."""

import asyncio
import json
from dataclasses import replace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.swidgetoutlets.const import DOMAIN
from custom_components.swidgetoutlets.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.swidgetoutlets.protocol import (
    AuthenticationFailed,
    ConnectionFailed,
    Identity,
    InvalidDocument,
    LocalOutlet,
    Snapshot,
    UnsupportedOutlet,
)
from custom_components.swidgetoutlets.sensor import SignalReading

from .conftest import STATE, SUMMARY


@pytest.fixture
def outlet():
    outlet = LocalOutlet(MagicMock(), "192.0.2.50", "PRIVATE_KEY")
    outlet.identity = Identity.decode(SUMMARY)
    outlet.snapshot = Snapshot().updated(outlet.identity, STATE)
    outlet.open = AsyncMock()
    outlet.name = "Test outlet"

    async def updates():
        yield outlet.snapshot
        await asyncio.Event().wait()

    outlet.updates = updates
    return outlet


@pytest.fixture
def entry(hass):
    result = MockConfigEntry(
        domain=DOMAIN,
        unique_id="020000000123",
        data={"host": "192.0.2.50", "password": "PRIVATE_KEY"},
    )
    result.add_to_hass(hass)
    return result


async def setup(hass, entry, outlet):
    with patch("custom_components.swidgetoutlets.LocalOutlet", return_value=outlet):
        success = await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return success


def entity(hass, domain, key):
    return er.async_get(hass).async_get_entity_id(domain, DOMAIN, f"020000000123_{key}")


async def test_registered_capabilities_and_services(hass, entry, outlet, caplog):
    assert await setup(hass, entry, outlet)
    control = entity(hass, "switch", "receptacle_0")
    assert hass.states.get(control).state == STATE_ON
    assert len(hass.states.async_entity_ids("switch")) == 1
    assert entity(hass, "switch", "receptacle_1") is None
    assert hass.states.get(entity(hass, "sensor", "power_0")).state == "0.0"
    assert hass.states.get(entity(hass, "sensor", "power_1")).state == "12.75"
    signal = er.async_get(hass).async_get(entity(hass, "sensor", "wifi_signal"))
    assert signal.disabled_by == er.RegistryEntryDisabler.INTEGRATION

    async def switch(channel, enabled):
        return outlet.snapshot.updated(
            outlet.identity,
            {
                "host": {
                    "components": {
                        channel: {"toggle": {"state": "on" if enabled else "off"}}
                    }
                }
            },
        )

    outlet.switch = AsyncMock(side_effect=switch)
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": control}, blocking=True
    )
    assert hass.states.get(control).state == STATE_OFF
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": control}, blocking=True
    )
    assert hass.states.get(control).state == STATE_ON
    assert outlet.switch.await_count == 2
    assert entry.runtime_data.update_interval is None
    assert "PRIVATE_KEY" not in caplog.text
    runtime = entry.runtime_data
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert runtime._listener is None


async def test_ui_failure_no_optimistic_state(hass, entry, outlet):
    assert await setup(hass, entry, outlet)
    outlet.switch = AsyncMock(side_effect=ConnectionFailed())
    control = entity(hass, "switch", "receptacle_0")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": control}, blocking=True
        )
    assert hass.states.get(control).state == STATE_ON
    outlet.switch.assert_awaited_once()
    await hass.config_entries.async_unload(entry.entry_id)


async def test_unknowns_and_availability(hass, entry, outlet, caplog):
    assert await setup(hass, entry, outlet)
    runtime = entry.runtime_data
    assert SignalReading(runtime).native_value == -57
    runtime.async_set_updated_data(
        Snapshot().updated(outlet.identity, {"host": {"components": {}}})
    )
    await hass.async_block_till_done()
    assert SignalReading(runtime).native_value is None
    assert (
        hass.states.get(entity(hass, "switch", "receptacle_0")).state == STATE_UNKNOWN
    )
    assert hass.states.get(entity(hass, "sensor", "power_0")).state == STATE_UNKNOWN
    runtime._offline(ConnectionFailed())
    runtime._offline(ConnectionFailed())
    await hass.async_block_till_done()
    assert (
        hass.states.get(entity(hass, "switch", "receptacle_0")).state
        == STATE_UNAVAILABLE
    )
    assert caplog.text.count("Outlet connection interrupted") == 1
    await hass.config_entries.async_unload(entry.entry_id)


async def test_diagnostic_privacy(hass, entry, outlet):
    assert await setup(hass, entry, outlet)
    report = await async_get_config_entry_diagnostics(hass, entry)
    assert report["firmware"] == "1.6.146"
    assert report["channels"] == [
        {"switching": True, "metering": True},
        {"switching": False, "metering": True},
    ]
    text = json.dumps(report)
    for private in ("PRIVATE_KEY", "192.0.2.50", "020000000123"):
        assert private not in text
    await hass.config_entries.async_unload(entry.entry_id)


async def test_reload_stable_registry_ids(hass, entry, outlet):
    assert await setup(hass, entry, outlet)
    control = entity(hass, "switch", "receptacle_0")
    device = er.async_get(hass).async_get(control).device_id
    with patch("custom_components.swidgetoutlets.LocalOutlet", return_value=outlet):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert entity(hass, "switch", "receptacle_0") == control
    assert er.async_get(hass).async_get(control).device_id == device
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    "error,expected",
    [
        (ConnectionFailed(), ConfigEntryState.SETUP_RETRY),
        (InvalidDocument(), ConfigEntryState.SETUP_RETRY),
        (AuthenticationFailed(), ConfigEntryState.SETUP_ERROR),
        (UnsupportedOutlet(), ConfigEntryState.SETUP_ERROR),
    ],
)
async def test_initialization_failures(hass, entry, outlet, error, expected):
    outlet.open.side_effect = error
    assert not await setup(hass, entry, outlet)
    assert entry.state is expected
    outlet._session.close.assert_not_called()


async def test_identity_mismatch(hass, entry, outlet):
    outlet.identity = replace(outlet.identity, mac="020000000124")
    assert not await setup(hass, entry, outlet)
    assert entry.state is ConfigEntryState.SETUP_ERROR


async def test_failed_platform_setup(hass, entry, outlet):
    with patch.object(
        hass.config_entries,
        "async_forward_entry_setups",
        side_effect=RuntimeError("synthetic failure"),
    ):
        assert not await setup(hass, entry, outlet)
    assert entry.runtime_data._listener is None


async def test_failed_unload_keeps_listener(hass, entry, outlet):
    from custom_components.swidgetoutlets import async_unload_entry

    assert await setup(hass, entry, outlet)
    task = entry.runtime_data._listener
    with patch.object(
        hass.config_entries, "async_unload_platforms", return_value=False
    ):
        assert not await async_unload_entry(hass, entry)
    assert not task.done()
    await hass.config_entries.async_unload(entry.entry_id)
