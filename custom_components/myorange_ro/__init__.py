"""My Orange România integration."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import MyOrangeClient, OrangeAuthError, OrangeError
from .const import CONF_REFRESH_TOKEN, CONF_SCAN_HOURS, DEFAULT_SCAN_HOURS, DOMAIN

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR]

type MyOrangeConfigEntry = ConfigEntry["MyOrangeCoordinator"]


class MyOrangeCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls My Orange."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: MyOrangeClient) -> None:
        hours = entry.options.get(CONF_SCAN_HOURS, DEFAULT_SCAN_HOURS)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(hours=hours),
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            data = await self.client.fetch()
        except OrangeAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except OrangeError as err:
            raise UpdateFailed(str(err)) from err
        # Persist a rotated refresh token so restarts don't need the password grant.
        token = self.client.refresh_token
        if token and token != self.config_entry.data.get(CONF_REFRESH_TOKEN):
            self.hass.config_entries.async_update_entry(
                self.config_entry, data={**self.config_entry.data, CONF_REFRESH_TOKEN: token}
            )
        return data


async def async_setup_entry(hass: HomeAssistant, entry: MyOrangeConfigEntry) -> bool:
    client = MyOrangeClient(
        async_get_clientsession(hass),
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
        entry.data.get(CONF_REFRESH_TOKEN),
    )
    coordinator = MyOrangeCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload_on_options))
    return True


async def _reload_on_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: MyOrangeConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
