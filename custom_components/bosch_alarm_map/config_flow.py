"""Config flow for Bosch Alarm integration."""

from collections.abc import Mapping
import logging
import ssl
from typing import Any, override

from aiohttp import ClientError, ClientResponseError
from bosch_alarm_map.panel import Panel
import probatio

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.const import CONF_HOST, CONF_MODEL, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_HOST): str,
        probatio.Required(CONF_USERNAME): str,
        probatio.Required(CONF_PASSWORD): str,
    }
)

CONNECTION_ERRORS = (ClientError, OSError, ssl.SSLError, TimeoutError)
AUTH_ERRORS = (PermissionError, ValueError)


def normalize_host(host: str) -> str:
    """Return the panel base URL, defaulting to https when no scheme is given."""
    host = host.strip().rstrip("/")
    if "://" not in host:
        host = f"https://{host}"
    return host


async def try_connect(hass: HomeAssistant, data: dict[str, Any]) -> str:
    """Validate the user input allows us to connect.

    Data has the keys from STEP_USER_DATA_SCHEMA with values provided by the user.
    Returns the panel model name.
    """
    panel = Panel(
        session=async_get_clientsession(hass, verify_ssl=False),
        host=data[CONF_HOST],
        username=data.get(CONF_USERNAME),
        password=data.get(CONF_PASSWORD),
    )
    desc = await panel.describe()

    return desc.model_name or "Unknown Model"


class BoschAlarmConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Bosch Alarm."""

    def __init__(self) -> None:
        """Init config flow."""
        self._data: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            user_input = {
                **user_input,
                CONF_HOST: normalize_host(user_input[CONF_HOST]),
            }
            if self.source != SOURCE_RECONFIGURE:
                self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})
            try:
                model = await try_connect(self.hass, user_input)
            except ClientResponseError as e:
                if e.status in (401, 403):
                    _LOGGER.error("Authentication Error: %s", e)
                    errors["base"] = "invalid_auth"
                else:
                    _LOGGER.error("Connection Error: %s", e)
                    errors["base"] = "cannot_connect"
            except AUTH_ERRORS as e:
                _LOGGER.error("Authentication Error: %s", e)
                errors["base"] = "invalid_auth"
            except CONNECTION_ERRORS as e:
                _LOGGER.error("Connection Error: %s", e)
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                self._data = {**user_input, CONF_MODEL: model}

                if self.source != SOURCE_RECONFIGURE:
                    return self.async_create_entry(
                        title=f"Bosch {model}", data=self._data
                    )

                reconfigure_entry = self._get_reconfigure_entry()
                if reconfigure_entry.data[CONF_MODEL] != model:
                    return self.async_abort(reason="device_mismatch")
                return self.async_update_reload_and_abort(
                    reconfigure_entry, data=self._data
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, user_input
            ),
            errors=errors,
        )

    @override
    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the reconfigure step."""
        return await self.async_step_user()

    @override
    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Perform reauth upon an authentication error."""
        self._data = dict(entry_data)
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the reauth step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            user_input = {
                **user_input,
                CONF_HOST: normalize_host(user_input[CONF_HOST]),
            }
            self._data.update(user_input)
            try:
                await try_connect(self.hass, self._data)
            except ClientResponseError as e:
                if e.status in (401, 403):
                    _LOGGER.error("Authentication Error: %s", e)
                    errors["base"] = "invalid_auth"
                else:
                    _LOGGER.error("Connection Error: %s", e)
                    errors["base"] = "cannot_connect"
            except AUTH_ERRORS as e:
                _LOGGER.error("Authentication Error: %s", e)
                errors["base"] = "invalid_auth"
            except CONNECTION_ERRORS as e:
                _LOGGER.error("Connection Error: %s", e)
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(), data_updates=user_input
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, user_input
            ),
            errors=errors,
        )
