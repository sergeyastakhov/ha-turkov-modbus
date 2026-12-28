"""Poll TURKOV state frequently and its settings less often."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from modbus_connection import ModbusError
from turkov_modbus_library import (
    State,
    TurkovError,
    TurkovVentilationDevice,
    UnsupportedFirmwareError,
)

from .const import DOMAIN, MAX_CONSECUTIVE_FAILURES, SCAN_INTERVAL, SETTINGS_EVERY
from .repairs import async_update_repairs

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


class TurkovCoordinator(DataUpdateCoordinator[State]):
    """Read the state every 15 seconds and the settings once a minute."""

    config_entry: ConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, device: TurkovVentilationDevice
    ) -> None:
        """Set up the coordinator around the caller-owned protocol object."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=timedelta(seconds=SCAN_INTERVAL),
        )
        self.device = device
        self.last_error: str | None = None
        self._failures = 0
        self._unavailable_logged = False
        self._polls = 0

    async def _async_update_data(self) -> State:
        """Read the state, tolerating short failures, then refresh settings periodically."""
        try:
            await self.device.async_update_state()
            state = self.device.state
        except UnsupportedFirmwareError as err:
            raise ConfigEntryError(
                translation_domain=DOMAIN,
                translation_key="unsupported_firmware",
            ) from err
        except (ModbusError, TurkovError) as err:
            self.last_error = f"{type(err).__name__}: {err}"
            self._failures += 1
            if self._failures < MAX_CONSECUTIVE_FAILURES and self.data is not None:
                _LOGGER.debug(
                    "%s: poll %s failed, retrying: %s",
                    self.name,
                    self._failures,
                    err,
                )
                return self.data
            if not self._unavailable_logged:
                _LOGGER.warning(
                    "%s: no answer after %s polls, marking unavailable",
                    self.name,
                    self._failures,
                )
                self._unavailable_logged = True
            message = f"cannot read {self.name}"
            raise UpdateFailed(message) from err
        if state is None:
            msg = "state layout is not available"
            raise UpdateFailed(msg)

        if self._failures:
            self._failures = 0
            if self._unavailable_logged:
                _LOGGER.info("%s: device is answering again", self.name)
                self._unavailable_logged = False

        self._polls += 1
        if self._polls % SETTINGS_EVERY == 1:
            try:
                await self.device.async_update_settings()
            except (ModbusError, TurkovError) as err:
                self.last_error = f"{type(err).__name__}: {err}"
                _LOGGER.debug("%s: could not read settings: %s", self.name, err)
        async_update_repairs(self.hass, self, state)
        return state
