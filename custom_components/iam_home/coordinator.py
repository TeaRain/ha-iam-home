"""Data update coordinator for IAM Smart Home devices."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .adapters import DeviceAdapter, get_adapter
from .api import (
    IamAuthError,
    IamConnectionError,
    IamError,
    IamXingooApi,
)
from .const import CONF_IOT_ID, CONF_PRODUCT_CATEGORY, DEFAULT_UPDATE_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)

REFRESH_DELAY_SECONDS = 2.5


class IamDeviceCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll device properties for a single IAM device and push commands."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: IamXingooApi,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_UPDATE_INTERVAL),
            config_entry=entry,
        )
        self.entry = entry
        self.api = api
        self.device_id: str = entry.data[CONF_IOT_ID]
        self.adapter: DeviceAdapter | None = get_adapter(
            entry.data.get(CONF_PRODUCT_CATEGORY)
        )
        self._write_lock = asyncio.Lock()
        self._refresh_task: asyncio.Task[None] | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.api.async_get_properties(self.device_id)
        except IamAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except IamConnectionError as err:
            raise UpdateFailed(f"无法连接心够云: {err}") from err
        except IamError as err:
            raise UpdateFailed(str(err)) from err

    async def async_set_properties(self, properties: dict[str, Any]) -> None:
        """Send a property map to the device, then optimistically update state."""
        if not properties:
            return
        async with self._write_lock:
            try:
                await self.api.async_oper_cmd(self.device_id, properties)
            except IamAuthError as err:
                self.entry.async_start_reauth(self.hass)
                raise HomeAssistantError("登录已失效，请重新配置心够智家账号") from err
            except IamError as err:
                raise HomeAssistantError(f"控制指令下发失败: {err}") from err

        data = dict(self.data or {})
        data.update(properties)
        self.async_set_updated_data(data)
        self._schedule_delayed_refresh()

    def _schedule_delayed_refresh(self) -> None:
        if self._refresh_task and not self._refresh_task.done():
            self._refresh_task.cancel()
        self._refresh_task = self.hass.async_create_task(self._delayed_refresh())

    async def _delayed_refresh(self) -> None:
        try:
            await asyncio.sleep(REFRESH_DELAY_SECONDS)
            await self.async_refresh()
        except asyncio.CancelledError:
            return
