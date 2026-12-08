"""Support for Bosch Alarm Panel binary sensors."""

from typing import override

from bosch_alarm_map.models.point_list import Point
from bosch_alarm_map.panel import Output, Panel

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device_types import (
    OutputKind,
    output_kind,
    output_sensor_info,
    point_device_class,
)
from .entity import (
    BoschAlarmAreaEntity,
    BoschAlarmOutputEntity,
    BoschAlarmPointEntity,
)
from .types import BoschAlarmConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: BoschAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensors for points, area readiness and panel-driven outputs."""
    panel = config_entry.runtime_data

    entities: list[BinarySensorEntity] = [
        PointSensor(
            hass,
            panel,
            point,
            point_id,
            config_entry.unique_id or config_entry.entry_id,
            config_entry.entry_id,
        )
        for point_id, point in panel.points.items()
    ]

    entities.extend(
        AreaReadyToArmSensor(
            hass,
            panel,
            area_id,
            config_entry.unique_id or config_entry.entry_id,
            config_entry.entry_id,
            "away",
        )
        for area_id in panel.areas
    )

    entities.extend(
        OutputSensor(
            hass,
            panel,
            output_id,
            output,
            config_entry.unique_id or config_entry.entry_id,
            config_entry.entry_id,
        )
        for output_id, output in panel.outputs.items()
        if output_kind(output) is OutputKind.SENSOR
    )
    async_add_entities(entities)


PARALLEL_UPDATES = 0


class AreaReadyToArmSensor(BoschAlarmAreaEntity, BinarySensorEntity):
    """A binary sensor entity showing if a panel is ready to arm."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        area_id: int,
        unique_id: str,
        config_entry_id: str,
        arm_type: str,
    ) -> None:
        """Set up a binary sensor entity for the arming status in a bosch alarm panel."""
        super().__init__(
            hass, panel, area_id, unique_id, config_entry_id, False, False, True
        )
        self.panel = panel
        self._arm_type = arm_type
        self._attr_translation_key = f"area_ready_to_arm_{arm_type}"
        self._attr_unique_id = f"{self._area_unique_id}_ready_to_arm_{arm_type}"

    @override

    @property
    def is_on(self) -> bool:
        """Return if this panel is ready to arm."""
        return self._area.ready_to_arm


class PointSensor(BoschAlarmPointEntity, BinarySensorEntity):
    """A binary sensor entity for a point in a bosch alarm panel."""

    _attr_name = None

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        point: Point,
        point_id: int,
        unique_id: str,
        config_entry_id: str,
    ) -> None:
        """Set up a binary sensor entity for a point in a bosch alarm panel."""
        super().__init__(hass, panel, point_id, point, unique_id, config_entry_id)
        self._point = point
        self._attr_unique_id = self._point_unique_id
        self._attr_device_class = point_device_class(point)

    @override

    @property
    def is_on(self) -> bool:
        """Return if this point sensor is on."""
        return self._point.active


class OutputSensor(BoschAlarmOutputEntity, BinarySensorEntity):
    """A binary sensor for an output the panel drives itself, such as a trouble indicator."""

    _attr_name = None

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        output_id: int,
        output: Output,
        unique_id: str,
        config_entry_id: str,
    ) -> None:
        """Set up a binary sensor for a panel-driven output."""
        super().__init__(hass, panel, output, output_id, unique_id, config_entry_id)
        self._attr_unique_id = self._output_unique_id
        info = output_sensor_info(output)
        self._attr_device_class = info.device_class
        self._attr_entity_category = info.entity_category
        self._attr_entity_registry_enabled_default = info.enabled_default

    @override

    @property
    def is_on(self) -> bool:
        """Return if the output is on."""
        return self._output.on
