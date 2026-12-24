"""Diagnostics must be useful, private and available after failed polls."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import CONF_HOST, CONF_PORT
from modbus_connection import ModbusTimeoutError
from pytest_homeassistant_custom_component.common import MockConfigEntry
from turkov_modbus_library import __version__ as library_version

from custom_components.turkov_modbus.const import (
    CONF_BAUDRATE,
    CONF_PARITY,
    CONF_STOPBITS,
    CONF_TYPE,
    CONF_UNIT_ID,
    DOMAIN,
    TYPE_SERIAL,
)
from custom_components.turkov_modbus.diagnostics import (
    async_get_config_entry_diagnostics,
    async_get_device_diagnostics,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from modbus_connection.mock import MockModbusUnit


async def test_diagnostics_redact_network_and_serial_data(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """Connection endpoint, title, serial field and serial words are redacted."""
    diagnostics = await async_get_config_entry_diagnostics(hass, loaded_entry)
    assert diagnostics["entry"][CONF_HOST] == "**REDACTED**"
    assert diagnostics["entry"][CONF_PORT] == "**REDACTED**"
    assert diagnostics["entry_title"] == "Zenit (**REDACTED** #1)"
    assert diagnostics["profile"] == "2.13"
    assert diagnostics["versions"]["library"] == library_version
    assert diagnostics["fresh_data_available"] is True
    state = diagnostics["state"]
    assert state["serial_number"] == "**REDACTED**"
    assert state["m1"] == 25
    assert diagnostics["raw"]["input"]["0x0101"] == 49
    assert diagnostics["raw"]["input"]["0x0117"] == "**REDACTED**"
    assert "@" not in str(diagnostics)


async def test_diagnostics_survive_unavailable_device(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    mock_unit: MockModbusUnit,
) -> None:
    """After failures diagnostics keeps the last data, error and freshness flag."""
    coordinator = loaded_entry.runtime_data
    mock_unit.fail_requests(ModbusTimeoutError())
    for _ in range(3):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    assert coordinator.last_update_success is False
    diagnostics = await async_get_config_entry_diagnostics(hass, loaded_entry)
    assert diagnostics["fresh_data_available"] is False
    assert diagnostics["last_update_success"] is False
    assert diagnostics["state"] is not None
    assert diagnostics["state"]["d1"] == 4.9
    assert diagnostics["last_error"] is not None
    assert "ModbusTimeoutError" in diagnostics["last_error"]


async def test_device_diagnostics_uses_the_same_report(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The device-level handler returns the entry report without re-reading it."""
    entry_report = await async_get_config_entry_diagnostics(hass, loaded_entry)
    device_report = await async_get_device_diagnostics(hass, None, loaded_entry)  # type: ignore[arg-type]
    assert device_report == entry_report


async def test_serial_path_is_redacted_in_entry_and_title(hass: HomeAssistant) -> None:
    """A serial diagnostics report hides the port path from data and title."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Zenit (/dev/ttyUSB0 #1)",
        data={
            CONF_TYPE: TYPE_SERIAL,
            "device": "/dev/ttyUSB0",
            CONF_BAUDRATE: 9600,
            CONF_PARITY: "N",
            CONF_STOPBITS: 1,
            CONF_UNIT_ID: 1,
        },
        unique_id="serial:/dev/ttyUSB0:9600:N:1#1",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["entry"]["device"] == "**REDACTED**"
    assert diagnostics["entry_title"] == "Zenit (**REDACTED** #1)"
