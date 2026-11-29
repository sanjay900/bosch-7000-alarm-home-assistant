"""Support for Bosch Alarm Panel outputs and doors as switches."""

from typing import Any, override

from bosch_alarm_map.panel import Output, Panel

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import BoschAlarmOutputEntity
from .types import BoschAlarmConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: BoschAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up switch entities for outputs."""

    panel = config_entry.runtime_data
    entities: list[SwitchEntity] = [
        PanelOutputEntity(
            hass,
            panel,
            output_id,
            output,
            config_entry.unique_id or config_entry.entry_id,
            config_entry.entry_id,
        )
        for output_id, output in panel.outputs.items()
    ]

    async_add_entities(entities)


PARALLEL_UPDATES = 0


class PanelOutputEntity(BoschAlarmOutputEntity, SwitchEntity):
    """An output entity for a bosch alarm panel."""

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
        """Set up an output entity for a bosch alarm panel."""
        super().__init__(hass, panel, output, output_id, unique_id, config_entry_id)
        self._attr_unique_id = self._output_unique_id
        self._output = output

    @override

    @property
    def is_on(self) -> bool:
        """Check if this entity is on."""
        return self._output.on

    @override

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on this output."""
        resp = await self.panel.set_output_state(self._output, True)
        if resp.get("status") != "OK":
            raise HomeAssistantError(resp.get("info", str(resp)))

    @override

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off this output."""
        resp = await self.panel.set_output_state(self._output, False)
        if resp.get("status") != "OK":
            raise HomeAssistantError(resp.get("info", str(resp)))
