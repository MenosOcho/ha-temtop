"""Temtop air quality monitors over Bluetooth."""

from __future__ import annotations

from homeassistant.components import bluetooth
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .coordinator import TemtopConfigEntry, TemtopCoordinator

PLATFORMS = [Platform.BUTTON, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: TemtopConfigEntry) -> bool:
    """Set up one monitor."""
    coordinator = TemtopCoordinator(hass, entry)
    if not bluetooth.async_address_present(hass, coordinator.address, connectable=True):
        raise ConfigEntryNotReady(f"{coordinator.address} is not in range")
    # A failed read must not fail the setup: Home Assistant would retry it every
    # minute or so, tying up the adapter and draining the monitor.
    await coordinator.async_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TemtopConfigEntry) -> bool:
    """Unload one monitor."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
