"""Shared helpers: a fake Solarman API and a config entry."""

from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.neovolta_battery.api import SolarmanApi
from custom_components.neovolta_battery.const import (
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

STATIONS = {"success": True, "stationList": [{"id": 1234567}]}
DEVICES = {
    "success": True,
    "deviceListItems": [
        {"deviceType": "INVERTER", "deviceSn": "INV-SN", "deviceId": 7654321},
        {"deviceType": "COLLECTOR", "deviceSn": "LOG-SN", "deviceId": 8888888},
    ],
}
REALTIME = {"success": True, "batterySoc": 50.0, "batteryPower": 5.0, "requestId": "REQ-ID"}
# Packs 1 and 3 are installed; the BAP2 field must be ignored
CURRENT_DATA = {
    "success": True,
    "dataList": [
        {"key": "SN1", "name": "SN", "value": "INV-SN", "unit": None},
        {"key": "MAC_NUM1", "name": "IMEI", "value": "PACK-SN1,   ,PACK-SN3", "unit": None},
        {"key": "Pr1", "name": "Rated Power", "value": "8000.00", "unit": "W"},
        {"key": "G_V_L1", "name": "Grid Voltage L1", "value": "119.20", "unit": "V"},
        {"key": "MDU_MAC_ADD1", "name": "Module MAC Address", "value": "MAC-ADDR", "unit": None},
        {"key": "B_P1", "name": "Battery Power", "value": "2", "unit": "W"},
        {"key": "CT_BAP1", "name": "Cycle Times - Battery Pack 1", "value": "43", "unit": None},
        {"key": "SOC_BAP1", "name": "SOC - Battery Pack 1", "value": "99", "unit": "%"},
        {"key": "SOC_BAP2", "name": "SOC - Battery Pack 2", "value": "0", "unit": "%"},
        {"key": "SOC_BAP3", "name": "SOC - Battery Pack 3", "value": "98", "unit": "%"},
    ],
}


def api_error(code, msg="error"):
    """Return a failed API response."""
    return {"success": False, "code": code, "msg": msg}


def mock_api(*, login=None, stations=STATIONS, devices=DEVICES, realtime=REALTIME, calls=None):
    """Patch the Solarman API; `calls` collects the endpoints requested."""

    async def request(self, url, headers, data, operation="request", **kwargs):
        endpoint = url.split("?")[0].rsplit("/", 1)[-1]
        if calls is not None:
            calls.append(endpoint)
        response = {
            "token": login or {"success": True, "access_token": "TOKEN"},
            "list": stations,
            "device": devices,
            "realTime": realtime,
            "currentData": CURRENT_DATA,
        }[endpoint]
        # A list holds successive responses
        return response.pop(0) if isinstance(response, list) else response

    return patch.object(SolarmanApi, "_make_request", request)


def make_entry(hass):
    """Add a config entry without setting it up."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="1234567",
        data={
            CONF_APPID: "APP-ID",
            CONF_SECRET: "APP-SECRET",
            CONF_USERNAME: "user@example.com",
            CONF_PASSHASH: "OLD-HASH",
            CONF_STATION_ID: 1234567,
            CONF_INVERTER_SN: "INV-SN",
            CONF_INVERTER_ID: 7654321,
            CONF_LOGGER_SN: "LOG-SN",
            CONF_LOGGER_ID: 8888888,
        },
    )
    entry.add_to_hass(hass)
    return entry


async def setup_entry(hass, **api):
    """Set up the integration against the fake API."""
    entry = make_entry(hass)
    with mock_api(**api):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry
