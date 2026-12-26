"""Diagnostics: the raw frame is what is needed to check a new model."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import TemtopConfigEntry
from .protocol import GUID_SLICE


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TemtopConfigEntry
) -> dict[str, Any]:
    """Return the last reading, without the monitor's own number."""
    coordinator = entry.runtime_data
    reading = coordinator.data
    if reading is None:
        return {"model": coordinator.model.value, "last_read": None}
    raw = bytearray(reading.raw)
    raw[GUID_SLICE] = bytes(10)
    return {
        "model": coordinator.model.value,
        "last_read": coordinator.last_read,
        "last_update_success": coordinator.last_update_success,
        "raw_frame": raw.hex(" "),
        "temperature": reading.temperature,
        "humidity": reading.humidity,
        "co2": reading.co2,
        "pm25": reading.pm25,
        "aqi": reading.aqi,
        "tvoc": reading.tvoc,
        "battery_bars": reading.battery_bars,
        "device_time": reading.device_time,
        "firmware": coordinator.firmware,
    }
