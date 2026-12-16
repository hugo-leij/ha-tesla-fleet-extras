<p align="center">
  <img src="custom_components/tesla_fleet_extras/brand/icon@2x.png" width="128" alt="Tesla Fleet extras icon">
</p>

# Tesla Fleet extras

Extra controls for your Tesla in Home Assistant, **next to** the built-in [Tesla Fleet](https://www.home-assistant.io/integrations/tesla_fleet/) integration:

| Entity | Type | What it does |
|---|---|---|
| Low power mode | switch | Turns the car's low power mode on or off |
| Keep accessory power on | switch | Keeps 12 V accessory power on while the car is parked |
| Precondition battery | button | Starts manual battery preconditioning for fast charging (software 2026.44.3 or newer) |
| Stop battery preconditioning | button | Stops it |

The entities appear on the existing Tesla Fleet device of your car.

## Why a separate integration?

[jeffborg/tesla-fleet-extra](https://github.com/jeffborg/tesla-fleet-extra) added the two power switches by **forking** the whole Tesla Fleet integration. A custom integration with the domain `tesla_fleet` replaces the built-in one, so Home Assistant updates to Tesla Fleet (new entities, fixes, newer `tesla-fleet-api` versions) no longer reach you until the fork is updated.

Tesla Fleet extras does not replace anything. It reuses the login, OAuth token and command signing key of the built-in Tesla Fleet integration and only adds the extra entities. Tesla Fleet itself keeps updating with Home Assistant.

## Requirements

- Home Assistant 2026.3 or newer
- The built-in Tesla Fleet integration, set up and working
- Command signing set up for your car (the virtual key paired via the Tesla app), with the key at `/config/tesla_fleet.key`, as used by Tesla Fleet

## Installation

### HACS

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/hugo-leij/ha-tesla-fleet-extras`, category **Integration**.
2. Install **Tesla Fleet extras** and restart Home Assistant.
3. Settings → Devices & services → **Add integration** → **Tesla Fleet extras**.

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

## Credits

- [jeffborg/tesla-fleet-extra](https://github.com/jeffborg/tesla-fleet-extra) by jeffborg: the power mode state decoding (`power_mode.py`, Apache-2.0) and the idea of the two switches. See [NOTICE](NOTICE).
- The built-in [Tesla Fleet](https://www.home-assistant.io/integrations/tesla_fleet/) integration by [@Bre77](https://github.com/Bre77) and the [tesla-fleet-api](https://github.com/Teslemetry/python-tesla-fleet-api) library, which this integration builds on.

## Disclaimer

Tesla is a trademark of Tesla, Inc. This project is not affiliated with, endorsed by or sponsored by Tesla, Inc. Use at your own risk.

## License

[Apache License 2.0](LICENSE)
