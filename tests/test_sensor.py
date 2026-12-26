"""Test sensor names and categories."""

import pytest
from homeassistant.const import EntityCategory
from homeassistant.helpers import entity_registry as er

from custom_components.neovolta_battery.const import DOMAIN
from custom_components.neovolta_battery.sensor import _display_name

from .common import make_entry, mock_api, setup_entry


@pytest.mark.parametrize(
    ("field", "name"),
    [
        ("DC_Voltage_PV1", "DC Voltage PV1"),
        ("PV_daily_power_generation_(active)", "PV Daily Power Generation (Active)"),
        ("Grid\xa0Voltage\xa0L1", "Grid Voltage L1"),
        ("Load__Power_L1", "Load Power L1"),
        ("Cumulative_Grid_Feed-in", "Cumulative Grid Feed-in"),
        ("Temperature-_Battery", "Battery Temperature"),
        # The API is inconsistent between packs
        ("SoC", "SoC"),
        ("Soc", "SoC"),
        ("Requested_charging_current", "Requested Charging Current"),
        ("Remain_Capacity-battey_pack_12", "Remain Capacity"),
    ],
)
def test_display_name(field, name):
    """Names are readable and keep their acronyms."""
    assert _display_name(field) == name


async def test_registry(hass):
    """Names are unique per device, and technical sensors are diagnostic."""
    entry = await setup_entry(hass)
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    names = [(e.device_id, e.original_name) for e in entities]
    assert len(names) == len(set(names))

    by_id = {e.unique_id: e for e in entities}
    assert by_id["1234567_battery_power"].original_name == "Battery Power"
    assert by_id["INV-SN_Battery_Power"].original_name == "Inverter Battery Power"
    assert by_id["INV-SN_Battery_Power"].entity_category is None
    assert by_id["INV-SN_pack1_Cycle_Times"].entity_category is EntityCategory.DIAGNOSTIC


async def test_existing_entity_ids_are_kept(hass):
    """An entity from an earlier version keeps its entity ID when its name changes."""
    entry = make_entry(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "INV-SN_Battery_Power",
        config_entry=entry,
        suggested_object_id="battery_system_battery_power_2",
        original_name="Battery Power",
    )
    with mock_api():
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    new = registry.async_get(old.entity_id)
    assert new.original_name == "Inverter Battery Power"
    assert hass.states.get("sensor.battery_system_battery_power_2").state == "2"
