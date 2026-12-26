"""The NeoVolta Battery integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import NeoVoltaConfigEntry, NeoVoltaCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: NeoVoltaConfigEntry) -> bool:
    """Set up NeoVolta Battery from a config entry."""
    coordinator = NeoVoltaCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    coordinator.log_static_info()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: NeoVoltaConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
