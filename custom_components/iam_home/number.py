"""Number platform for IAM Smart Home."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .adapters import NumberSpec
from .const import CONF_IOT_ID
from .coordinator import IamDeviceCoordinator
from .entity import IamDeviceEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IamDeviceCoordinator = entry.runtime_data
    if coordinator.adapter is None:
        return
    specs = coordinator.adapter.number_specs(entry.data)
    async_add_entities(IamNumber(coordinator, entry, spec) for spec in specs)


class IamNumber(IamDeviceEntity, NumberEntity):
    """Generic numeric-property entity driven by a NumberSpec."""

    _attr_mode = NumberMode.BOX

    def __init__(
        self,
        coordinator: IamDeviceCoordinator,
        entry: ConfigEntry,
        spec: NumberSpec,
    ) -> None:
        super().__init__(coordinator, entry, translation_key=spec.translation_key)
        self._spec = spec
        self._attr_unique_id = f"{entry.data[CONF_IOT_ID]}_{spec.key}"
        self._attr_native_min_value = spec.minimum
        self._attr_native_max_value = spec.maximum
        self._attr_native_step = spec.step
        self._attr_native_unit_of_measurement = spec.unit
        if spec.icon:
            self._attr_icon = spec.icon

    @property
    def native_value(self) -> float | None:
        value = self.device_data.get(self._spec.property_key)
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_properties(
            {self._spec.property_key: int(round(value))}
        )
