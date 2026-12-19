"""IAM Smart Home integration (心够智家 cloud)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import IamXingooApi
from .const import (
    CONF_IM_SIGN,
    CONF_TOKEN,
    CONF_USER_NAME,
    PLATFORMS,
)
from .coordinator import IamDeviceCoordinator

type IamHomeConfigEntry = ConfigEntry[IamDeviceCoordinator]


async def async_setup_entry(
    hass: HomeAssistant, entry: IamHomeConfigEntry
) -> bool:
    """Set up an IAM device entry."""
    api = IamXingooApi(async_get_clientsession(hass))
    api.set_auth(
        entry.data[CONF_TOKEN],
        entry.data[CONF_USER_NAME],
        entry.data.get(CONF_IM_SIGN, ""),
    )
    coordinator = IamDeviceCoordinator(hass, entry, api)
    if coordinator.adapter is None:
        raise ConfigEntryNotReady("未找到该品类的设备适配器")
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: IamHomeConfigEntry
) -> bool:
    """Unload an IAM device entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
