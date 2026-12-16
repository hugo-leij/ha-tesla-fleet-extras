"""Put the entities of this integration on the car's Tesla Fleet device.

Since Home Assistant 2026.10 a device belongs to a single config entry, so a
``DeviceInfo`` with the Tesla Fleet identifier no longer joins the Tesla Fleet
device: it creates a second device with the same name, owned by this
integration. Linking ``entity.device_entry`` to the existing device is the way
to add entities to a device of another integration; it also works on older
versions.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import FLEET_DOMAIN, LOGGER


def fleet_device(hass: HomeAssistant, fleet_entry_id: str, vin: str) -> dr.DeviceEntry | None:
    """Return the device of the car, as registered by the Tesla Fleet entry."""
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, fleet_entry_id):
        if (FLEET_DOMAIN, vin) in device.identifiers:
            return device
    return None


def link_to_car(
    entity: Entity,
    hass: HomeAssistant,
    fleet_entry_id: str,
    vin: str,
    device_info: DeviceInfo,
) -> None:
    """Link the entity to the car's Tesla Fleet device."""
    if (device := fleet_device(hass, fleet_entry_id, vin)) is not None:
        entity.device_entry = device
        return
    # Should not happen (Tesla Fleet registers its devices before its platforms
    # are loaded); a device of our own is better than no device at all.
    entity._attr_device_info = DeviceInfo(
        identifiers={(FLEET_DOMAIN, vin)}, name=device_info.get("name")
    )


def remove_empty_devices(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove devices of this entry that no longer have entities.

    Earlier versions created a second car device on Home Assistant 2026.10 and
    newer; once the entities have moved to the Tesla Fleet device it is empty.
    """
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if not er.async_entries_for_device(
            entities, device.id, include_disabled_entities=True
        ):
            LOGGER.info("Removing the empty device %s", device.name)
            devices.async_remove_device(device.id)
