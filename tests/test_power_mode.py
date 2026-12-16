"""Decoding the power mode state and keeping it stable against stale reads."""

import base64

from custom_components.tesla_fleet_extras.power_mode import (
    KEEP_ACCESSORY_POWER_KEY as KEEP,
    LOW_POWER_MODE_KEY as LOW,
    PowerModeTracker,
    decode_power_modes,
)

from .conftest import snapshot


def test_decode_both_fields() -> None:
    assert decode_power_modes(snapshot(True, False)) == {LOW: True, KEEP: False}
    assert decode_power_modes(snapshot(False, True)) == {LOW: False, KEEP: True}


def test_decode_one_field_missing() -> None:
    assert decode_power_modes(snapshot(True, None)) == {LOW: True}


def test_decode_nothing_usable() -> None:
    assert decode_power_modes(None) == {}
    assert decode_power_modes("") == {}
    assert decode_power_modes("not base64!") == {}
    # Valid base64, but truncated protobuf.
    assert decode_power_modes(base64.b64encode(b"\x1a\x05\x01").decode()) == {}
    # Protobuf without charge_state.
    assert decode_power_modes(base64.b64encode(b"\x08\x01").decode()) == {}


def test_tracker_ignores_older_capture() -> None:
    tracker = PowerModeTracker()
    assert tracker.update(snapshot(True, True), 2_000) == {LOW: True, KEEP: True}
    # A cached capture from before must not flip the state back.
    assert tracker.update(snapshot(False, False), 1_000) == {LOW: True, KEEP: True}
    assert tracker.update(snapshot(False, False), 3_000) == {LOW: False, KEEP: False}


def test_tracker_keeps_optimistic_value_until_confirmed() -> None:
    tracker = PowerModeTracker()
    tracker.update(snapshot(False, False), 1_000)
    tracker.set_optimistic({LOW: True}, 5_000)
    # Read before Tesla shows the command: keep the optimistic value.
    assert tracker.update(snapshot(False, False), 4_000)[LOW] is True
    # Read without timestamp while pending: also keep it.
    assert tracker.update(snapshot(False, False), 0)[LOW] is True
    # Capture after the command decides.
    assert tracker.update(snapshot(False, False), 6_000)[LOW] is False


def test_tracker_without_snapshot_keeps_state() -> None:
    tracker = PowerModeTracker()
    tracker.update(snapshot(True, False), 1_000)
    assert tracker.update(None, 2_000) == {LOW: True, KEEP: False}
