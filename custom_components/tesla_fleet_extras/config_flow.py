"""Config flow for Tesla Fleet extras."""

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.loader import async_get_integration

from .const import DOMAIN, FLEET_DOMAIN


class TeslaFleetExtrasConfigFlow(ConfigFlow, domain=DOMAIN):
    """Single step: confirm."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm and create the entry."""
        if not self.hass.config_entries.async_entries(FLEET_DOMAIN):
            return self.async_abort(reason="no_fleet")
        integration = await async_get_integration(self.hass, FLEET_DOMAIN)
        if not integration.is_built_in:
            return self.async_abort(reason="fleet_replaced")
        if user_input is not None:
            return self.async_create_entry(title="Tesla Fleet extras", data={})
        return self.async_show_form(step_id="user")
