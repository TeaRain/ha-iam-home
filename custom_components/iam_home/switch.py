"""Switch platform for IAM Smart Home."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .adapters import SwitchSpec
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
    specs = coordinator.adapter.switch_specs(entry.data)
    async_add_entities(
        IamSwitch(coordinator, entry, spec) for spec in specs
    )


class IamSwitch(IamDeviceEntity, SwitchEntity):
    """Generic boolean-property switch driven by a SwitchSpec."""

    def __init__(
        self,
        coordinator: IamDeviceCoordinator,
        entry: ConfigEntry,
        spec: SwitchSpec,
    ) -> None:
        super().__init__(coordinator, entry, translation_key=spec.translation_key)
        self._spec = spec
        self._attr_unique_id = f"{entry.data[CONF_IOT_ID]}_{spec.key}"
        if spec.icon:
            self._attr_icon = spec.icon

    @property
    def is_on(self) -> bool:
        return self.device_data.get(self._spec.property_key) == 1

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_properties({self._spec.property_key: 1})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_properties({self._spec.property_key: 0})
