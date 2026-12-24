"""Shared fixtures for the TURKOV Modbus integration tests."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, patch

import pytest
from modbus_connection.mock import MockModbusConnection, MockModbusUnit
from pytest_homeassistant_custom_component.common import MockConfigEntry
from turkov_modbus_library import TurkovVentilationDevice, profile_for_version

from custom_components.turkov_modbus.const import CONF_TYPE, CONF_UNIT_ID, DOMAIN, TYPE_TCP

if TYPE_CHECKING:
    from collections.abc import Generator

    from homeassistant.core import HomeAssistant

SETUP_UNIT = "custom_components.turkov_modbus.async_get_unit"
VALIDATE = "custom_components.turkov_modbus.config_flow.async_validate_device"
GATEWAY_HOST = "192.168.1.50"
GATEWAY_PORT = 502


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let the harness load this custom component in every test."""


def _input_words() -> dict[int, int]:
    """A representative live 2.13 snapshot."""
    return {
        0x0101: 49,
        0x0102: 160,
        0x0103: 200,
        0x0104: 200,
        0x0105: 200,
        0x0106: 4,
        0x0107: 0,
        0x0108: 3,
        0x0109: 17,
        0x010A: 16,
        0x010B: 162,
        0x010C: 613,
        0x010E: 1,
        0x010F: 1,
        0x0110: 1,
        0x0111: 0x20,
        0x0112: 25,
        0x0113: 23,
        0x0114: 0,
        0x0115: 0,
        0x0116: 100,
        0x0117: 2,
        0x0118: 6,
        0x0119: 0,
        0x011A: 3,
        0x011B: 0,
        0x011C: 0,
        0x011D: 0,
        0x011E: 9,
        0x011F: 4,
        0x012A: 0,
        0x012B: 0,
    }


def _holding_words() -> dict[int, int]:
    """Factory-like Holding values matching the same 2.13 snapshot."""
    return {
        0x0001: 1,
        0x0002: 16,
        0x0003: 1,
        0x0004: 1,
        0x0007: 150,
        0x0008: 150,
        0x000A: 1,
        0x000B: 0,
        0x000C: 0,
        0x000D: 0,
        0x000E: 35,
        0x000F: 40,
        0x0010: 25,
        0x0011: 50,
        0x0012: 75,
        0x0013: 23,
        0x0014: 45,
        0x0015: 68,
        0x0016: 3,
        0x0017: 3,
    }


def build_mock_unit(version: int = 213) -> MockModbusUnit:
    """Create a complete mock unit for one supported profile."""
    profile = profile_for_version(version)
    input_words = {
        address: 0
        for start, end in profile.state_layout.register_ranges
        for address in range(start, end + 1)
    }
    holding_words = {
        address: 0
        for start, end in profile.settings_layout.register_ranges
        for address in range(start, end + 1)
    }
    input_words.update(_input_words())
    holding_words.update(_holding_words())
    input_words[0x0100] = version
    unit = MockModbusConnection().for_unit(1)
    unit.load_raw({"input": input_words, "holding": holding_words})
    return unit


@pytest.fixture
def mock_unit() -> MockModbusUnit:
    """A running 2.13 TURKOV unit with representative live values."""
    return build_mock_unit()


@pytest.fixture
def validation(mock_unit: MockModbusUnit) -> Generator[AsyncMock]:
    """Make the config-flow setup check read the seeded mock unit."""

    async def _validate(hass: Any, data: Any) -> Any:
        device = TurkovVentilationDevice(mock_unit)
        await device.async_update_state()
        state = device.state
        assert state is not None
        return state

    with patch(VALIDATE, new=AsyncMock(side_effect=_validate)) as mocked:
        yield mocked


@pytest.fixture(autouse=True)
def patched_unit(mock_unit: MockModbusUnit) -> Generator[MockModbusUnit]:
    """Hand setup an already seeded unit instead of opening a real bus."""
    with patch(SETUP_UNIT, return_value=mock_unit):
        yield mock_unit


@pytest.fixture
def entry_data() -> dict[str, Any]:
    """Config entry data for the gateway fixture."""
    return {
        CONF_TYPE: TYPE_TCP,
        "host": GATEWAY_HOST,
        "port": GATEWAY_PORT,
        CONF_UNIT_ID: 1,
    }


@pytest.fixture
def mock_entry(entry_data: dict[str, Any]) -> MockConfigEntry:
    """An unloaded entry for the seeded 2.13 unit."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=f"Zenit ({GATEWAY_HOST}:{GATEWAY_PORT} #1)",
        data=entry_data,
        unique_id=f"tcp:{GATEWAY_HOST}:{GATEWAY_PORT}#1",
    )


@pytest.fixture
async def loaded_entry(hass: HomeAssistant, mock_entry: MockConfigEntry) -> MockConfigEntry:
    """Add and set up the entry through Home Assistant's lifecycle."""
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    return mock_entry
