"""Stable registry metadata shared by outlet entities."""

from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .runtime import OutletRuntime


class OutletEntity(CoordinatorEntity[OutletRuntime]):
    """Associate a reported value with the physical outlet, rather than its address."""

    _attr_has_entity_name = True

    def __init__(self, runtime: OutletRuntime, suffix: str) -> None:
        """Use the verified hardware identity for device and entity registration."""
        super().__init__(runtime)
        hardware = runtime.api.identity
        self._attr_unique_id = f"{hardware.mac}_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, hardware.mac)},
            connections={(CONNECTION_NETWORK_MAC, hardware.mac)},
            manufacturer="Swidget",
            name=runtime.api.name,
            model=hardware.model,
            sw_version=hardware.firmware,
        )
