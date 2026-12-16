"""Setting up, unloading and taking over entities of earlier installs."""

from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.tesla_fleet_extras.const import DOMAIN, FLEET_DOMAIN, LEGACY_DOMAIN

from .conftest import VIN

KEY = "vehicle_state_low_power_mode"


async def test_waits_for_tesla_fleet(hass: HomeAssistant, fleet_entry, extras_entry) -> None:
    fleet_entry.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    await hass.config_entries.async_setup(extras_entry.entry_id)
    assert extras_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload(hass: HomeAssistant, setup_extras) -> None:
    assert await hass.config_entries.async_unload(setup_extras.entry_id)
    assert setup_extras.state is ConfigEntryState.NOT_LOADED


async def test_takes_over_the_earlier_local_version(
    hass: HomeAssistant, fleet_entry, extras_entry
) -> None:
    legacy = MockConfigEntry(domain=LEGACY_DOMAIN)
    legacy.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create(
        "switch",
        LEGACY_DOMAIN,
        f"{VIN}-{KEY}",
        suggested_object_id="my_car_low_power",
        config_entry=legacy,
    )
    registry.async_update_entity(old.entity_id, name="Eco")

    assert await hass.config_entries.async_setup(extras_entry.entry_id)
    await hass.async_block_till_done()

    new = registry.async_get("switch.my_car_low_power")
    assert new.platform == DOMAIN
    assert new.name == "Eco"
    assert hass.config_entries.async_entries(LEGACY_DOMAIN) == []


async def test_takes_over_orphaned_fork_entities_only(
    hass: HomeAssistant, fleet_entry, extras_entry
) -> None:
    registry = er.async_get(hass)
    orphan = registry.async_get_or_create(
        "switch", FLEET_DOMAIN, f"{VIN}-{KEY}", suggested_object_id="fork_low_power"
    )
    # Still provided by a running integration: leave it alone.
    live = registry.async_get_or_create(
        "switch",
        FLEET_DOMAIN,
        f"{VIN}-vehicle_state_keep_accessory_power_on",
        suggested_object_id="fork_keep_power",
    )
    hass.states.async_set(live.entity_id, "on")

    assert await hass.config_entries.async_setup(extras_entry.entry_id)
    await hass.async_block_till_done()

    assert registry.async_get(orphan.entity_id).platform == DOMAIN
    assert registry.async_get(live.entity_id).platform == FLEET_DOMAIN


async def test_moves_entities_off_the_duplicate_device(
    hass: HomeAssistant, fleet_entry, extras_entry
) -> None:
    """Earlier versions made a second car device on Home Assistant 2026.10+."""
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    duplicate = devices.async_get_or_create(
        config_entry_id=extras_entry.entry_id,
        identifiers={(FLEET_DOMAIN, VIN)},
        name="Testla",
    )
    old = entities.async_get_or_create(
        "switch",
        DOMAIN,
        f"{VIN}-{KEY}",
        config_entry=extras_entry,
        device_id=duplicate.id,
        suggested_object_id="testla_low_power_mode",
    )

    assert await hass.config_entries.async_setup(extras_entry.entry_id)
    await hass.async_block_till_done()

    fleet_device = devices.async_get_device_by_identifier(
        (FLEET_DOMAIN, VIN), fleet_entry.entry_id
    )
    assert entities.async_get(old.entity_id).device_id == fleet_device.id
    assert devices.async_get(duplicate.id) is None
