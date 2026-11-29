"""Test the public Home Assistant flow manager against verified device identities."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_RECONFIGURE
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.swidgetoutlets.config_flow import OutletConfiguration
from custom_components.swidgetoutlets.const import DOMAIN
from custom_components.swidgetoutlets.protocol import (
    AuthenticationFailed,
    ConnectionFailed,
    Identity,
    InvalidDocument,
    OutletError,
    UnsupportedOutlet,
)

from .conftest import SUMMARY

DATA = {"host": "192.0.2.50", "password": ""}


@pytest.fixture
def device():
    with patch("custom_components.swidgetoutlets.config_flow.LocalOutlet") as factory:
        factory.return_value = SimpleNamespace(
            identity=Identity.decode(SUMMARY), name="Test outlet", open=AsyncMock()
        )
        yield factory.return_value


@pytest.fixture
def configured(hass):
    entry = MockConfigEntry(domain=DOMAIN, unique_id="020000000123", data=DATA)
    entry.add_to_hass(hass)
    return entry


async def test_manual_setup(hass, device):
    with patch(
        "custom_components.swidgetoutlets.async_setup_entry",
        new=AsyncMock(return_value=True),
    ):
        form = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        assert form["step_id"] == "user"
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"host": DATA["host"]}
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == DATA
    assert result["result"].unique_id == "020000000123"
    device.open.assert_awaited_once()


@pytest.mark.parametrize(
    "error,code",
    [
        (AuthenticationFailed(), "authentication_failed"),
        (ConnectionFailed(), "connection_failed"),
        (InvalidDocument(), "invalid_document"),
        (UnsupportedOutlet(), "unsupported_outlet"),
        (OutletError(), "invalid_document"),
        (ValueError(), "invalid_host"),
    ],
)
async def test_errors(hass, device, error, code):
    device.open.side_effect = error
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=DATA
    )
    assert result["errors"] == (
        {"host": code} if isinstance(error, ValueError) else {"base": code}
    )


async def test_duplicate(hass, configured, device):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=DATA
    )
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    "source,step,reason",
    [
        (SOURCE_REAUTH, "reauth_confirm", "reauth_successful"),
        (SOURCE_RECONFIGURE, "reconfigure", "reconfigure_successful"),
    ],
)
async def test_connection_changes(hass, configured, device, source, step, reason):
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": source,
            "entry_id": configured.entry_id,
            "unique_id": configured.unique_id,
        },
        data=DATA if source == SOURCE_REAUTH else None,
    )
    assert result["step_id"] == step
    with patch.object(hass.config_entries, "async_reload", return_value=True) as reload:
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": "192.0.2.51", "password": "new-key"}
        )
        await hass.async_block_till_done()
    assert result["reason"] == reason
    assert configured.data == {"host": "192.0.2.51", "password": "new-key"}
    assert configured.unique_id == "020000000123"
    reload.assert_awaited_once()


@pytest.mark.parametrize("source", [SOURCE_REAUTH, SOURCE_RECONFIGURE])
async def test_cannot_replace_outlet(hass, configured, device, source, summary):
    summary["mac"] = "020000000124"
    device.identity = Identity.decode(summary)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": source,
            "entry_id": configured.entry_id,
            "unique_id": configured.unique_id,
        },
        data=DATA if source == SOURCE_REAUTH else None,
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], DATA)
    assert result["reason"] == "different_outlet"
    assert configured.data == DATA


def test_matching():
    first, second = OutletConfiguration(), OutletConfiguration()
    assert not first.is_matching(second)
    first.context = {"unique_id": "one"}
    assert not first.is_matching(second)
    second.context = {"unique_id": "one"}
    assert first.is_matching(second)
