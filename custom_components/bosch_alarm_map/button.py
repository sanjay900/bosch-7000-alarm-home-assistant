"""Support for resetting smoke detectors on a Bosch Alarm Panel."""

import asyncio
from typing import override

from bosch_alarm_map.panel import Output, Panel

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .device_types import OutputKind, output_kind
from .entity import BoschAlarmOutputEntity
from .types import BoschAlarmConfigEntry

# How long the smoke sensor power output stays switched for a reset.
SMOKE_RESET_SECONDS = 5


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: BoschAlarmConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up reset buttons for smoke sensor power outputs."""
    panel = config_entry.runtime_data
    async_add_entities(
        SmokeResetButton(
            hass,
            panel,
            output_id,
            output,
            config_entry.unique_id or config_entry.entry_id,
            config_entry.entry_id,
        )
        for output_id, output in panel.outputs.items()
        if output_kind(output) is OutputKind.SMOKE_RESET
    )


PARALLEL_UPDATES = 1


class SmokeResetButton(BoschAlarmOutputEntity, ButtonEntity):
    """Reset latched smoke detectors by pulsing their power output."""

    _attr_translation_key = "smoke_reset"

    def __init__(
        self,
        hass: HomeAssistant,
        panel: Panel,
        output_id: int,
        output: Output,
        unique_id: str,
        config_entry_id: str,
    ) -> None:
        """Set up a smoke detector reset button."""
        super().__init__(hass, panel, output, output_id, unique_id, config_entry_id)
        self._attr_unique_id = f"{self._output_unique_id}_reset"

    @override
    async def async_press(self) -> None:
        """Switch the output on, wait, then switch it back off.

        Always switch it back off, even if the wait is cancelled, so the
        detectors are never left in reset.
        """
        await self._async_set_output(True)
        try:
            await asyncio.sleep(SMOKE_RESET_SECONDS)
        finally:
            await self._async_set_output(False)
