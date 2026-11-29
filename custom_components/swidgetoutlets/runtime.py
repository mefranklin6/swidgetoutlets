"""Connect immutable outlet readings to Home Assistant's entry lifecycle."""

import asyncio
import logging
from contextlib import aclosing, suppress

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN
from .protocol import AuthenticationFailed, LocalOutlet, OutletError, Snapshot

_LOGGER = logging.getLogger(__name__)
type OutletEntry = ConfigEntry[OutletRuntime]


class OutletRuntime(DataUpdateCoordinator[Snapshot]):
    """Own the reconnect loop while borrowing the Home Assistant HTTP session."""

    def __init__(
        self, hass: HomeAssistant, entry: OutletEntry, api: LocalOutlet
    ) -> None:
        """Initialize a push-only coordinator with entry-owned shutdown."""
        super().__init__(
            hass,
            _LOGGER,
            name="Swidget outlet",
            config_entry=entry,
            always_update=False,
        )
        self.api = api
        self._listener: asyncio.Task[None] | None = None
        self.async_set_updated_data(api.snapshot)

    def start(self) -> None:
        """Attach exactly one background task to this entry."""
        if self._listener is None:
            assert self.config_entry is not None
            self._listener = self.config_entry.async_create_background_task(
                self.hass, self._receive(), "Swidget outlet state"
            )

    async def async_shutdown(self) -> None:
        """Await connection cleanup before releasing coordinator resources."""
        if self._listener is not None:
            self._listener.cancel()
            with suppress(asyncio.CancelledError):
                await self._listener
            self._listener = None
        await super().async_shutdown()

    def _offline(self, error: OutletError) -> None:
        """Publish one unavailable transition per outage without leaking response data."""
        self.last_exception = error
        if self.last_update_success:
            self.last_update_success = False
            _LOGGER.warning("Outlet connection interrupted")
            self.async_update_listeners()

    async def _receive(self) -> None:
        """Recover indefinitely from transient failures, with bounded backoff."""
        retry = 1
        while True:
            try:
                async with aclosing(self.api.updates()) as events:
                    async for reading in events:
                        if not self.last_update_success:
                            _LOGGER.info("Outlet connection recovered")
                        self.async_set_updated_data(reading)
                        retry = 1
            except AuthenticationFailed as error:
                self._offline(error)
                assert self.config_entry is not None
                self.config_entry.async_start_reauth(self.hass)
                return
            except OutletError as error:
                self._offline(error)
            else:
                self._offline(OutletError("Outlet stream closed"))
            await asyncio.sleep(retry)
            retry = min(60, retry * 2)

    async def _async_update_data(self) -> Snapshot:
        """Refresh only when explicitly requested, without a polling timer."""
        try:
            return await self.api.refresh()
        except AuthenticationFailed:
            raise ConfigEntryAuthFailed("Outlet credentials need updating") from None
        except OutletError:
            raise UpdateFailed("Outlet refresh failed") from None

    async def operate(self, channel: str, enabled: bool) -> None:
        """Apply a single command; failures never cause a control retry."""
        try:
            state = await self.api.switch(channel, enabled)
        except OutletError:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="operation_failed"
            ) from None
        self.async_set_updated_data(state)
