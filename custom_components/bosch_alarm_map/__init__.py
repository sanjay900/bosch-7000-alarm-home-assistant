"""The Bosch Alarm integration."""

from ssl import SSLError

from aiohttp import ClientError, ClientResponseError
from bosch_alarm_map.panel import Output, Panel, Point

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN
from .device_types import OutputKind, output_kind
from .types import BoschAlarmConfigEntry

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS: list[Platform] = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SIREN,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: BoschAlarmConfigEntry) -> None:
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
    except ClientResponseError as err:
        if err.status in (401, 403):
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="authentication_failed"
            ) from err
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
        ) from err
    except (PermissionError, ValueError) as err:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN, translation_key="authentication_failed"
        ) from err
    except (ClientError, TimeoutError, OSError, SSLError) as err:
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
    # disabled too. Once the panel reports one as enabled, re-enable its
    # device, but only if we disabled it: a device disabled by the user is
    # never touched.
    for kind, items in (("point", panel.points), ("output", panel.outputs)):
        for index, item in items.items():
            if isinstance(item, Output) and output_kind(item) is OutputKind.NONE:
                # No entity is created for it, so don't create an empty device.
                continue
            identifier = (DOMAIN, f"{panel_id}_{kind}_{index}")

            @callback
            def sync_device(
                item: Point | Output = item, identifier: tuple[str, str] = identifier
            ) -> None:
                device = device_registry.async_get_device_by_identifier(
                    identifier, entry.entry_id
                )
                if device is None:
                    if not item.enabled:
                        device_registry.async_get_or_create(
                            config_entry_id=entry.entry_id,
                            identifiers={identifier},
                            name=item.name,
                            manufacturer="Bosch Security Systems",
                            via_device_id=panel_device.id,
                            disabled_by=dr.DeviceEntryDisabler.INTEGRATION,
                        )
                elif (
                    item.enabled
                    and device.disabled_by is dr.DeviceEntryDisabler.INTEGRATION
                ):
                    # Entities disabled along with the device come back on
                    # automatically and the entry reloads to add them.
                    device_registry.async_update_device(device.id, disabled_by=None)

            sync_device()
            # Catch the panel enabling it while we are running.
            item.status_observer.attach(sync_device)
            entry.async_on_unload(
                lambda obs=item.status_observer, cb=sync_device: obs.detach(cb)
            )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: BoschAlarmConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
