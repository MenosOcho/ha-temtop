# Temtop for Home Assistant

Reads Temtop air quality monitors over Bluetooth, locally and without the app.

| Model | Bluetooth name | Sensors | Status |
|---|---|---|---|
| M10+ | `M10+_…` | CO₂, PM2.5, TVOC, AQI, temperature, humidity, battery | Tested on one unit, firmware 2.6 |
| C10 (2nd) | `TA6_…` | CO₂, temperature, humidity, battery | Tested on three units, firmware 2.1 |

Once an hour it connects, takes one reading and disconnects, to save the
monitor's battery. After a failed read it retries every 15 minutes, and the last
values stay visible for up to 3 hours. The **Read now** button takes a reading on
demand. A read can take up to a minute, because a monitor sometimes ignores
requests and only sends values on its own schedule.

Every reading carries the monitor's clock. If it is more than two minutes off,
the integration sets it to Home Assistant's local time, as the phone app does.
The device page shows the firmware version. Firmware updates, calibration, units
and the stored history are left to the app.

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
