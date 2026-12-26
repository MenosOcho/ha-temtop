"""Hourly polling of one monitor.

Derived from JohnJocoo/hacs-temtop (Apache-2.0), modified. See NOTICE.
"""

from __future__ import annotations

from datetime import datetime
import logging

from bleak.exc import BleakError

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_MODEL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .ble import async_read
from .const import DOMAIN, RETRY_INTERVAL, SCAN_INTERVAL, STALE_TOLERANCE
from .protocol import (
    PLACEHOLDER_GUID,
    Model,
    Reading,
    TemtopFrameError,
    guid_to_bytes,
    parse_name,
)

_LOGGER = logging.getLogger(__name__)

type TemtopConfigEntry = ConfigEntry[TemtopCoordinator]


class TemtopCoordinator(DataUpdateCoordinator[Reading]):
    """Reads one monitor, sooner again after a failure."""

    config_entry: TemtopConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TemtopConfigEntry) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=SCAN_INTERVAL,
        )
        self.address: str = entry.data[CONF_ADDRESS]
        self.model = Model(entry.data[CONF_MODEL])
        self.last_read: datetime | None = None
        self.firmware: int | None = None
        self._firmware_asked = False
        self.device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, self.address)},
            identifiers={(DOMAIN, self.address)},
            name=entry.title,
            manufacturer="Temtop",
            model=self.model.value,
        )

    @property
    def has_recent_reading(self) -> bool:
        """Whether the last good reading is still worth showing."""
        return (
            self.last_read is not None
            and dt_util.utcnow() - self.last_read < STALE_TOLERANCE
        )

    async def _async_update_data(self) -> Reading:
        """Read the monitor and schedule the next read."""
        try:
            reading = await self._async_read()
        except UpdateFailed:
            self.update_interval = RETRY_INTERVAL
            if not self.last_update_success:
                # Entities are only told about the first of several failures, but
                # they still have to notice when the last reading gets too old.
                self.async_update_listeners()
            raise
        self.update_interval = SCAN_INTERVAL
        self.last_read = dt_util.utcnow()
        self._firmware_asked = True
        if reading.firmware is not None and reading.firmware != self.firmware:
            self._set_firmware(reading.firmware)
        return reading

    def _set_firmware(self, firmware: int) -> None:
        """Show the firmware version on the device page."""
        self.firmware = firmware
        # The monitor sends 21 for what the phone app shows as v2.1.
        version = f"{firmware // 10}.{firmware % 10}"
        # For the first read, which happens before the entities create the device.
        self.device_info.sw_version = version
        registry = dr.async_get(self.hass)
        if device := registry.async_get_device_by_identifier(
            (DOMAIN, self.address), self.config_entry.entry_id
        ):
            registry.async_update_device(device.id, sw_version=version)

    async def _async_read(self) -> Reading:
        """Read the monitor once."""
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if device is None:
            raise UpdateFailed(
                f"{self.address} is out of range of every Bluetooth adapter or "
                "proxy that can connect, or the Temtop app is connected to it"
            )
        parsed = parse_name(device.name)
        guid = guid_to_bytes(parsed[1] if parsed else PLACEHOLDER_GUID)
        try:
            return await async_read(
                device,
                self.model,
                guid,
                now=lambda: dt_util.now().replace(tzinfo=None),
                want_firmware=not self._firmware_asked,
            )
        except TimeoutError as err:
            raise UpdateFailed(f"{self.address} sent no reading in time") from err
        except (BleakError, EOFError, TemtopFrameError) as err:
            raise UpdateFailed(f"Error reading {self.address}: {err}") from err
