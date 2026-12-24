"""Temtop sensors.

Derived from JohnJocoo/hacs-temtop (Apache-2.0), modified. See NOTICE.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfDensity,
    UnitOfRatio,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import TemtopConfigEntry, TemtopCoordinator
from .protocol import Model, Reading

PARALLEL_UPDATES = 0

# The monitor only reports 0 to 4 bars. One bar maps to 10 % so that low battery
# alerts fire before it dies.
BARS_TO_PERCENT = {0: 0, 1: 10, 2: 50, 3: 75, 4: 100}


@dataclass(frozen=True, kw_only=True)
class TemtopSensorDescription(SensorEntityDescription):
    """Sensor description with its value."""

    value_fn: Callable[[Reading], StateType]
    models: tuple[Model, ...] = (Model.M10_PLUS, Model.C10)


SENSORS = (
    TemtopSensorDescription(
        key="co2",
        device_class=SensorDeviceClass.CO2,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfRatio.PARTS_PER_MILLION,
        value_fn=lambda r: r.co2,
    ),
    TemtopSensorDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        value_fn=lambda r: r.temperature,
    ),
    TemtopSensorDescription(
        key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda r: r.humidity,
    ),
    TemtopSensorDescription(
        key="pm25",
        device_class=SensorDeviceClass.PM25,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        models=(Model.M10_PLUS,),
        value_fn=lambda r: r.pm25,
    ),
    TemtopSensorDescription(
        key="aqi",
        device_class=SensorDeviceClass.AQI,
        state_class=SensorStateClass.MEASUREMENT,
        models=(Model.M10_PLUS,),
        value_fn=lambda r: r.aqi,
    ),
    TemtopSensorDescription(
        key="tvoc",
        translation_key="tvoc",
        device_class=SensorDeviceClass.VOLATILE_ORGANIC_COMPOUNDS_PARTS,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfRatio.PARTS_PER_BILLION,
        models=(Model.M10_PLUS,),
        value_fn=lambda r: r.tvoc,
    ),
    TemtopSensorDescription(
        key="battery",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda r: BARS_TO_PERCENT.get(r.battery_bars),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TemtopConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors this model has."""
    coordinator = entry.runtime_data
    async_add_entities(
        TemtopSensor(coordinator, description)
        for description in SENSORS
        if coordinator.model in description.models
    )


class TemtopSensor(CoordinatorEntity[TemtopCoordinator], SensorEntity):
    """One value of a reading."""

    _attr_has_entity_name = True
    entity_description: TemtopSensorDescription

    def __init__(
        self, coordinator: TemtopCoordinator, description: TemtopSensorDescription
    ) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.address}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def available(self) -> bool:
        """Ride out failed reads while the last good one is recent."""
        return super().available or self.coordinator.has_recent_reading

    @property
    def native_value(self) -> StateType:
        """Return the value."""
        return self.entity_description.value_fn(self.coordinator.data)
