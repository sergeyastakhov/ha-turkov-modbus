"""Polling tolerance, availability and recovery."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.entity_registry import async_get as async_get_entity_registry
from modbus_connection import ModbusTimeoutError

from custom_components.turkov_modbus.const import DOMAIN, MAX_CONSECUTIVE_FAILURES

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from modbus_connection.mock import MockModbusUnit
    from pytest_homeassistant_custom_component.common import MockConfigEntry


def _entity_id(hass: HomeAssistant, entry: MockConfigEntry, key: str) -> str:
    """Look up a sensor id through the entity registry."""
    found = async_get_entity_registry(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert found is not None
    return found


def _event_kinds(unit: MockModbusUnit, start: int) -> list[str]:
    """Return the register space of each read event since ``start``."""
    return [event.register_type for event in unit.read_events[start:]]


async def test_three_failures_make_entities_unavailable_and_recover(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    mock_unit: MockModbusUnit,
) -> None:
    """Short frame loss is tolerated; three misses hide entities until recovery."""
    coordinator = loaded_entry.runtime_data
    entity_id = _entity_id(hass, loaded_entry, "d1")
    assert hass.states.get(entity_id).state == "4.9"  # type: ignore[union-attr]

    mock_unit.fail_requests(ModbusTimeoutError())
    for _ in range(MAX_CONSECUTIVE_FAILURES - 1):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert coordinator.last_update_success is True
        assert hass.states.get(entity_id).state == "4.9"  # type: ignore[union-attr]

    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.last_update_success is False
    assert hass.states.get(entity_id).state == "unavailable"
    assert coordinator.last_error is not None
    assert "ModbusTimeoutError" in coordinator.last_error

    mock_unit.fail_requests(None)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.last_update_success is True
    assert hass.states.get(entity_id).state == "4.9"  # type: ignore[union-attr]


async def test_settings_are_polled_once_per_four_state_polls(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    mock_unit: MockModbusUnit,
) -> None:
    """Settings are read at startup and then once per four State polls."""
    coordinator = loaded_entry.runtime_data
    start = len(mock_unit.read_events)
    for _ in range(3):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    assert "holding" not in _event_kinds(mock_unit, start)

    start = len(mock_unit.read_events)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert "holding" in _event_kinds(mock_unit, start)
    assert "input" in _event_kinds(mock_unit, start)


async def test_settings_failure_does_not_fail_the_state_poll(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    mock_unit: MockModbusUnit,
) -> None:
    """A failed periodic Settings read is logged without hiding fresh State data."""
    coordinator = loaded_entry.runtime_data
    mock_unit.fail_read(
        0x0001,
        ModbusTimeoutError("settings timeout"),
        register_type="holding",
    )
    for _ in range(4):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    assert coordinator.last_update_success is True
    assert coordinator.data is not None
    assert coordinator.data.d1 == 4.9
    assert coordinator.last_error is not None
    assert "ModbusTimeoutError" in coordinator.last_error
