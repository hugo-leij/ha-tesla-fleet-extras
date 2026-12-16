"""The two power switches: reading, commands, waking and errors."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from tesla_fleet_api.exceptions import TeslaFleetError, VehicleOffline

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.tesla_fleet_extras.const import DOMAIN, FLEET_DOMAIN

from .conftest import VIN, snapshot

LOW = "switch.testla_low_power_mode"
KEEP = "switch.testla_keep_accessory_power_on"


async def _turn(hass: HomeAssistant, service: str, entity_id: str) -> None:
    await hass.services.async_call(
        "switch", service, {"entity_id": entity_id}, blocking=True
    )


async def _read_after_command(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Let the reading 90 seconds after a command happen."""
    freezer.tick(timedelta(seconds=91))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_entities_on_the_tesla_fleet_device(
    hass: HomeAssistant, fleet_entry, setup_extras
) -> None:
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    device = devices.async_get_device_by_identifier((FLEET_DOMAIN, VIN), fleet_entry.entry_id)
    # No second car device owned by Tesla Fleet extras (HA 2026.10+).
    assert dr.async_entries_for_config_entry(devices, setup_extras.entry_id) == []
    for entity_id, key in (
        (LOW, "vehicle_state_low_power_mode"),
        (KEEP, "vehicle_state_keep_accessory_power_on"),
    ):
        entry = registry.async_get(entity_id)
        assert entry.platform == DOMAIN
        assert entry.unique_id == f"{VIN}-{key}"
        assert entry.device_id == device.id


async def test_first_read_when_online(hass: HomeAssistant, signed, fleet_entry, extras_entry) -> None:
    signed.snapshot = snapshot(True, False)
    assert await hass.config_entries.async_setup(extras_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(LOW).state == STATE_ON
    assert hass.states.get(KEEP).state == STATE_OFF
    assert hass.states.get(LOW).attributes["last_read"] is not None
    assert signed.calls[0] == ("vehicle_data", ["charge_state", "vehicle_data_combo"])


async def test_never_reads_or_wakes_a_sleeping_car(
    hass: HomeAssistant, signed, vehicle, fleet_entry, extras_entry, freezer: FrozenDateTimeFactory
) -> None:
    vehicle.coordinator.data = {"state": "asleep"}
    assert await hass.config_entries.async_setup(extras_entry.entry_id)
    await hass.async_block_till_done()
    freezer.tick(timedelta(hours=2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert signed.calls == []
    assert hass.states.get(LOW).state == STATE_UNKNOWN


async def test_reads_again_only_after_30_minutes(
    hass: HomeAssistant, signed, setup_extras, freezer: FrozenDateTimeFactory
) -> None:
    assert len(signed.calls) == 1
    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(signed.calls) == 1

    signed.snapshot = snapshot(False, True)
    signed.timestamp = 2_000
    freezer.tick(timedelta(minutes=25))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(signed.calls) == 2
    assert hass.states.get(KEEP).state == STATE_ON


@pytest.mark.parametrize(
    "error", [VehicleOffline({"error": "offline"}), TeslaFleetError({"error": "boom"})]
)
async def test_failed_read_keeps_state(
    hass: HomeAssistant, signed, fleet_entry, extras_entry, error
) -> None:
    signed.data_error = error
    assert await hass.config_entries.async_setup(extras_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(LOW).state == STATE_UNKNOWN
    assert hass.states.get(LOW).attributes["last_read"] is None


async def test_turn_on_sends_signed_command(
    hass: HomeAssistant, signed, vehicle, setup_extras, freezer: FrozenDateTimeFactory
) -> None:
    await _turn(hass, "turn_on", LOW)

    assert ("set_low_power_mode", True) in signed.calls
    assert hass.states.get(LOW).state == STATE_ON
    # The key of the core integration was loaded once, from the config folder.
    assert vehicle.api.parent.key_paths == [hass.config.path("tesla_fleet.key")]

    # 90 seconds later the real state is read; an older capture must not revert it.
    signed.timestamp = 500
    freezer.tick(timedelta(seconds=91))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert signed.calls[-1][0] == "vehicle_data"
    assert hass.states.get(LOW).state == STATE_ON


async def test_turn_off_keep_accessory_power(
    hass: HomeAssistant, signed, setup_extras, freezer: FrozenDateTimeFactory
) -> None:
    await _turn(hass, "turn_off", KEEP)
    await _read_after_command(hass, freezer)
    assert ("set_keep_accessory_power_mode", False) in signed.calls
    assert hass.states.get(KEEP).state == STATE_OFF


async def test_command_wakes_a_sleeping_car(
    hass: HomeAssistant, signed, vehicle, setup_extras, freezer: FrozenDateTimeFactory, monkeypatch
) -> None:
    monkeypatch.setattr("custom_components.tesla_fleet_extras.switch.asyncio.sleep", _no_sleep)
    vehicle.coordinator.data = {"state": "asleep"}
    signed.wake_states = ["asleep", "online"]
    await _turn(hass, "turn_on", LOW)
    await _read_after_command(hass, freezer)

    names = [name for name, _ in signed.calls]
    assert names[-4:] == ["wake_up", "vehicle", "set_low_power_mode", "vehicle_data"]


async def test_car_does_not_wake_up(
    hass: HomeAssistant, signed, vehicle, setup_extras, monkeypatch
) -> None:
    monkeypatch.setattr("custom_components.tesla_fleet_extras.switch.asyncio.sleep", _no_sleep)
    vehicle.coordinator.data = {"state": "asleep"}
    signed.wake_states = ["asleep"] * 20
    with pytest.raises(HomeAssistantError, match="did not wake up"):
        await _turn(hass, "turn_on", LOW)
    assert "set_low_power_mode" not in [name for name, _ in signed.calls]


async def _no_sleep(_seconds) -> None:
    return None


async def test_rejected_command(hass: HomeAssistant, signed, setup_extras) -> None:
    signed.command_response = {"result": False, "reason": "not_allowed"}
    with pytest.raises(HomeAssistantError, match="not_allowed"):
        await _turn(hass, "turn_on", LOW)
    assert hass.states.get(LOW).state == STATE_OFF


async def test_command_error(hass: HomeAssistant, signed, setup_extras) -> None:
    signed.command_error = TeslaFleetError({"error": "boom"})
    with pytest.raises(HomeAssistantError, match="rejected"):
        await _turn(hass, "turn_on", LOW)


async def test_command_after_tesla_fleet_unloaded(
    hass: HomeAssistant, fleet_entry, setup_extras
) -> None:
    from homeassistant.config_entries import ConfigEntryState

    fleet_entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    with pytest.raises(HomeAssistantError, match="not loaded"):
        await _turn(hass, "turn_on", LOW)
