"""Switch entities for controllable host receptacles."""

from typing import Any

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import OutletEntity
from .runtime import OutletEntry, OutletRuntime


async def async_setup_entry(
    _hass: HomeAssistant, entry: OutletEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Exclude a metered-only receptacle from the switch platform."""
    async_add_entities(
        ReceptacleSwitch(entry.runtime_data, item.key)
        for item in entry.runtime_data.api.identity.channels
        if item.switches
    )


class ReceptacleSwitch(OutletEntity, SwitchEntity):  # pylint: disable=abstract-method
    """Expose a channel's confirmed on/off state."""

    _attr_device_class = SwitchDeviceClass.OUTLET
    _attr_translation_key = "receptacle"

    def __init__(self, runtime: OutletRuntime, channel: str) -> None:
        """Bind to a documented physical channel."""
        super().__init__(runtime, f"receptacle_{channel}")
        self.channel = channel
        self._attr_translation_placeholders = {"channel": channel}

    @property
    def is_on(self) -> bool | None:
        """Read the immutable snapshot without performing I/O."""
        return self.coordinator.data.channels[self.channel].enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Request the on state once."""
        await self.coordinator.operate(self.channel, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Request the off state once."""
        await self.coordinator.operate(self.channel, False)
