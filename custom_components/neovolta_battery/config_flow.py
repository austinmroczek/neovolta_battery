"""Config flow for the NeoVolta Battery integration."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    SolarmanApi,
    SolarmanApiError,
    SolarmanAuthError,
    SolarmanNoDevicesError,
)
from .const import (
    CONF_APPID,
    CONF_INVERTER_ID,
    CONF_INVERTER_SN,
    CONF_LOGGER_ID,
    CONF_LOGGER_SN,
    CONF_PASSHASH,
    CONF_SECRET,
    CONF_STATION_ID,
    CONF_USERNAME,
    DOMAIN,
)

LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_APPID): str,
        vol.Required(CONF_SECRET): str,
        vol.Required(CONF_USERNAME): str,
        vol.Required("password"): str,
    }
)

STEP_REAUTH_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_APPID): str,
        vol.Optional(CONF_SECRET): str,
        vol.Required(CONF_USERNAME): str,
        vol.Required("password"): str,
    }
)


def _hash_password(password: str) -> str:
    """Return the SHA-256 hash that the Solarman API expects."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


class NeoVoltaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for NeoVolta Battery."""

    VERSION = 1

    async def _async_validate(
        self, credentials: dict[str, str]
    ) -> tuple[dict[str, Any], dict[str, str]]:
        """Log in and discover devices. Returns (discovered, errors)."""
        api = SolarmanApi(
            session=async_get_clientsession(self.hass),
            appid=credentials[CONF_APPID],
            secret=credentials[CONF_SECRET],
            username=credentials[CONF_USERNAME],
            passhash=credentials[CONF_PASSHASH],
        )

        try:
            await api.authenticate()
            return await api.discover_devices(), {}
        except SolarmanAuthError as err:
            LOGGER.warning("Solarman rejected the credentials: %s", err)
            return {}, {"base": "invalid_auth"}
        except SolarmanNoDevicesError as err:
            LOGGER.warning("Device discovery failed: %s", err)
            return {}, {"base": "no_devices"}
        except SolarmanApiError as err:
            LOGGER.warning("Solarman API request failed: %s", err)
            return {}, {"base": "cannot_connect"}
        except Exception:
            LOGGER.exception("Unexpected error while validating credentials")
            return {}, {"base": "unknown"}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            credentials = {
                CONF_APPID: user_input[CONF_APPID],
                CONF_SECRET: user_input[CONF_SECRET],
                CONF_USERNAME: user_input[CONF_USERNAME],
                CONF_PASSHASH: _hash_password(user_input["password"]),
            }
            discovered, errors = await self._async_validate(credentials)
            if not errors:
                await self.async_set_unique_id(str(discovered["station_id"]))
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title="NeoVolta Battery",
                    data={
                        **credentials,
                        CONF_STATION_ID: discovered["station_id"],
                        CONF_INVERTER_SN: discovered["inverter_sn"],
                        CONF_INVERTER_ID: discovered["inverter_id"],
                        CONF_LOGGER_SN: discovered["logger_sn"],
                        CONF_LOGGER_ID: discovered["logger_id"],
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start re-authentication after Solarman rejects the credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for new credentials and update the existing entry."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()

        if user_input is not None:
            credentials = {
                CONF_APPID: user_input[CONF_APPID],
                # Left blank means keep the stored secret
                CONF_SECRET: user_input.get(CONF_SECRET) or entry.data[CONF_SECRET],
                CONF_USERNAME: user_input[CONF_USERNAME],
                CONF_PASSHASH: _hash_password(user_input["password"]),
            }
            discovered, errors = await self._async_validate(credentials)
            if not errors:
                await self.async_set_unique_id(str(discovered["station_id"]))
                self._abort_if_unique_id_mismatch(reason="wrong_account")
                return self.async_update_reload_and_abort(
                    entry, data_updates=credentials
                )

        suggested = user_input or entry.data
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                STEP_REAUTH_SCHEMA,
                {key: suggested[key] for key in (CONF_APPID, CONF_USERNAME)},
            ),
            errors=errors,
        )
