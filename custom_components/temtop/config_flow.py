"""Config flow.

Derived from JohnJocoo/hacs-temtop (Apache-2.0), modified. See NOTICE.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS, CONF_MODEL

from .const import DOMAIN
from .protocol import PLACEHOLDER_GUID, parse_name


def _describe(info: BluetoothServiceInfoBleak) -> tuple[str, str] | None:
    """Return model and title, or None if this is not a supported monitor."""
    if (parsed := parse_name(info.name)) is None:
        return None
    model, guid = parsed
    # The last digits match the number printed under the QR code on the label.
    suffix = (
        info.address.replace(":", "")[-4:] if guid == PLACEHOLDER_GUID else guid[-4:]
    )
    return model.value, f"Temtop {model.value} {suffix}"


class TemtopConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a monitor found over Bluetooth."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize."""
        self._found: dict[str, tuple[str, str]] = {}

    def _create(self, address: str) -> ConfigFlowResult:
        model, title = self._found[address]
        return self.async_create_entry(
            title=title, data={CONF_ADDRESS: address, CONF_MODEL: model}
        )

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Handle a discovered monitor."""
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        if (described := _describe(discovery_info)) is None:
            return self.async_abort(reason="not_supported")
        self._found[discovery_info.address] = described
        self.context["title_placeholders"] = {"name": described[1]}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm the discovered monitor."""
        address, (_, title) = next(iter(self._found.items()))
        if user_input is not None:
            return self._create(address)
        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm", description_placeholders={"name": title}
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a monitor in range."""
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self._create(address)

        configured = self._async_current_ids(include_ignore=False)
        self._found = {
            info.address: described
            for info in async_discovered_service_info(self.hass, connectable=True)
            if info.address not in configured and (described := _describe(info))
        }
        if not self._found:
            return self.async_abort(reason="no_devices_found")
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): vol.In(
                        {a: f"{t} ({a})" for a, (_, t) in self._found.items()}
                    )
                }
            ),
        )
