"""Allowlisted technical diagnostics without keys or network identities."""

from typing import Any

from homeassistant.core import HomeAssistant

from .runtime import OutletEntry


async def async_get_config_entry_diagnostics(
    _hass: HomeAssistant, entry: OutletEntry
) -> dict[str, Any]:
    """Describe capabilities without exporting configuration or raw messages."""
    runtime = entry.runtime_data
    hardware = runtime.api.identity
    return {
        "model": hardware.model,
        "firmware": hardware.firmware,
        "host_type": hardware.kind,
        "available": runtime.last_update_success,
        "channels": [
            {"switching": channel.switches, "metering": channel.meters}
            for channel in hardware.channels
        ],
    }
