# Temtop for Home Assistant

[![Validate](https://github.com/MenosOcho/ha-temtop/actions/workflows/validate.yml/badge.svg)](https://github.com/MenosOcho/ha-temtop/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/MenosOcho/ha-temtop)](https://github.com/MenosOcho/ha-temtop/releases/latest)

Bring your Temtop M10+ and C10 air quality monitors into Home Assistant over
Bluetooth. Everything stays local: no cloud, no account and no phone app.

## Features

- **Automatic discovery.** Monitors in range show up on their own, ready to add.
- **Easy on the battery.** It connects once an hour, takes a reading and
  disconnects.
- **Whole-home coverage.** Reach distant rooms with ESPHome Bluetooth proxies.
- **Readings on demand.** Press **Read now** to update without waiting.
- **Always on time.** The monitor's clock is corrected when it is more than two
  minutes off.
- **Firmware at a glance.** The device page shows the version the monitor runs.

## Supported monitors

| | M10+ | C10 (2nd) |
|---|:---:|:---:|
| CO₂ | ✓ | ✓ |
| Temperature | ✓ | ✓ |
| Humidity | ✓ | ✓ |
| Battery | ✓ | ✓ |
| PM2.5 | ✓ | |
| TVOC | ✓ | |
| AQI | ✓ | |
| Bluetooth name | `M10+_…` | `TA6_…` |
| Tested with | 1 unit, firmware 2.6 | 3 units, firmware 2.1 |

## Requirements

- Home Assistant 2026.11 or newer.
- A Bluetooth adapter, or an ESPHome Bluetooth proxy, in range. The proxy must
  support **active connections**. SMLIGHT SLZB-OS and Shelly proxies only listen,
  so they cannot read these monitors.
- The Temtop phone app closed: a monitor accepts one connection at a time.

## Installation

**Marketplace:** go to Settings > Marketplace > Add from link and enter this
repository's URL.

**Manual:** copy `custom_components/temtop` into the `custom_components` folder
of your configuration.

Restart Home Assistant. Monitors in range then show up under
Settings > Devices & services.

## How it works

A reading usually takes less than 10 seconds. It can take up to two minutes,
because a monitor sometimes ignores requests and only sends values on its own
schedule. After a failed read it retries every 15 minutes, and the last values
stay visible for up to 3 hours.

Firmware updates, calibration, units and the stored history are left to the
Temtop app.

## Range

In one home a computer's built-in adapter read monitors up to about -77 dBm but
could not connect to the ones in farther rooms. An ESP32-C6 running ESPHome as a
Bluetooth proxy solved that.

## Wrong values?

Compare them with the screen. If any differ, open an issue and attach the
diagnostics from the device page: they include the raw frame, with the monitor's
number removed.

## Tests

```shell
pip install -r requirements_test.txt
pytest
```

## Credits

This is an independent project. It started from code in
[JohnJocoo/hacs-temtop](https://github.com/JohnJocoo/hacs-temtop) (Apache-2.0),
an integration for the C1+, and
[er0603/temtop-m10plus-cli](https://github.com/er0603/temtop-m10plus-cli) (MIT),
a command line reader for the M10+. Parts of both remain. Home Assistant support
for the M10+ and the C10, clock correction, firmware version, request retries and
diagnostics were added here.

The clock command comes from the protocol notes of
[denisvmedia/temtop-cli](https://github.com/denisvmedia/temtop-cli) (MIT). See
[NOTICE](NOTICE). Not affiliated with Temtop or Elitech.

Licensed under Apache-2.0.
