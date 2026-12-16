"""Low power mode and keep accessory power as switches."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from time import time
from typing import Any

from tesla_fleet_api.exceptions import TeslaFleetError, VehicleOffline

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import (
    CHECK_INTERVAL,
    DOMAIN,
    FLEET_DOMAIN,
    KEY_FILE,
    LOGGER,
    READ_AFTER_COMMAND,
    READ_MAX_AGE,
    WAKE_TIMEOUT,
)
from .device import link_to_car
from .migration import adopt_entity
from .power_mode import (
    KEEP_ACCESSORY_POWER_KEY,
    LOW_POWER_MODE_KEY,
    POWER_MODE_ENDPOINT,
    PowerModeTracker,
)


@dataclass(frozen=True, kw_only=True)
class PowerModeDescription(SwitchEntityDescription):
    """Description per switch."""

    command: str


DESCRIPTIONS = (
    PowerModeDescription(
        key=LOW_POWER_MODE_KEY,
        translation_key="low_power_mode",
        command="set_low_power_mode",
        entity_category=EntityCategory.CONFIG,
    ),
    PowerModeDescription(
        key=KEEP_ACCESSORY_POWER_KEY,
        translation_key="keep_accessory_power_on",
        command="set_keep_accessory_power_mode",
        entity_category=EntityCategory.CONFIG,
    ),
)


def _fleet_vehicle(hass: HomeAssistant, vin: str) -> Any | None:
    """Return the current vehicle object of the core integration (changes on a reload)."""
    for entry in hass.config_entries.async_entries(FLEET_DOMAIN):
        if entry.state is not ConfigEntryState.LOADED:
            continue
        for vehicle in entry.runtime_data.vehicles:
            if vehicle.vin == vin:
                return vehicle
    return None


class PowerModeVehicle:
    """Shared per car: signed API, reading and the current state."""

    def __init__(self, hass: HomeAssistant, vin: str) -> None:
        """Start without a reading."""
        self.hass = hass
        self.vin = vin
        self.tracker = PowerModeTracker()
        self.values: dict[str, bool] = {}
        self.last_read: datetime | None = None
        self.listeners: list[Any] = []
        self._signed: Any = None
        self._signed_parent: Any = None
        self._read_lock = asyncio.Lock()

    async def signed_api(self) -> Any:
        """Signed vehicle on the Tesla Fleet API object (same token and key).

        With command_signing 'allowed' the core integration uses the unsigned
        REST path; these commands only exist as signed commands.
        """
        vehicle = _fleet_vehicle(self.hass, self.vin)
        if vehicle is None:
            raise HomeAssistantError("Tesla Fleet is not loaded")
        parent = vehicle.api.parent
        if self._signed is None or self._signed_parent is not parent:
            if not parent.private_key:
                await parent.get_private_key(self.hass.config.path(KEY_FILE))
            self._signed = parent.vehicles.Signed(parent, self.vin)
            self._signed_parent = parent
        return self._signed

    def online(self) -> bool:
        """Awake according to the core integration? (free, no extra call)."""
        vehicle = _fleet_vehicle(self.hass, self.vin)
        return bool(
            vehicle and (vehicle.coordinator.data or {}).get("state") == "online"
        )

    async def read(self) -> None:
        """Read the state from vehicle_data_combo. Never wakes the car."""
        async with self._read_lock:
            api = await self.signed_api()
            try:
                response = await api.vehicle_data(
                    endpoints=["charge_state", POWER_MODE_ENDPOINT]
                )
            except VehicleOffline:
                return
            except TeslaFleetError as err:
                LOGGER.debug("Reading the power mode failed: %s", err)
                return
            data = response.get("response") or {}
            timestamp = (data.get("charge_state") or {}).get("timestamp")
            timestamp = timestamp if isinstance(timestamp, int) else 0
            self.values = self.tracker.update(data.get("vehicle_data"), timestamp)
            self.last_read = dt_util.utcnow()
            for listener in self.listeners:
                listener()

    async def maybe_read(self, _now: Any = None) -> None:
        """Read only if the car is already awake and the last reading is old."""
        if not self.online():
            return
        if self.last_read and dt_util.utcnow() - self.last_read < READ_MAX_AGE:
            return
        await self.read()

    async def wake(self) -> None:
        """Wake the car if it is asleep (same wakelock as Tesla Fleet)."""
        if self.online():
            return
        vehicle = _fleet_vehicle(self.hass, self.vin)
        api = await self.signed_api()
        async with vehicle.wakelock:
            state = (await api.wake_up())["response"]["state"]
            waited = 0
            while state != "online":
                if waited >= WAKE_TIMEOUT:
                    raise HomeAssistantError("The car did not wake up")
                await asyncio.sleep(5)
                waited += 5
                state = (await api.vehicle())["response"]["state"]

    async def command(self, name: str, key: str, on: bool) -> None:
        """Send the signed command and keep the state optimistically."""
        await self.wake()
        api = await self.signed_api()
        try:
            result = await getattr(api, name)(on=on)
        except TeslaFleetError as err:
            raise HomeAssistantError(f"Tesla rejected the command: {err}") from err
        response = (result or {}).get("response") or {}
        if response.get("result") is False:
            raise HomeAssistantError(
                f"Tesla rejected the command: {response.get('reason')}"
            )
        self.tracker.set_optimistic({key: on}, int(time() * 1000))
        self.values[key] = on
        self.last_read = None

        async def _later(_now: Any) -> None:
            await self.read()

        async_call_later(self.hass, READ_AFTER_COMMAND, _later)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Two switches per car."""
    entities: list[PowerModeSwitch] = []
    for fleet_entry in hass.config_entries.async_entries(FLEET_DOMAIN):
        if fleet_entry.state is not ConfigEntryState.LOADED:
            continue
        for vehicle in fleet_entry.runtime_data.vehicles:
            shared = PowerModeVehicle(hass, vehicle.vin)
            for description in DESCRIPTIONS:
                adopt_entity(hass, "switch", vehicle.vin, description.key)
                entities.append(PowerModeSwitch(shared, description, vehicle.device, fleet_entry.entry_id))
            entry.async_on_unload(
                async_track_time_interval(hass, shared.maybe_read, CHECK_INTERVAL)
            )
            entry.async_create_background_task(
                hass, shared.maybe_read(), f"{DOMAIN}_first_read"
            )
    async_add_entities(entities)


class PowerModeSwitch(RestoreEntity, SwitchEntity):
    """Switch for low power mode or keep accessory power."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    entity_description: PowerModeDescription

    def __init__(
        self,
        shared: PowerModeVehicle,
        description: PowerModeDescription,
        device: DeviceInfo,
        fleet_entry_id: str,
    ) -> None:
        """Create the entity on the car's Tesla Fleet device."""
        self.shared = shared
        self.entity_description = description
        self._attr_unique_id = f"{shared.vin}-{description.key}"
        # On the car's device of Tesla Fleet, not a device of our own.
        link_to_car(self, shared.hass, fleet_entry_id, shared.vin, device)

    async def async_added_to_hass(self) -> None:
        """Restore the last state and listen for new readings."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) and last.state in ("on", "off"):
            self.shared.values.setdefault(self.entity_description.key, last.state == "on")
        self.shared.listeners.append(self._handle_update)
        self.async_on_remove(lambda: self.shared.listeners.remove(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool | None:
        """State from the last reading or the last command."""
        return self.shared.values.get(self.entity_description.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """When the state was last read from the car."""
        last = self.shared.last_read
        return {"last_read": last.isoformat() if last else None}

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on."""
        await self.shared.command(self.entity_description.command, self.entity_description.key, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self.shared.command(self.entity_description.command, self.entity_description.key, False)
        self.async_write_ha_state()
