"""Shared entity helpers for IAM Smart Home."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_IOT_ID,
    CONF_MODEL,
    CONF_PRODUCT_NAME,
    DEFAULT_PRODUCT_NAME,
    DOMAIN,
)
from .coordinator import IamDeviceCoordinator


def build_device_info(entry: ConfigEntry) -> DeviceInfo:
    """Return the HA device info for an IAM device."""
    device_id = entry.data[CONF_IOT_ID]
    return DeviceInfo(
        identifiers={(DOMAIN, device_id)},
        name=entry.title or entry.data.get(CONF_PRODUCT_NAME) or DEFAULT_PRODUCT_NAME,
        manufacturer="IAM",
        model=entry.data.get(CONF_MODEL) or entry.data.get(CONF_PRODUCT_NAME),
    )


class IamDeviceEntity(CoordinatorEntity[IamDeviceCoordinator]):
    """Base class for IAM device entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: IamDeviceCoordinator,
        entry: ConfigEntry,
        translation_key: str | None = None,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._device_id: str = entry.data[CONF_IOT_ID]
        if translation_key is not None:
            self._attr_translation_key = translation_key
        self._attr_device_info = build_device_info(entry)

    @property
    def device_data(self) -> dict[str, Any]:
        return self.coordinator.data or {}
