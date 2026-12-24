"""Button to read the monitor now."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import TemtopConfigEntry, TemtopCoordinator

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TemtopConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the button."""
    async_add_entities([TemtopReadButton(entry.runtime_data)])


class TemtopReadButton(ButtonEntity):
    """Reads the monitor without waiting for the next hour."""

    _attr_has_entity_name = True
    _attr_translation_key = "read_now"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TemtopCoordinator) -> None:
        """Initialize."""
        self._coordinator = coordinator
        self._attr_unique_id = f"{coordinator.address}_read_now"
        self._attr_device_info = coordinator.device_info

    async def async_press(self) -> None:
        """Read now and report a failure to the user."""
        await self._coordinator.async_refresh()
        if not self._coordinator.last_update_success:
            raise HomeAssistantError(str(self._coordinator.last_exception))
