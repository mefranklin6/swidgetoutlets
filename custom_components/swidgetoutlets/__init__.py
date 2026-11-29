"""Local Swidget outlet integration built from the manufacturer protocol."""

from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryError,
    ConfigEntryNotReady,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import PLATFORMS
from .protocol import AuthenticationFailed, LocalOutlet, OutletError, UnsupportedOutlet
from .runtime import OutletEntry, OutletRuntime


async def async_setup_entry(hass: HomeAssistant, entry: OutletEntry) -> bool:
    """Confirm the outlet identity before creating entities or starting a stream."""
    outlet = LocalOutlet(
        async_get_clientsession(hass), entry.data[CONF_HOST], entry.data[CONF_PASSWORD]
    )
    try:
        await outlet.open()
    except AuthenticationFailed:
        raise ConfigEntryAuthFailed("Outlet access key rejected") from None
    except UnsupportedOutlet:
        raise ConfigEntryError("Only outlet hosts are supported") from None
    except OutletError:
        raise ConfigEntryNotReady("Outlet initialization failed") from None
    if outlet.identity.mac != entry.unique_id:
        raise ConfigEntryError("The configured address now belongs to another outlet")
    entry.runtime_data = OutletRuntime(hass, entry, outlet)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.runtime_data.start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: OutletEntry) -> bool:
    """Keep the connection alive if Home Assistant cannot unload its entities."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_shutdown()
    return True
