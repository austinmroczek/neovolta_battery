"""Test setup, re-authentication and their text."""

import hashlib

import pytest
from homeassistant.helpers.translation import async_get_translations

from custom_components.neovolta_battery.const import (
    CONF_INVERTER_SN,
    CONF_LOGGER_SN,
    CONF_PASSHASH,
    CONF_SECRET,
    CONF_STATION_ID,
    DOMAIN,
)

from .common import api_error, mock_api, setup_entry

REAUTH_INPUT = {"appid": "APP-ID", "username": "user@example.com", "password": "new"}
USER_INPUT = {**REAUTH_INPUT, "secret": "APP-SECRET"}
BAD_LOGIN = api_error("2101025", "auth failed")


async def submit_user_form(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data=USER_INPUT
    )
    await hass.async_block_till_done()
    return result


async def test_setup_and_duplicate(hass):
    """The discovered devices are stored, and a station can be added only once."""
    with mock_api():
        result = await submit_user_form(hass)
        assert result["type"] == "create_entry"
        data = result["data"]
        assert data[CONF_STATION_ID] == 1234567
        assert data[CONF_INVERTER_SN] == "INV-SN"
        assert data[CONF_LOGGER_SN] == "LOG-SN"
        assert "password" not in data

        result = await submit_user_form(hass)
    assert (result["type"], result["reason"]) == ("abort", "already_configured")


@pytest.mark.parametrize(
    ("api", "error"),
    [
        ({"login": BAD_LOGIN}, "invalid_auth"),
        ({"login": api_error("2101002")}, "cannot_connect"),
        ({"stations": api_error("2101023")}, "cannot_connect"),
        ({"devices": api_error("2101023")}, "cannot_connect"),
        ({"stations": {"success": True, "stationList": None}}, "no_devices"),
        ({"devices": {"success": True, "deviceListItems": []}}, "no_devices"),
    ],
)
async def test_setup_errors(hass, api, error):
    """Failures show an error, and the form can be submitted again."""
    with mock_api(**api):
        result = await submit_user_form(hass)
    assert result["errors"] == {"base": error}
    assert not hass.config_entries.async_entries(DOMAIN)

    with mock_api():
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
        await hass.async_block_till_done()
    assert result["type"] == "create_entry"


async def start_reauth(hass):
    """Have Solarman reject the saved credentials; return the entry and flow ID."""
    entry = await setup_entry(hass)
    entry.runtime_data._api.token = None
    with mock_api(login=BAD_LOGIN):
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["step_id"] == "reauth_confirm"
    return entry, flow["flow_id"]


@pytest.mark.parametrize(
    ("extra", "secret"), [({}, "APP-SECRET"), ({"secret": "NEW-SECRET"}, "NEW-SECRET")]
)
async def test_reauth(hass, extra, secret):
    """New credentials are saved; a blank secret keeps the stored one."""
    entry, flow_id = await start_reauth(hass)
    user_input = {**REAUTH_INPUT, **extra}
    with mock_api(login=BAD_LOGIN):
        result = await hass.config_entries.flow.async_configure(flow_id, user_input)
    assert result["errors"] == {"base": "invalid_auth"}

    with mock_api():
        result = await hass.config_entries.flow.async_configure(flow_id, user_input)
        await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSHASH] == hashlib.sha256(b"new").hexdigest()
    assert entry.data[CONF_SECRET] == secret
    assert entry.runtime_data.last_update_success


async def test_reauth_wrong_account(hass):
    """An account for another station is refused."""
    entry, flow_id = await start_reauth(hass)
    with mock_api(stations={"success": True, "stationList": [{"id": 99}]}):
        result = await hass.config_entries.flow.async_configure(flow_id, REAUTH_INPUT)
    assert result["reason"] == "wrong_account"
    assert entry.data[CONF_PASSHASH] == "OLD-HASH"


async def test_text_is_loaded(hass):
    """Home Assistant finds the text for every form, error and abort."""
    text = await async_get_translations(hass, "en", "config", {DOMAIN})
    fields = ("title", "description", "data.appid", "data.secret", "data.username", "data.password")
    keys = [f"step.{step}.{field}" for step in ("user", "reauth_confirm") for field in fields]
    keys += [f"error.{e}" for e in ("invalid_auth", "cannot_connect", "no_devices", "unknown")]
    keys += [f"abort.{a}" for a in ("already_configured", "reauth_successful", "wrong_account")]
    assert not [key for key in keys if not text.get(f"component.{DOMAIN}.config.{key}")]
