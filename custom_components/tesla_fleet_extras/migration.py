"""Take over entities from earlier installs so entity IDs stay the same.

Two sources use the same unique_id ("<vin>-<key>") as this integration:

* ``tesla_power_mode``: the earlier local version of this integration.
* ``tesla_fleet``: the jeffborg/tesla-fleet-extra fork, which replaced the core
  Tesla Fleet integration. Only orphaned entities are taken over, i.e. when the
  core integration is back in place and nothing provides them any more.

Without this, the new entities would get a ``_2`` suffix and dashboards and
automations that use the old entity IDs would break.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, FLEET_DOMAIN, LEGACY_DOMAIN, LOGGER


async def async_remove_legacy_entry(hass: HomeAssistant) -> None:
    """Unload the old tesla_power_mode entry so its entities can be taken over."""
    for entry in hass.config_entries.async_entries(LEGACY_DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            await hass.config_entries.async_unload(entry.entry_id)


async def async_finish_legacy_removal(hass: HomeAssistant) -> None:
    """Remove the old entry once its entities have been taken over."""
    for entry in hass.config_entries.async_entries(LEGACY_DOMAIN):
        await hass.config_entries.async_remove(entry.entry_id)
        LOGGER.info("Removed the old Tesla Power Mode entry")


def adopt_entity(hass: HomeAssistant, platform: str, vin: str, key: str) -> None:
    """Move an old registry entry to this integration, keeping its entity ID."""
    registry = er.async_get(hass)
    unique_id = f"{vin}-{key}"
    if registry.async_get_entity_id(platform, DOMAIN, unique_id):
        return

    old_id = registry.async_get_entity_id(platform, LEGACY_DOMAIN, unique_id)
    if old_id is None:
        fork_id = registry.async_get_entity_id(platform, FLEET_DOMAIN, unique_id)
        state = hass.states.get(fork_id) if fork_id else None
        # Still provided by a running integration: leave it alone.
        if fork_id and (state is None or state.attributes.get("restored")):
            old_id = fork_id
    if old_id is None:
        return

    old = registry.async_get(old_id)
    registry.async_remove(old_id)
    new = registry.async_get_or_create(
        platform,
        DOMAIN,
        unique_id,
        suggested_object_id=old_id.split(".", 1)[1],
    )
    registry.async_update_entity(
        new.entity_id,
        name=old.name,
        icon=old.icon,
        area_id=old.area_id,
        disabled_by=old.disabled_by,
        hidden_by=old.hidden_by,
    )
    LOGGER.info("Took over %s from %s", new.entity_id, old.platform)
