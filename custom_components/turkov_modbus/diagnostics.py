"""Downloadable diagnostics for a TURKOV entry and its device."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_DEVICE, CONF_HOST, CONF_PORT
from modbus_connection import ModbusError
from turkov_modbus_library import ProtocolDecodeError
from turkov_modbus_library import __version__ as library_version

from .const import INTEGRATION_VERSION, REDACTED_CONNECTION_KEYS

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import DeviceEntry
    from turkov_modbus_library import FirmwareProfile, State

    from . import TurkovConfigEntry

REDACTED = "**REDACTED**"


def _redacted_title(entry: TurkovConfigEntry) -> str:
    """Hide the link inside the entry title as well as inside entry.data."""
    title = entry.title
    host = entry.data.get(CONF_HOST)
    port = entry.data.get(CONF_PORT)
    endpoint = f"{host}:{port}" if host is not None and port is not None else None
    for value in (endpoint, entry.data.get(CONF_DEVICE), host):
        if value:
            title = title.replace(str(value), REDACTED)
    return title


def _raw_with_serial_redacted(
    raw: Mapping[str, Mapping[int, int | bool]],
    profile: FirmwareProfile,
) -> dict[str, dict[str, int | bool | str]]:
    """Keep the protocol dump readable while hiding serial-number registers."""
    serial_addresses = set(profile.serial_addresses)
    result: dict[str, dict[str, int | bool | str]] = {"input": {}, "holding": {}}
    for space, values in raw.items():
        for address, value in values.items():
            key = f"0x{address:04X}"
            result.setdefault(space, {})[key] = (
                REDACTED if space == "input" and address in serial_addresses else value
            )
    return result


def _state_values(state: State) -> dict[str, Any]:
    """Serialize the public typed State Component without a DTO layer."""
    values: dict[str, Any] = {name: getattr(state, name) for name in state.declared_fields}
    values["device_family"] = state.device_family
    values["error_name"] = state.error_name
    try:
        values["serial_number"] = state.serial_number
    except ProtocolDecodeError:
        values["serial_number"] = None
    values["serial_number"] = REDACTED if values["serial_number"] else None
    return values


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001
    entry: TurkovConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics from the coordinator's last-known State and Settings."""
    coordinator = entry.runtime_data
    device = coordinator.device
    state = cast("State | None", coordinator.data)
    settings = device.settings

    raw: Mapping[str, Mapping[int, int | bool]] | None = None
    raw_error: str | None = None
    try:
        raw = await device.async_read_raw(("state", "settings"))
    except ModbusError as err:
        raw_error = f"{type(err).__name__}: {err}"

    settings_values = (
        {spec.name: getattr(settings, spec.name) for spec in settings.setting_specs}
        if settings is not None
        else None
    )
    connection = dict(entry.data)
    payload: dict[str, Any] = {
        "entry": connection,
        "entry_title": _redacted_title(entry),
        "versions": {
            "integration": INTEGRATION_VERSION,
            "library": library_version,
            "firmware": (
                f"{state.version // 100}.{state.version % 100}"
                if state is not None and state.version is not None
                else None
            ),
        },
        "profile": device.profile.key if state is not None else None,
        "last_update_success": coordinator.last_update_success,
        "fresh_data_available": coordinator.last_update_success and state is not None,
        "last_error": coordinator.last_error,
        "state": _state_values(state) if state is not None else None,
        "settings": settings_values,
        "raw": None,
        "raw_error": raw_error,
    }
    if raw is not None and state is not None:
        payload["raw"] = _raw_with_serial_redacted(raw, device.profile)
    return async_redact_data(
        payload,
        set(REDACTED_CONNECTION_KEYS) | {CONF_DEVICE, CONF_HOST, CONF_PORT},
    )


async def async_get_device_diagnostics(
    hass: HomeAssistant,
    device: DeviceEntry,  # noqa: ARG001
    entry: ConfigEntry[Any],
) -> dict[str, Any]:
    """Return the same diagnostics for a device lookup."""
    return await async_get_config_entry_diagnostics(hass, entry)
