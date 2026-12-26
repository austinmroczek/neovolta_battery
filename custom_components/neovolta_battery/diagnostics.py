"""Diagnostics support for NeoVolta Battery."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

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
)
from .coordinator import NeoVoltaConfigEntry

TO_REDACT = {
    # Config entry data
    CONF_APPID,
    CONF_INVERTER_ID,
    CONF_INVERTER_SN,
    CONF_LOGGER_ID,
    CONF_LOGGER_SN,
    CONF_PASSHASH,
    CONF_SECRET,
    CONF_STATION_ID,
    CONF_USERNAME,
    # API data
    "Module_MAC_Address",
    "requestId",
    "serial_number",
    "stationId",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: NeoVoltaConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    error = coordinator.last_exception
    return {
        "entry_data": async_redact_data(entry.data, TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        # Type only: the message can contain the inverter serial number
        "last_exception": type(error).__name__ if error else None,
        "data": async_redact_data(coordinator.data, TO_REDACT),
    }
