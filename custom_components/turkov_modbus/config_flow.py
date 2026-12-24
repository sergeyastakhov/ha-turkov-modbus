"""UI setup and reconfiguration for a TURKOV ventilation unit."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_DEVICE, CONF_HOST, CONF_PORT
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    SerialPortSelector,
    TextSelector,
)
from modbus_connection import ModbusConnectionError, ModbusError
from probatio import Schema
from turkov_modbus_library import TurkovError, UnsupportedFirmwareError

from .const import (
    CONF_BAUDRATE,
    CONF_PARITY,
    CONF_STOPBITS,
    CONF_TYPE,
    CONF_UNIT_ID,
    DEFAULT_BAUDRATE,
    DEFAULT_PARITY,
    DEFAULT_STOPBITS,
    DEFAULT_TCP_PORT,
    DEFAULT_UNIT_ID,
    DOMAIN,
    SUPPORTED_BAUDRATES,
    SUPPORTED_PARITIES,
    SUPPORTED_STOPBITS,
    TYPE_SERIAL,
    TYPE_TCP,
    UNIT_ID_MAX,
    UNIT_ID_MIN,
)
from .helpers import (
    async_validate_device,
    create_link_label,
    create_title,
    create_unique_id,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


def _number(minimum: int, maximum: int) -> probatio.All[int]:
    """A boxed number with hard bounds, returned as an int."""
    return probatio.All(
        NumberSelector(NumberSelectorConfig(mode=NumberSelectorMode.BOX, min=minimum, max=maximum)),
        probatio.Coerce(int),
    )


def _select(options: list[str]) -> SelectSelector:
    """A dropdown of the given values."""
    return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))


def _serial_schema() -> Schema:
    """Collect the RTU link and the bus address."""
    return Schema(
        {
            probatio.Required(CONF_DEVICE): SerialPortSelector(),
            probatio.Required(CONF_BAUDRATE, default=str(DEFAULT_BAUDRATE)): probatio.All(
                probatio.Coerce(str),
                _select([str(rate) for rate in SUPPORTED_BAUDRATES]),
                probatio.Coerce(int),
            ),
            probatio.Required(CONF_PARITY, default=DEFAULT_PARITY): _select(
                list(SUPPORTED_PARITIES)
            ),
            probatio.Required(CONF_STOPBITS, default=str(DEFAULT_STOPBITS)): probatio.All(
                probatio.Coerce(str),
                _select([str(bits) for bits in SUPPORTED_STOPBITS]),
                probatio.Coerce(int),
            ),
            probatio.Required(CONF_UNIT_ID, default=DEFAULT_UNIT_ID): _number(
                UNIT_ID_MIN, UNIT_ID_MAX
            ),
        }
    )


def _tcp_schema() -> Schema:
    """Collect the TCP gateway link and the bus address."""
    return Schema(
        {
            probatio.Required(CONF_HOST): TextSelector(),
            probatio.Required(CONF_PORT, default=DEFAULT_TCP_PORT): _number(1, 65535),
            probatio.Required(CONF_UNIT_ID, default=DEFAULT_UNIT_ID): _number(
                UNIT_ID_MIN, UNIT_ID_MAX
            ),
        }
    )


def _schema_for(transport: str) -> Schema:
    """Return the form schema of one transport."""
    return _serial_schema() if transport == TYPE_SERIAL else _tcp_schema()


def _error_key(err: Exception) -> str:
    """Map a validation failure to a translation key."""
    if isinstance(err, UnsupportedFirmwareError):
        return "unsupported_firmware"
    if isinstance(err, HomeAssistantError):
        return "connection_conflict"
    if isinstance(err, ModbusConnectionError):
        return "cannot_open_link"
    if isinstance(err, ModbusError):
        return "cannot_connect"
    if isinstance(err, TurkovError):
        return "invalid_response"
    return "unknown"


class TurkovConfigFlow(ConfigFlow, domain=DOMAIN):
    """Configure one TURKOV unit through the serial link or a TCP gateway."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,  # noqa: ARG002
    ) -> ConfigFlowResult:
        """Ask whether the unit is reached over a serial port or a network gateway."""
        return self.async_show_menu(
            step_id="user",
            menu_options=[TYPE_SERIAL, TYPE_TCP],
        )

    async def async_step_serial(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Collect the serial link of a new entry."""
        return await self._async_step_link(TYPE_SERIAL, user_input)

    async def async_step_tcp(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Collect the TCP link of a new entry."""
        return await self._async_step_link(TYPE_TCP, user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the link of an existing entry without replacing it."""
        entry = self._get_reconfigure_entry()
        return await self._async_step_link(str(entry.data[CONF_TYPE]), user_input, entry=entry)

    def _build_data(self, transport: str, user_input: Mapping[str, Any]) -> dict[str, Any]:
        """Normalise form values into JSON-serialisable entry data."""
        data: dict[str, Any] = {
            CONF_TYPE: transport,
            CONF_UNIT_ID: int(user_input[CONF_UNIT_ID]),
        }
        if transport == TYPE_SERIAL:
            data.update(
                {
                    CONF_DEVICE: str(user_input[CONF_DEVICE]),
                    CONF_BAUDRATE: int(user_input[CONF_BAUDRATE]),
                    CONF_PARITY: str(user_input[CONF_PARITY]).upper(),
                    CONF_STOPBITS: int(user_input[CONF_STOPBITS]),
                }
            )
        else:
            data.update(
                {
                    CONF_HOST: str(user_input[CONF_HOST]),
                    CONF_PORT: int(user_input[CONF_PORT]),
                }
            )
        return data

    async def _async_step_link(
        self,
        transport: str,
        user_input: dict[str, Any] | None,
        *,
        entry: ConfigEntry | None = None,
    ) -> ConfigFlowResult:
        """Validate the link and create or update an entry."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            data = self._build_data(transport, user_input)
            unit = int(data[CONF_UNIT_ID])
            unique_id = create_unique_id(data)
            if entry is None:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
            else:
                for other in self.hass.config_entries.async_entries(DOMAIN):
                    if other.entry_id != entry.entry_id and other.unique_id == unique_id:
                        return self.async_abort(reason="already_configured")
                await self.async_set_unique_id(unique_id)
            placeholders = {
                "link": create_link_label(data),
                "address": str(unit),
            }
            try:
                state = await async_validate_device(self.hass, data)
            except (ModbusError, TurkovError, HomeAssistantError) as err:
                errors["base"] = _error_key(err)
            else:
                title = create_title(state.device_family, data)
                if entry is not None:
                    return self.async_update_reload_and_abort(
                        entry,
                        data=data,
                        unique_id=unique_id,
                        title=title,
                    )
                return self.async_create_entry(title=title, data=data)

        schema = _schema_for(transport)
        suggested_schema = (
            schema
            if user_input is None
            else self.add_suggested_values_to_schema(schema, user_input)
        )
        return self.async_show_form(
            step_id="reconfigure" if entry is not None else transport,
            data_schema=suggested_schema,
            errors=errors,
            description_placeholders=placeholders or None,
        )
