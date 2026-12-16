"""Tesla Fleet extras: extra Tesla controls next to the core Tesla Fleet integration.

Adds low power mode, keep accessory power and manual battery preconditioning.
It reuses the login, OAuth token and signing key of the core ``tesla_fleet``
integration instead of replacing it, so Home Assistant updates of Tesla Fleet
keep arriving. Reading the power mode state (protobuf in vehicle_data_combo)
comes from jeffborg/tesla-fleet-extra (see power_mode.py).
"""

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import FLEET_DOMAIN
from .device import remove_empty_devices
from .migration import async_finish_legacy_removal, async_remove_legacy_entry

PLATFORMS = [Platform.BUTTON, Platform.SWITCH]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up once Tesla Fleet is loaded."""
    fleet = [
        e
        for e in hass.config_entries.async_entries(FLEET_DOMAIN)
        if e.state is ConfigEntryState.LOADED
    ]
    if not fleet:
        raise ConfigEntryNotReady("Tesla Fleet is not loaded yet")
    await async_remove_legacy_entry(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_finish_legacy_removal(hass)
    remove_empty_devices(hass, entry)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
