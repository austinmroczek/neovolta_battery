"""Test diagnostics."""

import json

from homeassistant.helpers.json import json_dumps

from custom_components.neovolta_battery.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .common import api_error, mock_api, setup_entry


async def test_diagnostics_are_redacted(hass):
    """Diagnostics contain readings but nothing that identifies the user."""
    entry = await setup_entry(hass)
    with mock_api(realtime=api_error("3501004")):
        await entry.runtime_data.async_refresh()

    text = json_dumps(await async_get_config_entry_diagnostics(hass, entry))
    result = json.loads(text)
    assert result["last_update_success"] is False
    assert result["last_exception"] == "UpdateFailed"
    assert result["data"]["station_realtime"]["batterySoc"] == 50.0
    assert result["data"]["inverter_data"]["packs"]["1"]["fields"]["SOC"]["value"] == "99"

    for private in (*map(str, entry.data.values()), "PACK-SN", "MAC-ADDR", "REQ-ID"):
        assert private not in text
