"""The preconditioning buttons, with and without the command in the library."""

import pytest
from tesla_protocol.command import car_server_pb2

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.tesla_fleet_extras import button

START = "button.testla_precondition_battery"
STOP = "button.testla_stop_battery_preconditioning"


async def _press(hass: HomeAssistant, entity_id: str) -> None:
    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )


async def test_start_and_stop(hass: HomeAssistant, signed, setup_extras) -> None:
    await _press(hass, START)
    await _press(hass, STOP)
    names = [name for name, _ in signed.calls]
    assert names[-2:] == ["manual_preconditioning_start", "manual_preconditioning_stop"]


async def test_rejected(hass: HomeAssistant, signed, setup_extras) -> None:
    signed.command_response = {"result": False, "reason": "busy"}
    with pytest.raises(HomeAssistantError, match="busy"):
        await _press(hass, START)


async def test_fallback_for_older_library(
    hass: HomeAssistant, signed, setup_extras, monkeypatch
) -> None:
    """tesla-fleet-api before 1.26 has no manual_preconditioning_* methods."""
    sent = []

    async def send(action):
        sent.append(action)
        return {"response": {"result": True}}

    monkeypatch.delattr(type(signed), "manual_preconditioning_start")
    signed._sendInfotainment = send
    await _press(hass, START)

    assert len(sent) == 1
    assert sent[0].vehicleAction.manualPreconditioningAction.HasField("start")


@pytest.mark.parametrize("start", [True, False])
def test_raw_action_matches_the_protocol(start: bool, monkeypatch) -> None:
    """Without the message in tesla-protocol, the raw bytes must be the same."""
    expected = button._action(start).SerializeToString()
    monkeypatch.delattr(car_server_pb2, "ManualPreconditioningAction")
    assert button._action(start).SerializeToString() == expected
