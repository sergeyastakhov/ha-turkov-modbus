"""Problem flag for the current error code."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass

from .entity import TurkovEntity

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback
    from turkov_modbus_library import State

    from . import TurkovConfigEntry
    from .coordinator import TurkovCoordinator

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class TurkovBinarySensorDescription(BinarySensorEntityDescription):
    """A boolean flag computed from a snapshot."""

    value_fn: Callable[[State], bool | None]


def _has_error(snapshot: State) -> bool:
    """A nonzero code is a problem; zero is not."""
    code = snapshot.error_code
    return bool(code)


ERROR: TurkovBinarySensorDescription = TurkovBinarySensorDescription(
    key="error",
    translation_key="error",
    device_class=BinarySensorDeviceClass.PROBLEM,
    value_fn=_has_error,
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: TurkovConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the error flag of this entry."""
    coordinator = entry.runtime_data
    async_add_entities((TurkovBinarySensor(coordinator, ERROR),))


class TurkovBinarySensor(TurkovEntity, BinarySensorEntity):
    """One read-only binary problem flag."""

    entity_description: TurkovBinarySensorDescription

    def __init__(
        self,
        coordinator: TurkovCoordinator,
        description: TurkovBinarySensorDescription,
    ) -> None:
        """Bind the flag to its description and coordinator."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return the flag from the latest successful snapshot."""
        return self.entity_description.value_fn(self.coordinator.data)
