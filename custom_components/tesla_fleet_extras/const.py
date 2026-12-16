"""Constants for Tesla Fleet extras."""

from datetime import timedelta
import logging

DOMAIN = "tesla_fleet_extras"
LOGGER = logging.getLogger(__package__)

FLEET_DOMAIN = "tesla_fleet"
KEY_FILE = "tesla_fleet.key"

# Integrations whose entities we take over (same unique_id "<vin>-<key>"):
# the earlier local version of this integration, and the jeffborg fork that
# lived in the tesla_fleet domain itself.
LEGACY_DOMAIN = "tesla_power_mode"

# How often we check whether the car is awake, and how old the last reading may
# be before we read again. Every reading is a billed vehicle_data call, so we
# only read when the car is already awake (never wake it for this).
CHECK_INTERVAL = timedelta(minutes=5)
READ_MAX_AGE = timedelta(minutes=30)
# After a command, wait a moment and then fetch the real state.
READ_AFTER_COMMAND = 90
WAKE_TIMEOUT = 40
