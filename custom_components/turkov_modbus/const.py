"""Constants of the TURKOV Modbus integration."""

from __future__ import annotations

from typing import Final

from homeassistant.const import Platform

DOMAIN: Final = "turkov_modbus"
NAME: Final = "TURKOV Modbus"
MANUFACTURER: Final = "TURKOV"
INTEGRATION_VERSION: Final = "0.1.0"

CONF_TYPE: Final = "type"
CONF_BAUDRATE: Final = "baudrate"
CONF_PARITY: Final = "parity"
CONF_STOPBITS: Final = "stopbits"
CONF_UNIT_ID: Final = "unit_id"

TYPE_SERIAL: Final = "serial"
TYPE_TCP: Final = "tcp"

DEFAULT_BAUDRATE: Final = 9600
DEFAULT_PARITY: Final = "N"
DEFAULT_STOPBITS: Final = 1
DEFAULT_TCP_PORT: Final = 502
DEFAULT_UNIT_ID: Final = 1
UNIT_ID_MIN: Final = 1
UNIT_ID_MAX: Final = 247

SUPPORTED_BAUDRATES: Final = (9600, 19200, 38400, 57600, 115200)
SUPPORTED_PARITIES: Final = ("N", "E", "O")
SUPPORTED_STOPBITS: Final = (1, 2)

SCAN_INTERVAL: Final = 15
SETTINGS_EVERY: Final = 4
MAX_CONSECUTIVE_FAILURES: Final = 3

PLATFORMS: Final[list[Platform]] = [Platform.SENSOR, Platform.BINARY_SENSOR]

#: Keys copied from the connection data that must not appear in diagnostics.
REDACTED_CONNECTION_KEYS: Final = frozenset(
    {
        "device",
        "host",
        "port",
        "serial_number",
    }
)
