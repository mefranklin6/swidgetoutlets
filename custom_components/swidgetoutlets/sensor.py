"""Read-only instantaneous power and diagnostic Wi-Fi signal entities."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import OutletEntity
from .runtime import OutletEntry, OutletRuntime


async def async_setup_entry(
    _hass: HomeAssistant, entry: OutletEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create power entities only where metering is advertised."""
    entities: list[SensorEntity] = [
        PowerReading(entry.runtime_data, item.key)
        for item in entry.runtime_data.api.identity.channels
        if item.meters
    ]
    entities.append(SignalReading(entry.runtime_data))
    async_add_entities(entities)


class PowerReading(OutletEntity, SensorEntity):
    """One channel's current power consumption in watts."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_translation_key = "power"

    def __init__(self, runtime: OutletRuntime, channel: str) -> None:
        """Name the measurement independently from switch capabilities."""
        super().__init__(runtime, f"power_{channel}")
        self.channel = channel
        self._attr_translation_placeholders = {"channel": channel}

    @property
    def native_value(self) -> float | None:
        """Preserve unknown measurements and legitimate zero values."""
        return self.coordinator.data.channels[self.channel].watts


class SignalReading(OutletEntity, SensorEntity):
    """Optional signal diagnostics, disabled until the user enables them."""

    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_translation_key = "signal"

    def __init__(self, runtime: OutletRuntime) -> None:
        """Attach a single signal measurement to the device."""
        super().__init__(runtime, "wifi_signal")

    @property
    def native_value(self) -> float | None:
        """Return only the reported Wi-Fi signal level."""
        return self.coordinator.data.signal
