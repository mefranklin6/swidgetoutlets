"""Validated setup and credential changes using Home Assistant configuration flows."""

from typing import Any, Self

import probatio
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN
from .protocol import (
    AuthenticationFailed,
    ConnectionFailed,
    InvalidDocument,
    LocalOutlet,
    OutletError,
    UnsupportedOutlet,
)

ERRORS = {
    AuthenticationFailed: "authentication_failed",
    ConnectionFailed: "connection_failed",
    InvalidDocument: "invalid_document",
    UnsupportedOutlet: "unsupported_outlet",
}


class OutletConfiguration(ConfigFlow, domain=DOMAIN):
    """Create one entry per verified MAC address without requiring discovery."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Set up an outlet by its hostname or IP address."""
        return await self._credentials("user", user_input)

    async def async_step_reauth(self, _entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Ask for replacement credentials on the existing entry."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Verify the replacement key against the same hardware identity."""
        return await self._credentials(
            "reauth_confirm", user_input, self._get_reauth_entry()
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Replace an address or key without assigning another outlet's identity."""
        return await self._credentials(
            "reconfigure", user_input, self._get_reconfigure_entry()
        )

    async def _credentials(
        self,
        step: str,
        values: dict[str, Any] | None,
        existing: ConfigEntry | None = None,
    ) -> ConfigFlowResult:
        """Validate transport and identity before committing entry changes."""
        errors = {}
        host = existing.data[CONF_HOST] if existing else ""
        if values is not None:
            host = values[CONF_HOST].strip()
            key = values.get(CONF_PASSWORD, "")
            try:
                device = LocalOutlet(async_get_clientsession(self.hass), host, key)
                await device.open()
            except ValueError:
                errors[CONF_HOST] = "invalid_host"
            except OutletError as error:
                errors["base"] = ERRORS.get(type(error), "invalid_document")
            else:
                await self.async_set_unique_id(device.identity.mac)
                data = {CONF_HOST: host, CONF_PASSWORD: key}
                if existing is not None:
                    self._abort_if_unique_id_mismatch(reason="different_outlet")
                    return self.async_update_reload_and_abort(existing, data=data)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=device.name, data=data)
        return self.async_show_form(
            step_id=step,
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_HOST, default=host): str,
                    probatio.Optional(probatio.Secret(CONF_PASSWORD), default=""): str,
                }
            ),
            errors=errors,
        )

    def is_matching(self, other_flow: Self) -> bool:
        """Compare verified identities when concurrent flows are checked."""
        return self.unique_id is not None and self.unique_id == other_flow.unique_id
