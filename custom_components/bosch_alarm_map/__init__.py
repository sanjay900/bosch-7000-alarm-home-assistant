"""The Bosch Alarm integration."""

from ssl import SSLError

from bosch_alarm_map.panel import Panel

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN
from .types import BoschAlarmConfigEntry

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS: list[Platform] = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: BoschAlarmConfigEntry) -> bool:
    """Set up Bosch Alarm from a config entry."""

    panel = Panel(
        session=async_get_clientsession(hass, verify_ssl=False),
        host=entry.data[CONF_HOST],
        username=entry.data.get(CONF_USERNAME),
        password=entry.data.get(CONF_PASSWORD),
    )
    try:
        await panel.load()
        entry.async_create_background_task(
            hass, panel.subscribe_to_events(), "bosch_alarm_subscribe"
        )
    except (PermissionError, ValueError) as err:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN, translation_key="authentication_failed"
        ) from err
    except (TimeoutError, OSError, ConnectionRefusedError, SSLError) as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
        ) from err

    entry.runtime_data = panel

    device_registry = dr.async_get(hass)

    desc = panel.description
    assert desc is not None  # set by panel.load()
    panel_id = entry.unique_id or entry.entry_id

    panel_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, panel_id)},
        name=desc.friendly_name,
        manufacturer="Bosch Security Systems",
        model=desc.model_name,
        sw_version=desc.firmware_version,
    )

    # Points and outputs the panel reports as disabled are usually not
    # configured. Create their devices disabled, so their entities start
    # disabled too and come back on if the user enables the device. Only
    # done for new devices, so a user's later choice is never overridden.
    for kind, items in (("point", panel.points), ("output", panel.outputs)):
        for index, item in items.items():
            if item.enabled:
                continue
            identifier = (DOMAIN, f"{panel_id}_{kind}_{index}")
            if device_registry.async_get_device_by_identifier(
                identifier, entry.entry_id
            ):
                continue
            device_registry.async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={identifier},
                name=item.name,
                manufacturer="Bosch Security Systems",
                via_device_id=panel_device.id,
                disabled_by=dr.DeviceEntryDisabler.INTEGRATION,
            )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BoschAlarmConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
