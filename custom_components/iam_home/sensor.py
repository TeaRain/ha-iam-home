"""Sensor platform for IAM Smart Home."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .adapters import SensorSpec
from .const import CONF_IOT_ID
from .coordinator import IamDeviceCoordinator
from .entity import IamDeviceEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IamDeviceCoordinator = entry.runtime_data
    if coordinator.adapter is None:
        return
    specs = coordinator.adapter.sensor_specs(entry.data)
    async_add_entities(
        IamSensor(coordinator, entry, spec) for spec in specs
    )


class IamSensor(IamDeviceEntity, SensorEntity):
    """Generic sensor driven by a SensorSpec."""

    def __init__(
        self,
        coordinator: IamDeviceCoordinator,
        entry: ConfigEntry,
        spec: SensorSpec,
    ) -> None:
        super().__init__(coordinator, entry, translation_key=spec.translation_key)
        self._spec = spec
        self._attr_unique_id = f"{entry.data[CONF_IOT_ID]}_{spec.key}"
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_device_class = spec.device_class
        self._attr_state_class = spec.state_class
        if spec.icon:
            self._attr_icon = spec.icon

    @property
    def native_value(self) -> Any:
        try:
            return self._spec.value_fn(self.device_data, self._entry.data)
        except (TypeError, ValueError, KeyError):
            _LOGGER.debug("Failed to read sensor %s", self._spec.key, exc_info=True)
            return None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self._spec.attrs_fn is None:
            return None
        try:
            return self._spec.attrs_fn(self.device_data, self._entry.data)
        except (TypeError, ValueError, KeyError):
            return None
