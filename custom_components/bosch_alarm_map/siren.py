"""Support for Bosch Alarm Panel siren and strobe outputs."""

from typing import Any, override

from bosch_alarm_map.panel import Output, Panel

from homeassistant.components.siren import SirenEntity, SirenEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device_types import OutputKind, output_kind
from .entity import BoschAlarmOutputEntity
from .types import BoschAlarmConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: BoschAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up siren entities for audible and strobe outputs."""
    panel = config_entry.runtime_data
    async_add_entities(
        PanelSirenEntity(
            hass,
            panel,
            output_id,
            output,
            config_entry.unique_id or config_entry.entry_id,
            config_entry.entry_id,
        )
        for output_id, output in panel.outputs.items()
        if output_kind(output) is OutputKind.SIREN
    )


PARALLEL_UPDATES = 0


class PanelSirenEntity(BoschAlarmOutputEntity, SirenEntity):
    """A siren or strobe output on a bosch alarm panel."""

    _attr_name = None
    _attr_supported_features = SirenEntityFeature.TURN_ON | SirenEntityFeature.TURN_OFF

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        output_id: int,
        output: Output,
        unique_id: str,
        config_entry_id: str,
    ) -> None:
        """Set up a siren entity for a bosch alarm panel output."""
        super().__init__(hass, panel, output, output_id, unique_id, config_entry_id)
        self._attr_unique_id = self._output_unique_id

    @override

    @property
    def is_on(self) -> bool:
        """Return if the siren is sounding."""
        return self._output.on

    @override

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Sound the siren."""
        await self._async_set_output(True)

    @override

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Silence the siren."""
        await self._async_set_output(False)
