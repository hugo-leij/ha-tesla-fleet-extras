<p align="center"><img src="custom_components/tesla_fleet_extras/brand/logo@2x.png" alt="Tesla Fleet extras" height="96"></p>

# Tesla Fleet extras for Home Assistant

[![HACS Custom][hacs-badge]][hacs]
[![GitHub Release][release-badge]][releases]
[![Validate][validate-badge]][validate]
[![Tests][tests-badge]][tests]
[![Home Assistant][ha-badge]][ha]
[![License][license-badge]](LICENSE)

**Extra controls for your Tesla in Home Assistant, next to the built-in [Tesla Fleet](https://www.home-assistant.io/integrations/tesla_fleet/) integration: low power mode, keep accessory power and manual battery preconditioning.**

It adds what Tesla Fleet doesn't have, without replacing it: Tesla Fleet keeps updating with Home Assistant.

[![Open your Home Assistant instance and open this repository in HACS.][my-hacs-badge]][my-hacs]
[![Open your Home Assistant instance and start setting up Tesla Fleet extras.][my-flow-badge]][my-flow]

---

## Entities

| Entity | Type | What it does |
|---|---|---|
| Low power mode | switch | Turns the car's low power mode on or off |
| Keep accessory power on | switch | Keeps 12 V accessory power on while the car is parked |
| Precondition battery | button | Starts manual battery preconditioning for fast charging (software 2026.44.3 or newer) |
| Stop battery preconditioning | button | Stops it |

The entities appear on the existing Tesla Fleet device of your car. The two switches have the attribute `last_read`: when their state was last read from the car.

## Why a separate integration?

[jeffborg/tesla-fleet-extra](https://github.com/jeffborg/tesla-fleet-extra) added the two power switches by **forking** the whole Tesla Fleet integration. A custom integration with the domain `tesla_fleet` replaces the built-in one, so Home Assistant updates to Tesla Fleet (new entities, fixes, newer `tesla-fleet-api` versions) no longer reach you until the fork is updated.

Tesla Fleet extras does not replace anything. It reuses the login, OAuth token and command signing key of the built-in Tesla Fleet integration and only adds the extra entities. Tesla Fleet itself keeps updating with Home Assistant.

## Requirements

- Home Assistant 2026.3 or newer
- The built-in Tesla Fleet integration, set up and working
- Command signing set up for your car (the virtual key paired via the Tesla app), with the key at `/config/tesla_fleet.key`, as used by Tesla Fleet

## Installation

### HACS

1. Click the *Open in HACS* button above, or: HACS → ⋮ → **Custom repositories** → add `https://github.com/hugo-leij/ha-tesla-fleet-extras`, category **Integration**.
2. Install **Tesla Fleet extras** and restart Home Assistant.
3. Click the *Add integration* button above, or: Settings → Devices & services → **Add integration** → **Tesla Fleet extras**.

### Manual

Copy `custom_components/tesla_fleet_extras` to `/config/custom_components/`, restart, and add the integration.

## Coming from jeffborg/tesla-fleet-extra

1. Remove the fork (the `custom_components/tesla_fleet` folder) and restart, so the built-in Tesla Fleet integration is used again. Check that Tesla Fleet loads.
2. Install Tesla Fleet extras as above.

The low power mode and keep accessory power switches of the fork are taken over, so their entity IDs, names and areas stay the same.

## How it works

- **Commands** are sent as signed commands with the Tesla Fleet API object and key of the built-in integration. A command wakes the car if needed.
- **The power mode state** is not in Tesla's JSON vehicle data. It is decoded from the protobuf snapshot that `vehicle_data_combo` returns. The integration only reads it when Tesla Fleet already reports the car as online and the last reading is older than 30 minutes (checked every 5 minutes), and 90 seconds after a command. **It never wakes the car just to read the state.** The attribute `last_read` shows when the state was last read.
- **Preconditioning** has no readable state, so it is a pair of buttons. Tesla recommends starting about an hour before fast charging; the car holds the temperature for 30 minutes after reaching it.

## Limitations

- This integration uses internals of the built-in Tesla Fleet integration (`runtime_data`, the coordinator and the wakelock). A Home Assistant update that changes those can break it until it is updated here.
- The power mode state reading relies on undocumented protobuf fields.
- Every state reading is a billed Fleet API `vehicle_data` call.
- Manual preconditioning uses a new command that Tesla has not documented yet.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| "Set up the Tesla Fleet integration first" | Tesla Fleet extras needs a working Tesla Fleet integration. Set that up first. |
| "Tesla Fleet is replaced by a custom integration" | A custom `tesla_fleet` (such as the jeffborg fork) is installed. Remove `custom_components/tesla_fleet` and restart. |
| The switches stay *unknown* | The state is only read while the car is awake. It appears after the car has been online for a few minutes, or 90 seconds after you use a switch. |
| "Tesla rejected the command" | Command signing isn't set up for the car, or the key isn't at `/config/tesla_fleet.key`. Pair the virtual key in the Tesla app. |
| "The car did not wake up" | The car didn't come online within 40 seconds (no connection). Try again later. |
| A second car device without Tesla Fleet entities | An earlier version on Home Assistant 2026.10 or newer. Update; the empty device is removed. |

For more detail, add this to `configuration.yaml` and check the log:

```yaml
logger:
  logs:
    custom_components.tesla_fleet_extras: debug
```

## Development

Tests run in the Home Assistant test harness against a fake Tesla Fleet integration and a fake Tesla Fleet API (Python 3.14):

```bash
python3 -m pip install -r requirements_test.txt
python3 -m pytest
python3 -m pip install -r requirements.txt && ruff check .
```

The brand logos are generated from the icon by `uv run --script tools/make_images.py`.

## Credits

- [jeffborg/tesla-fleet-extra](https://github.com/jeffborg/tesla-fleet-extra) by jeffborg: the power mode state decoding (`power_mode.py`, Apache-2.0) and the idea of the two switches. See [NOTICE](NOTICE).
- The built-in [Tesla Fleet](https://www.home-assistant.io/integrations/tesla_fleet/) integration by [@Bre77](https://github.com/Bre77) and the [tesla-fleet-api](https://github.com/Teslemetry/python-tesla-fleet-api) library, which this integration builds on.

## Disclaimer

Tesla is a trademark of Tesla, Inc. This project is not affiliated with, endorsed by or sponsored by Tesla, Inc. Use at your own risk.

## License

[Apache License 2.0](LICENSE)

[hacs]: https://github.com/hacs/integration
[hacs-badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge
[releases]: https://github.com/hugo-leij/ha-tesla-fleet-extras/releases
[release-badge]: https://img.shields.io/github/v/release/hugo-leij/ha-tesla-fleet-extras?style=for-the-badge
[validate]: https://github.com/hugo-leij/ha-tesla-fleet-extras/actions/workflows/validate.yaml
[validate-badge]: https://img.shields.io/github/actions/workflow/status/hugo-leij/ha-tesla-fleet-extras/validate.yaml?style=for-the-badge&label=validate
[tests]: https://github.com/hugo-leij/ha-tesla-fleet-extras/actions/workflows/tests.yaml
[tests-badge]: https://img.shields.io/github/actions/workflow/status/hugo-leij/ha-tesla-fleet-extras/tests.yaml?style=for-the-badge&label=tests
[ha]: https://www.home-assistant.io/
[ha-badge]: https://img.shields.io/badge/Home%20Assistant-2026.3%2B-03a9f4?style=for-the-badge&logo=homeassistant
[license-badge]: https://img.shields.io/github/license/hugo-leij/ha-tesla-fleet-extras?style=for-the-badge
[my-hacs]: https://my.home-assistant.io/redirect/hacs_repository/?owner=hugo-leij&repository=ha-tesla-fleet-extras&category=integration
[my-hacs-badge]: https://my.home-assistant.io/badges/hacs_repository.svg
[my-flow]: https://my.home-assistant.io/redirect/config_flow_start/?domain=tesla_fleet_extras
[my-flow-badge]: https://my.home-assistant.io/badges/config_flow_start.svg
