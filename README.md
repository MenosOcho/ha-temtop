# Temtop for Home Assistant

Reads Temtop air quality monitors over Bluetooth, locally and without the app.

| Model | Bluetooth name | Sensors | Status |
|---|---|---|---|
| M10+ | `M10+_…` | CO₂, PM2.5, TVOC, AQI, temperature, humidity, battery | Tested on one unit, firmware 26 |
| C10 (2nd) | `TA6_…` | CO₂, temperature, humidity, battery | Tested on three units |

Once an hour it connects, takes one reading and disconnects, to save the
monitor's battery. After a failed read it retries every 15 minutes, and the last
values stay visible for up to 3 hours. The **Read now** button takes a reading on
demand. A read usually takes 10 to 60 seconds, because the monitor only sends
values on its own schedule.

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

Built on [er0603/temtop-m10plus-cli](https://github.com/er0603/temtop-m10plus-cli)
(MIT) and [JohnJocoo/hacs-temtop](https://github.com/JohnJocoo/hacs-temtop)
(Apache-2.0). See [NOTICE](NOTICE). Not affiliated with Temtop or Elitech.

Licensed under Apache-2.0.
