"""Test setup, updates and error recovery."""

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .common import REALTIME, api_error, mock_api, setup_entry


async def test_devices_and_sensors(hass):
    """Battery packs are linked to the inverter and keep their IDs on reload."""
    entry = await setup_entry(hass)
    assert entry.state is ConfigEntryState.LOADED

    def devices():
        registry = dr.async_get(hass)
        return {d.name: d for d in dr.async_entries_for_config_entry(registry, entry.entry_id)}

    before = devices()
    assert set(before) == {"Battery System", "Battery Pack 1", "Battery Pack 3"}
    inverter = before["Battery System"]
    assert inverter.serial_number == "INV-SN"
    assert before["Battery Pack 1"].via_device_id == inverter.id
    assert before["Battery Pack 3"].via_device_id == inverter.id

    assert hass.states.get("sensor.battery_system_battery_state_of_charge").state == "50.0"
    assert hass.states.get("sensor.battery_system_grid_voltage_l1").state == "119.20"
    assert hass.states.get("sensor.battery_pack_3_soc").state == "98"
    assert hass.states.get("sensor.battery_system_rated_power") is None

    with mock_api():
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert {n: d.id for n, d in devices().items()} == {n: d.id for n, d in before.items()}

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


@pytest.mark.parametrize("code", [None, "2101002", "3501004", "3201001"])
async def test_temporary_login_failure_recovers(hass, code):
    """Polling continues after a login failure that is not about credentials."""
    entry = await setup_entry(hass)
    coordinator = entry.runtime_data
    coordinator._api.token = None
    with mock_api(login=api_error(code)):
        await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert not hass.config_entries.flow.async_progress()

    with mock_api():
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=6))
        await hass.async_block_till_done()
    assert coordinator.last_update_success


async def test_rate_limit_does_not_log_in_again(hass):
    """Being rate limited must not cause more requests."""
    entry = await setup_entry(hass)
    calls = []
    with mock_api(realtime=api_error("2101002"), calls=calls):
        await entry.runtime_data.async_refresh()
    assert calls == ["realTime"]


async def test_expired_token_logs_in_again(hass):
    """An expired token is replaced within the same update."""
    entry = await setup_entry(hass)
    calls = []
    with mock_api(realtime=[api_error("2101019"), REALTIME], calls=calls):
        await entry.runtime_data.async_refresh()
    assert calls == ["realTime", "token", "realTime", "currentData"]
    assert entry.runtime_data.last_update_success


@pytest.mark.parametrize(
    ("code", "state"),
    [("2101025", ConfigEntryState.SETUP_ERROR), (None, ConfigEntryState.SETUP_RETRY)],
)
async def test_login_failure_at_startup(hass, code, state):
    """Rejected credentials stop setup; anything else is retried."""
    entry = await setup_entry(hass, login=api_error(code))
    assert entry.state is state
