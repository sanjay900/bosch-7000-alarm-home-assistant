"""Base entities for the Bosch Alarm integration."""

from typing import Any, override

from bosch_alarm_map.panel import Output, Panel, Point

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .device_types import type_label


class BoschAlarmEntity(Entity):
    """A base entity for a bosch alarm panel."""

    _attr_has_entity_name = True

    def __init__(
        self, panel: Panel, unique_id: str, observe_faults: bool = False
    ) -> None:
        """Set up a entity for a bosch alarm panel."""
        if panel.description is None:
            raise ValueError("Panel description is not loaded")
        self.panel = panel
        self._observe_faults = observe_faults
        self._attr_should_poll = False
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, unique_id)},
            name=panel.description.friendly_name,
            manufacturer="Bosch Security Systems",
        )

    @override

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return self.panel.connected()

    @override

    async def async_added_to_hass(self) -> None:
        """Observe state changes."""
        self.panel.connection_status_observer.attach(self.schedule_update_ha_state)

    @override

    async def async_will_remove_from_hass(self) -> None:
        """Stop observing state changes."""
        self.panel.connection_status_observer.detach(self.schedule_update_ha_state)


class BoschAlarmAreaEntity(BoschAlarmEntity):
    """A base entity for area related entities within a bosch alarm panel."""

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        area_id: int,
        unique_id: str,
        config_entry_id: str,
        observe_alarms: bool,
        observe_ready: bool,
        observe_status: bool,
    ) -> None:
        """Set up a area related entity for a bosch alarm panel."""
        super().__init__(panel, unique_id)
        self._area_id = area_id
        self._area_unique_id = f"{unique_id}_area_{area_id}"
        self._observe_alarms = observe_alarms
        self._observe_ready = observe_ready
        self._observe_status = observe_status
        self._area = panel.areas[area_id]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._area_unique_id)},
            name=self._area.area_name,
            manufacturer="Bosch Security Systems",
            via_device_id=dr.async_get_device_id_by_identifier(
                hass, (DOMAIN, unique_id), config_entry_id=config_entry_id
            ),
        )

    @override

    async def async_added_to_hass(self) -> None:
        """Observe state changes."""
        await super().async_added_to_hass()
        if self._observe_alarms:
            self._area.alarm_observer.attach(self.schedule_update_ha_state)
        if self._observe_ready:
            self._area.ready_observer.attach(self.schedule_update_ha_state)
        if self._observe_status:
            self._area.status_observer.attach(self.schedule_update_ha_state)

    @override

    async def async_will_remove_from_hass(self) -> None:
        """Stop observing state changes."""
        await super().async_will_remove_from_hass()
        if self._observe_alarms:
            self._area.alarm_observer.detach(self.schedule_update_ha_state)
        if self._observe_ready:
            self._area.ready_observer.detach(self.schedule_update_ha_state)
        if self._observe_status:
            self._area.status_observer.detach(self.schedule_update_ha_state)


class BoschAlarmPointEntity(BoschAlarmEntity):
    """A base entity for point related entities within a bosch alarm panel."""

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        point_id: int,
        point: Point,
        unique_id: str,
        config_entry_id: str,
    ) -> None:
        """Set up a point related entity for a bosch alarm panel."""
        super().__init__(panel, unique_id)
        self._point_id = point_id
        self._point_unique_id = f"{unique_id}_point_{point_id}"
        self._point = point
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._point_unique_id)},
            name=self._point.name,
            manufacturer="Bosch Security Systems",
            via_device_id=dr.async_get_device_id_by_identifier(
                hass, (DOMAIN, unique_id), config_entry_id=config_entry_id
            ),
        )

    @override

    async def async_added_to_hass(self) -> None:
        """Observe state changes."""
        await super().async_added_to_hass()
        self._point.status_observer.attach(self.schedule_update_ha_state)

    @override

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the zone type configured on the panel."""
        return {"zone_type": type_label(self._point)}

    @override

    async def async_will_remove_from_hass(self) -> None:
        """Stop observing state changes."""
        await super().async_will_remove_from_hass()
        self._point.status_observer.detach(self.schedule_update_ha_state)


class BoschAlarmOutputEntity(BoschAlarmEntity):
    """A base entity for output related entities within a bosch alarm panel."""

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        output: Output,
        output_id: int,
        unique_id: str,
        config_entry_id: str,
    ) -> None:
        """Set up a output related entity for a bosch alarm panel."""
        super().__init__(panel, unique_id)
        self._output_id = output_id
        self._output = output
        self._output_unique_id = f"{unique_id}_output_{output_id}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._output_unique_id)},
            name=self._output.name,
            manufacturer="Bosch Security Systems",
            via_device_id=dr.async_get_device_id_by_identifier(
                hass, (DOMAIN, unique_id), config_entry_id=config_entry_id
            ),
        )

    @override

    async def async_added_to_hass(self) -> None:
        """Observe state changes."""
        await super().async_added_to_hass()
        self._output.status_observer.attach(self.schedule_update_ha_state)

    @override

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the output event type configured on the panel."""
        return {"output_type": type_label(self._output)}

    async def _async_set_output(self, on: bool) -> None:
        """Turn this output on or off, raising if the panel refuses."""
        resp = await self.panel.set_output_state(self._output, on)
        if resp.get("status") != "OK":
            raise HomeAssistantError(resp.get("info", str(resp)))

    @override

    async def async_will_remove_from_hass(self) -> None:
        """Stop observing state changes."""
        await super().async_will_remove_from_hass()
        self._output.status_observer.detach(self.schedule_update_ha_state)
