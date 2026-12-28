"""Read-only measurement and diagnostic sensors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfVolumeFlowRate,
)

from .entity import TurkovEntity

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback
    from turkov_modbus_library import State

    from . import TurkovConfigEntry
    from .coordinator import TurkovCoordinator

PARALLEL_UPDATES = 0

_TEMP = (UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE)
_PERCENT = (PERCENTAGE, None)
_AMP = (UnitOfElectricCurrent.AMPERE, SensorDeviceClass.CURRENT)
_PA = (UnitOfPressure.PA, SensorDeviceClass.PRESSURE)
_M3H = (UnitOfVolumeFlowRate.CUBIC_METERS_PER_HOUR, SensorDeviceClass.VOLUME_FLOW_RATE)


@dataclass(frozen=True, kw_only=True)
class TurkovSensorDescription(SensorEntityDescription):
    """A sensor whose value comes from a named typed input field."""

    value_fn: Callable[[State], Any]
    source_attr: str


def _measurement(
    key: str,
    source_attr: str,
    unit: str,
    device_class: SensorDeviceClass | None,
    *,
    enabled: bool = True,
) -> TurkovSensorDescription:
    """Build a measurement description with a source-field lookup."""
    return TurkovSensorDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=unit,
        device_class=device_class,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=enabled,
        source_attr=source_attr,
        value_fn=lambda state: getattr(state, source_attr),
    )


MEASUREMENTS: tuple[TurkovSensorDescription, ...] = (
    _measurement("d1", "d1", *_TEMP),
    _measurement("d2", "d2", *_TEMP),
    _measurement("d5", "d5", *_TEMP),
    _measurement("d3", "d3", *_TEMP, enabled=False),
    _measurement("d4", "d4", *_TEMP, enabled=False),
    _measurement("d7_temperature", "sht_temperature", *_TEMP, enabled=False),
    _measurement(
        "d7_humidity", "sht_humidity", PERCENTAGE, SensorDeviceClass.HUMIDITY, enabled=False
    ),
    _measurement("dr", "dr", *_TEMP, enabled=False),
    _measurement("filter", "filter_percent", *_PERCENT),
    _measurement("m1", "m1", *_PERCENT),
    _measurement("m2", "m2", *_PERCENT),
    _measurement("current_m1", "current_m1", *_AMP),
    _measurement("current_m2", "current_m2", *_AMP),
    _measurement("pa_1", "pa_1", *_PA, enabled=False),
    _measurement("pa_2", "pa_2", *_PA, enabled=False),
    _measurement("wh", "wh", *_PERCENT, enabled=False),
    _measurement("airflow_intake", "airflow_intake", *_M3H, enabled=False),
    _measurement("airflow_exhaust", "airflow_exhaust", *_M3H, enabled=False),
)

DIAGNOSTICS: tuple[TurkovSensorDescription, ...] = (
    TurkovSensorDescription(
        key="error_code",
        translation_key="error_code",
        entity_category=EntityCategory.DIAGNOSTIC,
        source_attr="error_code",
        value_fn=lambda state: state.error_code,
    ),
)

WARNINGS: TurkovSensorDescription = TurkovSensorDescription(
    key="warnings",
    translation_key="warnings",
    entity_category=EntityCategory.DIAGNOSTIC,
    source_attr="warnings",
    value_fn=lambda state: state.warnings.raw if state.warnings is not None else None,
)


def _airvalve_name(state: State) -> str | None:
    """Map the optional 2.14 air-valve state to its enum name."""
    value = getattr(state, "airvalves", None)
    if value is None or not 0 <= value < 4:
        return None
    return ("closed", "opening", "open", "closing")[value]


AIRVALVES: TurkovSensorDescription = TurkovSensorDescription(
    key="airvalves",
    translation_key="airvalves",
    device_class=SensorDeviceClass.ENUM,
    options=["closed", "opening", "open", "closing"],
    entity_registry_enabled_default=False,
    source_attr="airvalves",
    value_fn=_airvalve_name,
)

ALL_SENSORS: tuple[TurkovSensorDescription, ...] = (
    *MEASUREMENTS,
    *DIAGNOSTICS,
    WARNINGS,
    AIRVALVES,
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: TurkovConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create only the sensors present in the first State layout."""
    coordinator = entry.runtime_data
    state = coordinator.data
    async_add_entities(
        TurkovSensor(coordinator, description)
        for description in ALL_SENSORS
        if description in DIAGNOSTICS or getattr(state, description.source_attr, None) is not None
    )


class TurkovSensor(TurkovEntity, SensorEntity):
    """One measurement or diagnostic value of a TURKOV entry."""

    entity_description: TurkovSensorDescription

    def __init__(
        self,
        coordinator: TurkovCoordinator,
        description: TurkovSensorDescription,
    ) -> None:
        """Bind the sensor to its description and coordinator State."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the value from the latest successful state read."""
        return self.entity_description.value_fn(self.coordinator.data)
