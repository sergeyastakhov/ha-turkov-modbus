"""Read-only sensors, problem flags and profile-dependent entity creation."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.turkov_modbus.const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry


def _entity_id(hass: HomeAssistant, entry: MockConfigEntry, platform: str, key: str) -> str | None:
    """Find one entity by its stable unique id."""
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")


def _issue(hass: HomeAssistant, entry: MockConfigEntry, suffix: str):
    """Return one issue created for this config entry."""
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{entry.entry_id}_{suffix}")


def _issue_suffixes(hass: HomeAssistant, entry: MockConfigEntry) -> set[str]:
    """Return suffixes of all issues owned by this config entry."""
    prefix = f"{entry.entry_id}_"
    return {
        issue_id.removeprefix(prefix)
        for domain, issue_id in ir.async_get(hass).issues
        if domain == DOMAIN and issue_id.startswith(prefix)
    }


async def test_measurement_sensors_and_units(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The live-shaped 2.13 snapshot appears with the documented units."""
    checks = {
        "d1": "4.9",
        "d2": "16.0",
        "d5": "20.0",
        "filter": "4",
        "m1": "25",
        "m2": "23",
        "current_m1": "0.17",
        "current_m2": "0.16",
    }
    for key, expected in checks.items():
        entity_id = _entity_id(hass, loaded_entry, "sensor", key)
        assert entity_id is not None
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == expected
    humidity_id = _entity_id(hass, loaded_entry, "sensor", "d7_humidity")
    assert humidity_id is not None
    assert hass.states.get(humidity_id) is None  # disabled by default


async def test_optional_sensors_are_disabled_or_absent(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """2.13 has DR and a warning mask but no airflow/air-valve or warning flags."""
    registry = er.async_get(hass)
    dr = _entity_id(hass, loaded_entry, "sensor", "dr")
    assert dr is not None
    assert registry.async_get(dr).disabled_by is not None  # type: ignore[union-attr]
    assert _entity_id(hass, loaded_entry, "sensor", "airflow_intake") is None
    assert _entity_id(hass, loaded_entry, "sensor", "airvalves") is None
    warnings = _entity_id(hass, loaded_entry, "sensor", "warnings")
    assert warnings is not None
    assert hass.states.get(warnings).state == "0"  # type: ignore[union-attr]
    assert registry.async_get(warnings).disabled_by is None  # type: ignore[union-attr]
    assert _entity_id(hass, loaded_entry, "binary_sensor", "warning_external_signal") is None


async def test_error_flag_and_code_are_available(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """ERROR=0 shows as a normal problem flag, diagnostics and no repair."""
    error_id = _entity_id(hass, loaded_entry, "binary_sensor", "error")
    assert error_id is not None
    assert hass.states.get(error_id).state == "off"  # type: ignore[union-attr]
    code_id = _entity_id(hass, loaded_entry, "sensor", "error_code")
    assert code_id is not None
    state = hass.states.get(code_id)
    assert state is not None
    assert state.state == "0"
    assert _entity_id(hass, loaded_entry, "sensor", "error_name") is None
    assert _issue_suffixes(hass, loaded_entry) == set()
    record = er.async_get(hass).async_get(code_id)
    assert record is not None
    assert record.entity_category == "diagnostic"


async def test_214_adds_airflow_and_airvalves(
    hass: HomeAssistant, mock_unit: object, mock_entry: MockConfigEntry
) -> None:
    """A 2.14 unit creates the optional airflow and air-valve sensors."""
    mock_unit.input[0x0100] = 214  # type: ignore[attr-defined]
    for address in (0x012C, 0x012D, 0x012E):
        mock_unit.input[address] = 0  # type: ignore[attr-defined]
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert _entity_id(hass, mock_entry, "sensor", "airflow_intake") is not None
    assert _entity_id(hass, mock_entry, "sensor", "airvalves") is not None
    assert _entity_id(hass, mock_entry, "sensor", "airflow_exhaust") is not None


async def test_device_card_uses_live_version_and_family(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    """The device card carries manufacturer, family and firmware version."""
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, loaded_entry.entry_id), loaded_entry.entry_id
    )
    assert device is not None
    assert device.manufacturer == "TURKOV"
    assert device.model == "Zenit"
    assert device.sw_version == "2.13"
    assert device.serial_number == "260300094"


async def test_unknown_error_code_is_still_a_problem(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    mock_unit: object,
) -> None:
    """An undocumented nonzero ERROR code turns the flag and repair on."""
    mock_unit.input[0x0107] = 250  # type: ignore[attr-defined]
    await loaded_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    error_id = _entity_id(hass, loaded_entry, "binary_sensor", "error")
    code_id = _entity_id(hass, loaded_entry, "sensor", "error_code")
    assert error_id is not None
    assert code_id is not None
    assert hass.states.get(error_id).state == "on"  # type: ignore[union-attr]
    assert hass.states.get(code_id).state == "250"  # type: ignore[union-attr]
    assert _entity_id(hass, loaded_entry, "sensor", "error_name") is None
    issue = _issue(hass, loaded_entry, "error")
    assert issue is not None
    assert issue.active is True
    assert issue.translation_key == "error_active"
    assert issue.translation_placeholders == {
        "name": loaded_entry.title,
        "code": "250",
        "error_name": "unknown",
    }


async def test_known_error_code_repair_and_clears_when_error_goes(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    mock_unit: object,
) -> None:
    """A known ERROR code creates a repair with its label; code 0 removes it."""
    mock_unit.input[0x0107] = 2  # type: ignore[attr-defined]
    await loaded_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    code_id = _entity_id(hass, loaded_entry, "sensor", "error_code")
    assert code_id is not None
    assert hass.states.get(code_id).state == "2"  # type: ignore[union-attr]
    issue = _issue(hass, loaded_entry, "error")
    assert issue is not None
    assert issue.translation_key == "error_active"
    assert issue.translation_placeholders == {
        "name": loaded_entry.title,
        "code": "2",
        "error_name": "FTR",
    }
    mock_unit.input[0x0107] = 0  # type: ignore[attr-defined]
    await loaded_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert _issue(hass, loaded_entry, "error") is None


async def test_warning_mask_creates_and_clears_repairs(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    mock_unit: object,
) -> None:
    """One warning bitmask sensor drives repairs, which clear with their bits."""
    mock_unit.input[0x012A] = (1 << 0) | (1 << 8)  # type: ignore[attr-defined]
    await loaded_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    sensor_id = _entity_id(hass, loaded_entry, "sensor", "warnings")
    assert sensor_id is not None
    assert hass.states.get(sensor_id).state == "257"  # type: ignore[union-attr]
    assert _issue_suffixes(hass, loaded_entry) == {
        "warning_external_signal",
        "warning_disbalance_low_outdoor_temperature",
    }
    external = _issue(hass, loaded_entry, "warning_external_signal")
    assert external is not None
    assert external.translation_key == "warning_external_signal"
    assert external.translation_placeholders == {
        "name": loaded_entry.title,
        "bit": "0",
    }

    mock_unit.input[0x012A] = 0  # type: ignore[attr-defined]
    await loaded_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(sensor_id).state == "0"  # type: ignore[union-attr]
    assert _issue_suffixes(hass, loaded_entry) == set()


async def test_unknown_warning_bit_stays_in_mask_without_repair(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    mock_unit: object,
) -> None:
    """Undocumented warning bits are preserved but do not invent an issue."""
    mock_unit.input[0x012A] = 1 << 15  # type: ignore[attr-defined]
    await loaded_entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    sensor_id = _entity_id(hass, loaded_entry, "sensor", "warnings")
    assert sensor_id is not None
    assert hass.states.get(sensor_id).state == str(1 << 15)  # type: ignore[union-attr]
    assert _issue_suffixes(hass, loaded_entry) == set()


async def test_212_has_no_warning_or_214_entities(
    hass: HomeAssistant, mock_unit: object, mock_entry: MockConfigEntry
) -> None:
    """A pre-2.13 profile creates neither a warning mask nor 2.14 sensors."""
    mock_unit.input[0x0100] = 212  # type: ignore[attr-defined]
    mock_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()
    assert _entity_id(hass, mock_entry, "sensor", "warnings") is None
    assert _entity_id(hass, mock_entry, "binary_sensor", "warning_external_signal") is None
    assert _entity_id(hass, mock_entry, "sensor", "airflow_intake") is None
    assert _entity_id(hass, mock_entry, "sensor", "airvalves") is None
    assert _entity_id(hass, mock_entry, "sensor", "dr") is None
