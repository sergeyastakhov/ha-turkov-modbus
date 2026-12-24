"""Helper edge cases and pure mapping helpers."""

from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from modbus_connection import ModbusConnectionError, ModbusTimeoutError
from turkov_modbus_library import ProtocolDecodeError

from custom_components.turkov_modbus import async_migrate_entry
from custom_components.turkov_modbus.binary_sensor import (
    _warning_descriptions,
    _warning_is_set,
    _warning_value,
)
from custom_components.turkov_modbus.config_flow import _error_key
from custom_components.turkov_modbus.helpers import (
    _normalized_serial_path,
    async_validate_device,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from modbus_connection.mock import MockModbusUnit
    from pytest_homeassistant_custom_component.common import MockConfigEntry


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        pytest.param(HomeAssistantError("x"), "connection_conflict", id="homeassistant"),
        pytest.param(ModbusConnectionError("x"), "cannot_open_link", id="connection"),
        pytest.param(ModbusTimeoutError("x"), "cannot_connect", id="timeout"),
        pytest.param(ProtocolDecodeError("x"), "invalid_response", id="decode"),
        pytest.param(ValueError("x"), "unknown", id="other"),
    ],
)
def test_error_key_covers_all_validation_error_classes(error: Exception, expected: str) -> None:
    """Each validation exception maps to its own translation key."""
    assert _error_key(error) == expected


def test_serial_path_falls_back_when_resolve_fails() -> None:
    """An unreadable serial path is still kept as the user supplied it."""
    with patch(
        "custom_components.turkov_modbus.helpers.Path.resolve",
        side_effect=OSError("bad path"),
    ):
        assert _normalized_serial_path("/dev/ttyUSB0") == "/dev/ttyUSB0"


async def test_async_validate_device_returns_state_component(
    hass: HomeAssistant, mock_unit: MockModbusUnit
) -> None:
    """The temporary unit helper returns the typed State Component from one read."""

    @asynccontextmanager
    async def _temp_unit(*args: Any, **kwargs: Any):
        yield mock_unit

    data = {"type": "tcp", "host": "192.168.1.50", "port": 502, "unit_id": 1}
    with patch(
        "custom_components.turkov_modbus.helpers.async_get_temporary_unit",
        new=_temp_unit,
    ):
        state = await async_validate_device(hass, data)
    assert state.d1 == 4.9
    assert state.version == 213
    assert state.device_family == "Zenit"


async def test_migration_handler_is_a_noop(
    hass: HomeAssistant, mock_entry: MockConfigEntry
) -> None:
    """The first release's migration handler returns true."""
    mock_entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, mock_entry) is True


def test_warning_helpers_handle_a_profile_without_warnings() -> None:
    """A profile without WARNINGS yields no warning flags and None values."""
    state = SimpleNamespace(warnings=None)
    assert _warning_descriptions(state) == ()
    assert _warning_is_set(state, "external_signal") is None
    assert _warning_value("external_signal")(state) is None
