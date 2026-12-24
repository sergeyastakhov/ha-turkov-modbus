"""The TURKOV config flow: menu, transports, validation and reconfigure."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from homeassistant import config_entries, data_entry_flow
from homeassistant.const import CONF_DEVICE, CONF_HOST, CONF_PORT
from modbus_connection import ModbusTimeoutError
from pytest_homeassistant_custom_component.common import MockConfigEntry
from turkov_modbus_library import UnsupportedFirmwareError

from custom_components.turkov_modbus.const import (
    CONF_BAUDRATE,
    CONF_PARITY,
    CONF_STOPBITS,
    CONF_TYPE,
    CONF_UNIT_ID,
    DOMAIN,
    TYPE_SERIAL,
    TYPE_TCP,
)

if TYPE_CHECKING:
    from unittest.mock import AsyncMock

    from homeassistant.core import HomeAssistant


def _serial_form(unit_id: int = 1) -> dict[str, Any]:
    """A complete RTU form."""
    return {
        CONF_DEVICE: "/dev/ttyUSB0",
        CONF_BAUDRATE: "9600",
        CONF_PARITY: "N",
        CONF_STOPBITS: "1",
        CONF_UNIT_ID: unit_id,
    }


def _tcp_form(unit_id: int = 1) -> dict[str, Any]:
    """A complete TCP form."""
    return {CONF_HOST: "192.168.1.50", CONF_PORT: 502, CONF_UNIT_ID: unit_id}


async def _open_menu(hass: HomeAssistant) -> Any:
    """Start a user flow and return its menu result."""
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


@pytest.mark.usefixtures("validation")
async def test_menu_asks_for_transport(hass: HomeAssistant) -> None:
    """The first step is a menu with the two supported transports."""
    result = await _open_menu(hass)
    assert result["type"] is data_entry_flow.FlowResultType.MENU
    assert result["menu_options"] == [TYPE_SERIAL, TYPE_TCP]


@pytest.mark.usefixtures("validation")
async def test_serial_flow_creates_one_entry(hass: HomeAssistant) -> None:
    """A valid RTU form creates one entry with normalized link data."""
    result = await _open_menu(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": TYPE_SERIAL}
    )
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == TYPE_SERIAL

    result = await hass.config_entries.flow.async_configure(result["flow_id"], _serial_form())
    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    assert result["title"] == "Zenit (/dev/ttyUSB0 #1)"

    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    assert entries[0].data[CONF_TYPE] == TYPE_SERIAL
    assert entries[0].data[CONF_BAUDRATE] == 9600
    assert entries[0].data[CONF_STOPBITS] == 1
    await hass.async_block_till_done()


@pytest.mark.usefixtures("validation")
async def test_tcp_flow_creates_one_entry(hass: HomeAssistant) -> None:
    """A valid TCP form creates one entry."""
    result = await _open_menu(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": TYPE_TCP}
    )
    assert result["step_id"] == TYPE_TCP
    result = await hass.config_entries.flow.async_configure(result["flow_id"], _tcp_form())
    assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    assert entries[0].data[CONF_HOST] == "192.168.1.50"
    assert entries[0].data[CONF_PORT] == 502
    await hass.async_block_till_done()


@pytest.mark.parametrize("unit_id", [0, 248])
async def test_invalid_bus_address_is_rejected(
    hass: HomeAssistant, unit_id: int, validation: AsyncMock
) -> None:
    """The schema rejects an address outside 1..247 before any bus check."""
    result = await _open_menu(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": TYPE_TCP}
    )
    with pytest.raises(data_entry_flow.InvalidData):
        await hass.config_entries.flow.async_configure(result["flow_id"], _tcp_form(unit_id))
    assert validation.call_count == 0
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_no_answer_keeps_form_and_creates_no_entry(
    hass: HomeAssistant, validation: AsyncMock
) -> None:
    """A silent unit gives cannot_connect and preserves the attempted values."""
    validation.side_effect = ModbusTimeoutError()
    result = await _open_menu(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": TYPE_TCP}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], _tcp_form(5))
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert result["description_placeholders"] == {
        "link": "192.168.1.50:502",
        "address": "5",
    }
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_unsupported_firmware_creates_no_entry(
    hass: HomeAssistant, validation: AsyncMock
) -> None:
    """An unsupported VERSION is reported separately from a timeout."""
    validation.side_effect = UnsupportedFirmwareError(207)
    result = await _open_menu(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": TYPE_SERIAL}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], _serial_form())
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["errors"] == {"base": "unsupported_firmware"}
    assert hass.config_entries.async_entries(DOMAIN) == []


@pytest.mark.usefixtures("validation")
async def test_duplicate_link_is_rejected(hass: HomeAssistant) -> None:
    """The same normalized link and bus address cannot be added twice."""
    first = await _open_menu(hass)
    first = await hass.config_entries.flow.async_configure(
        first["flow_id"], {"next_step_id": TYPE_TCP}
    )
    first = await hass.config_entries.flow.async_configure(first["flow_id"], _tcp_form())
    assert first["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    second = await _open_menu(hass)
    second = await hass.config_entries.flow.async_configure(
        second["flow_id"], {"next_step_id": TYPE_TCP}
    )
    second = await hass.config_entries.flow.async_configure(second["flow_id"], _tcp_form())
    assert second["type"] is data_entry_flow.FlowResultType.ABORT
    assert second["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_reconfigure_changes_address_and_keeps_entry_id(
    hass: HomeAssistant, validation: AsyncMock, loaded_entry: Any
) -> None:
    """A successful reconfigure updates the entry and its unique id."""
    old_id = loaded_entry.entry_id
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": loaded_entry.entry_id,
        },
    )
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], _tcp_form(5))
    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(old_id)
    assert entry is not None
    assert entry.data[CONF_UNIT_ID] == 5
    assert entry.unique_id == "tcp:192.168.1.50:502#5"


async def test_failed_reconfigure_keeps_entry(
    hass: HomeAssistant, validation: AsyncMock, loaded_entry: Any
) -> None:
    """A failed validation keeps the old link data and returns a form."""
    validation.side_effect = ModbusTimeoutError()
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": loaded_entry.entry_id,
        },
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], _tcp_form(5))
    assert result["type"] is data_entry_flow.FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert loaded_entry.data[CONF_UNIT_ID] == 1
    assert loaded_entry.unique_id == "tcp:192.168.1.50:502#1"


async def test_reconfigure_to_another_entry_address_aborts(
    hass: HomeAssistant, loaded_entry: Any
) -> None:
    """Reconfigure cannot steal the unique id of another configured unit."""
    other = MockConfigEntry(
        domain=DOMAIN,
        title="other",
        data={
            CONF_TYPE: TYPE_TCP,
            CONF_HOST: "192.168.1.50",
            CONF_PORT: 502,
            CONF_UNIT_ID: 2,
        },
        unique_id="tcp:192.168.1.50:502#2",
    )
    other.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": loaded_entry.entry_id,
        },
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], _tcp_form(2))
    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert loaded_entry.data[CONF_UNIT_ID] == 1
