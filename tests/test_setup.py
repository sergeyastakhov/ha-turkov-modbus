"""Setup, unload, runtime data and setup-failure behaviour."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ConfigEntryError, HomeAssistantError
from modbus_connection import ModbusTimeoutError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.turkov_modbus import async_setup_entry

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from modbus_connection.mock import MockModbusUnit


async def test_first_refresh_sets_up_the_entry(
    hass: HomeAssistant, mock_entry: MockConfigEntry
) -> None:
    """The entry loads, stores a coordinator and exposes its device name."""
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_entry.state is ConfigEntryState.LOADED
    coordinator = mock_entry.runtime_data
    assert coordinator.data.version == 213
    assert coordinator.device.profile.key == "2.13"
    assert coordinator.data.m1 == 25
    assert coordinator.data.d1 == 4.9


async def test_unload_and_reload_do_not_replace_the_entry(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Unloading releases platforms while a reload keeps the same entry id."""
    old_id = loaded_entry.entry_id
    assert loaded_entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(old_id)
    await hass.async_block_till_done()
    assert loaded_entry.state is ConfigEntryState.NOT_LOADED
    assert await hass.config_entries.async_setup(old_id)
    await hass.async_block_till_done()
    assert loaded_entry.state is ConfigEntryState.LOADED
    assert loaded_entry.entry_id == old_id


async def test_setup_and_poll_send_no_writes(
    hass: HomeAssistant,
    mock_entry: MockConfigEntry,
    patched_unit: MockModbusUnit,
) -> None:
    """Startup and a coordinator refresh use no write frame."""
    writes: list[object] = []
    patched_unit.on_write(writes.append)
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    await mock_entry.runtime_data.async_refresh()
    assert writes == []


async def test_two_addresses_on_one_gateway_are_two_entries(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
) -> None:
    """Different bus addresses create independent entries over the same link."""
    second = MockConfigEntry(
        domain="turkov_modbus",
        title="Zenit (192.168.1.50:502 #2)",
        data={**loaded_entry.data, "unit_id": 2},
        unique_id="tcp:192.168.1.50:502#2",
    )
    second.add_to_hass(hass)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()
    assert len(hass.config_entries.async_entries("turkov_modbus")) == 2


async def test_silent_unit_keeps_the_entry_in_retry(
    hass: HomeAssistant,
    mock_entry: MockConfigEntry,
    patched_unit: MockModbusUnit,
) -> None:
    """A unit that is off during startup produces ConfigEntryNotReady."""
    patched_unit.fail_requests(ModbusTimeoutError())
    mock_entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_entry.state is ConfigEntryState.SETUP_RETRY


async def test_link_conflict_is_an_entry_error(
    hass: HomeAssistant, mock_entry: MockConfigEntry
) -> None:
    """A shared-link conflict is reported as a non-retryable ConfigEntryError."""
    with (
        patch(
            "custom_components.turkov_modbus.async_get_unit",
            side_effect=HomeAssistantError("different settings"),
        ),
        pytest.raises(ConfigEntryError) as error,
    ):
        await async_setup_entry(hass, mock_entry)
    assert error.value.translation_key == "connection_conflict"


async def test_unsupported_firmware_is_an_entry_error(
    hass: HomeAssistant,
    mock_entry: MockConfigEntry,
    patched_unit: MockModbusUnit,
) -> None:
    """An unsupported VERSION at setup is not a retryable connection failure."""
    patched_unit.input[0x0100] = 207
    mock_entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_entry.state is ConfigEntryState.SETUP_ERROR
