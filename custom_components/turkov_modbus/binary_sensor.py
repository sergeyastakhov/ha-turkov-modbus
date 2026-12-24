"""Problem flags for the current error code and documented warning bits."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
from homeassistant.const import EntityCategory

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


def _warning_is_set(snapshot: State, name: str) -> bool | None:
    """Read one documented warning bit or report it as unknown."""
    return snapshot.warnings.is_set(name) if snapshot.warnings else None


def _warning_value(name: str) -> Callable[[State], bool | None]:
    """Return a value function that reads one warning name."""

    def _value(snapshot: State) -> bool | None:
        return _warning_is_set(snapshot, name)

    return _value


ERROR: TurkovBinarySensorDescription = TurkovBinarySensorDescription(
    key="error",
    translation_key="error",
    device_class=BinarySensorDeviceClass.PROBLEM,
    value_fn=_has_error,
)


def _warning_descriptions(
    snapshot: State,
) -> tuple[TurkovBinarySensorDescription, ...]:
    """Build one disabled diagnostic flag for every documented warning bit."""
    warnings = snapshot.warnings
    if warnings is None:
        return ()
    return tuple(
        TurkovBinarySensorDescription(
            key=f"warning_{name}",
            translation_key=f"warning_{name}",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
            value_fn=_warning_value(name),
        )
        for _bit, name in warnings.names
    )


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: TurkovConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the error flag and the documented warning flags of this profile."""
    coordinator = entry.runtime_data
    descriptions = (ERROR, *_warning_descriptions(coordinator.data))
    async_add_entities(TurkovBinarySensor(coordinator, description) for description in descriptions)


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
