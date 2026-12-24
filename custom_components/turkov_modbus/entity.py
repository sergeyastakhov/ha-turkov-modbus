"""Shared base entity for a TURKOV entry."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER

if TYPE_CHECKING:
    from homeassistant.helpers.device_registry import DeviceInfo

    from .coordinator import TurkovCoordinator


class TurkovEntity(CoordinatorEntity["TurkovCoordinator"]):
    """An entity named after the entry's device, with entry-stable identity."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TurkovCoordinator, key: str) -> None:
        """Attach the entity to the entry's device."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        state = coordinator.data
        family = state.device_family if state is not None else None
        info: DeviceInfo = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "manufacturer": MANUFACTURER,
            "model": family or MANUFACTURER,
            "name": entry.title,
        }
        if state is not None:
            version = state.version
            info["sw_version"] = f"{version // 100}.{version % 100}"
            if state.serial_number:
                info["serial_number"] = state.serial_number
        self._attr_device_info = info
