"""Start and stop manual battery preconditioning.

Since software 2026.44.3 the battery can be preconditioned by hand before
fast charging; the car then holds the temperature for 30 minutes. The command
(ManualPreconditioningAction in car_server.proto) only exists as a signed
command. tesla-fleet-api has it from 1.26 on; for older versions we build it
here.

The state cannot be read, so these are buttons, not a switch.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tesla_fleet_api.exceptions import TeslaFleetError
from tesla_protocol.command import car_server_pb2

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import FLEET_DOMAIN
from .migration import adopt_entity
from .switch import PowerModeVehicle

# VehicleAction.manualPreconditioningAction; ManualPreconditioningAction.start = 1, stop = 2.
MANUAL_PRECONDITIONING_FIELD = 731429


def _varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _action(start: bool) -> Any:
    """Action with manual preconditioning.

    If the installed tesla-protocol does not know the message yet (before
    6.3.2), the field is set as raw bytes; protobuf sends unknown fields along.
    """
    vehicle_action = car_server_pb2.VehicleAction()
    if hasattr(car_server_pb2, "ManualPreconditioningAction"):
        manual = car_server_pb2.ManualPreconditioningAction()
        (manual.start if start else manual.stop).SetInParent()
        vehicle_action.manualPreconditioningAction.CopyFrom(manual)
    else:
        inner = bytes([(1 if start else 2) << 3 | 2, 0])
        vehicle_action.MergeFromString(
            _varint(MANUAL_PRECONDITIONING_FIELD << 3 | 2)
            + _varint(len(inner))
            + inner
        )
    return car_server_pb2.Action(vehicleAction=vehicle_action)


@dataclass(frozen=True, kw_only=True)
class PreconditionDescription(ButtonEntityDescription):
    """Description per button."""

    start: bool


DESCRIPTIONS = (
    PreconditionDescription(
        key="battery_precondition_start",
        translation_key="battery_precondition_start",
        icon="mdi:battery-heart-variant",
        start=True,
    ),
    PreconditionDescription(
        key="battery_precondition_stop",
        translation_key="battery_precondition_stop",
        icon="mdi:battery-off-outline",
        start=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Two buttons per car."""
    entities: list[PreconditionButton] = []
    for fleet_entry in hass.config_entries.async_entries(FLEET_DOMAIN):
        if fleet_entry.state is not ConfigEntryState.LOADED:
            continue
        for vehicle in fleet_entry.runtime_data.vehicles:
            shared = PowerModeVehicle(hass, vehicle.vin)
            for description in DESCRIPTIONS:
                adopt_entity(hass, "button", vehicle.vin, description.key)
                entities.append(
                    PreconditionButton(shared, description, vehicle.device)
                )
    async_add_entities(entities)


class PreconditionButton(ButtonEntity):
    """Start or stop manual battery preconditioning."""

    _attr_has_entity_name = True
    entity_description: PreconditionDescription

    def __init__(
        self,
        shared: PowerModeVehicle,
        description: PreconditionDescription,
        device: DeviceInfo,
    ) -> None:
        self.shared = shared
        self.entity_description = description
        self._attr_unique_id = f"{shared.vin}-{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(FLEET_DOMAIN, shared.vin)}, name=device.name
        )

    async def async_press(self) -> None:
        """Send the signed command (wakes the car if needed)."""
        await self.shared.wake()
        api = await self.shared.signed_api()
        try:
            # From tesla-fleet-api 1.26 on, the library has the command itself.
            method = getattr(
                api,
                "manual_preconditioning_start"
                if self.entity_description.start
                else "manual_preconditioning_stop",
                None,
            )
            if method is not None:
                result = await method()
            else:
                result = await api._sendInfotainment(
                    _action(self.entity_description.start)
                )
        except TeslaFleetError as err:
            raise HomeAssistantError(f"Tesla rejected the command: {err}") from err
        response = (result or {}).get("response") or {}
        if response.get("result") is False:
            raise HomeAssistantError(
                f"Tesla rejected the command: {response.get('reason')}"
            )
