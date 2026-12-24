"""Shared helpers for link parameters, identity and the setup check."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, cast

from homeassistant.components.modbus import async_get_temporary_unit
from homeassistant.const import CONF_DEVICE, CONF_HOST, CONF_PORT
from modbus_connection import ModbusSerialParams, ModbusTcpParams

from .const import (
    CONF_BAUDRATE,
    CONF_PARITY,
    CONF_STOPBITS,
    CONF_TYPE,
    CONF_UNIT_ID,
    TYPE_SERIAL,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.core import HomeAssistant
    from turkov_modbus_library import State


def create_modbus_params(data: Mapping[str, Any]) -> ModbusTcpParams | ModbusSerialParams:
    """Build the link parameters shared by Home Assistant's Modbus integration."""
    if data[CONF_TYPE] == TYPE_SERIAL:
        parity = str(data[CONF_PARITY])
        stopbits = int(data[CONF_STOPBITS])
        return ModbusSerialParams(
            device=str(data[CONF_DEVICE]),
            baudrate=int(data[CONF_BAUDRATE]),
            parity=cast("Literal['N', 'E', 'O']", parity),
            stopbits=cast("Literal[1, 2]", stopbits),
        )
    return ModbusTcpParams(host=str(data[CONF_HOST]), port=int(data[CONF_PORT]))


def _normalized_serial_path(path: object) -> str:
    """Resolve aliases such as /dev/serial/by-id and /dev/ttyUSB0 to one path."""
    raw = str(path)
    try:
        return str(Path(raw).resolve())
    except OSError:
        return raw


def create_unique_id(data: Mapping[str, Any]) -> str:
    """Identify one bus instance by its normalized link and bus address."""
    if data[CONF_TYPE] == TYPE_SERIAL:
        link = (
            f"serial:{_normalized_serial_path(data[CONF_DEVICE])}:"
            f"{int(data[CONF_BAUDRATE])}:{data[CONF_PARITY]}:{int(data[CONF_STOPBITS])}"
        )
    else:
        link = f"tcp:{data[CONF_HOST]}:{int(data[CONF_PORT])}"
    return f"{link}#{int(data[CONF_UNIT_ID])}"


def create_link_label(data: Mapping[str, Any]) -> str:
    """Return the link in the words the user entered, for forms and errors."""
    if data[CONF_TYPE] == TYPE_SERIAL:
        return str(data[CONF_DEVICE])
    return f"{data[CONF_HOST]}:{data[CONF_PORT]}"


def create_title(family: str | None, data: Mapping[str, Any]) -> str:
    """Name an entry after the family (when known) and its link/address."""
    return f"{family or 'TURKOV'} ({create_link_label(data)} #{int(data[CONF_UNIT_ID])})"


async def async_validate_device(hass: HomeAssistant, data: Mapping[str, Any]) -> State:
    """Prove that the device answers and its VERSION is supported."""
    from turkov_modbus_library import TurkovVentilationDevice  # noqa: PLC0415 - kept patchable

    async with async_get_temporary_unit(
        hass,
        create_modbus_params(data),
        int(data[CONF_UNIT_ID]),
    ) as unit:
        device = TurkovVentilationDevice(unit)
        await device.async_update_state()
        return cast("State", device.state)
