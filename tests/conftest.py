"""Fixtures: a fake, loaded core Tesla Fleet integration with one car.

Tesla Fleet extras reads everything it needs from the core integration's
``runtime_data``: the vehicles, their device, the coordinator state, the
wakelock and the Tesla Fleet API object that signs commands. These fixtures
build exactly that, with a fake signed API that records every call.
"""

from __future__ import annotations

import asyncio
import base64
from types import SimpleNamespace
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo

from custom_components.tesla_fleet_extras.const import DOMAIN, FLEET_DOMAIN

VIN = "LRWTEST0000000001"
CAR_NAME = "Testla"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the integration from custom_components."""
    yield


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


def snapshot(low_power: bool | None, keep_accessory: bool | None) -> str:
    """Base64 vehicle_data protobuf with charge_state fields 191 and 194."""
    inner = b""
    if low_power is not None:
        inner += _varint(191 << 3 | 0) + _varint(int(low_power))
    if keep_accessory is not None:
        inner += _varint(194 << 3 | 0) + _varint(int(keep_accessory))
    # An unrelated field before charge_state, to exercise skipping.
    outer = _varint(1 << 3 | 0) + _varint(42)
    outer += _varint(3 << 3 | 2) + _varint(len(inner)) + inner
    return base64.b64encode(outer).decode()


class FakeSigned:
    """Signed vehicle of tesla-fleet-api; records calls, returns canned data."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []
        self.snapshot: str | None = snapshot(False, False)
        self.timestamp = 1_000
        self.data_error: Exception | None = None
        self.command_response: dict[str, Any] = {"result": True, "reason": ""}
        self.command_error: Exception | None = None
        self.wake_states = ["online"]

    async def vehicle_data(self, endpoints=None):
        self.calls.append(("vehicle_data", endpoints))
        if self.data_error:
            raise self.data_error
        return {
            "response": {
                "charge_state": {"timestamp": self.timestamp},
                "vehicle_data": self.snapshot,
            }
        }

    async def wake_up(self):
        self.calls.append(("wake_up", None))
        return {"response": {"state": self.wake_states.pop(0)}}

    async def vehicle(self):
        self.calls.append(("vehicle", None))
        return {"response": {"state": self.wake_states.pop(0) if self.wake_states else "online"}}

    async def _command(self, name: str, value: Any):
        self.calls.append((name, value))
        if self.command_error:
            raise self.command_error
        return {"response": self.command_response}

    async def set_low_power_mode(self, on: bool):
        return await self._command("set_low_power_mode", on)

    async def set_keep_accessory_power_mode(self, on: bool):
        return await self._command("set_keep_accessory_power_mode", on)

    async def manual_preconditioning_start(self):
        return await self._command("manual_preconditioning_start", None)

    async def manual_preconditioning_stop(self):
        return await self._command("manual_preconditioning_stop", None)


class FakeParent:
    """The TeslaFleetApi object: private key and the Signed factory."""

    def __init__(self, signed: FakeSigned) -> None:
        self.private_key = None
        self.key_paths: list[str] = []
        self.vehicles = SimpleNamespace(Signed=lambda parent, vin: signed)

    async def get_private_key(self, path: str) -> None:
        self.key_paths.append(path)
        self.private_key = "fake-key"


@pytest.fixture
def signed() -> FakeSigned:
    """The fake signed API of the test car."""
    return FakeSigned()


@pytest.fixture
def vehicle(signed: FakeSigned) -> SimpleNamespace:
    """One car as the core integration keeps it in runtime_data."""
    return SimpleNamespace(
        vin=VIN,
        device=DeviceInfo(identifiers={(FLEET_DOMAIN, VIN)}, name=CAR_NAME),
        api=SimpleNamespace(parent=FakeParent(signed)),
        coordinator=SimpleNamespace(data={"state": "online"}),
        wakelock=asyncio.Lock(),
    )


@pytest.fixture
def fleet_entry(hass: HomeAssistant, vehicle: SimpleNamespace) -> MockConfigEntry:
    """A loaded core Tesla Fleet entry with the car and its device."""
    entry = MockConfigEntry(domain=FLEET_DOMAIN, title="Tesla Fleet", unique_id="fleet")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    entry.runtime_data = SimpleNamespace(vehicles=[vehicle])
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(FLEET_DOMAIN, VIN)},
        name=CAR_NAME,
    )
    return entry


@pytest.fixture
def extras_entry(hass: HomeAssistant) -> MockConfigEntry:
    """The Tesla Fleet extras entry (not set up yet)."""
    entry = MockConfigEntry(domain=DOMAIN, title="Tesla Fleet extras", data={})
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def setup_extras(
    hass: HomeAssistant, fleet_entry: MockConfigEntry, extras_entry: MockConfigEntry
) -> MockConfigEntry:
    """Set up Tesla Fleet extras next to the fake Tesla Fleet."""
    assert await hass.config_entries.async_setup(extras_entry.entry_id)
    await hass.async_block_till_done()
    return extras_entry
