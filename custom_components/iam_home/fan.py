"""Fan platform for IAM Smart Home."""

from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .adapters import FanSpec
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
    spec = coordinator.adapter.fan_spec(entry.data)
    if spec is None:
        return
    async_add_entities([IamFan(coordinator, entry, spec)])


class IamFan(IamDeviceEntity, FanEntity):
    """Generic fan entity driven by a device adapter's FanSpec."""

    _attr_supported_features = (
        FanEntityFeature.TURN_ON
        | FanEntityFeature.TURN_OFF
        | FanEntityFeature.SET_SPEED
        | FanEntityFeature.PRESET_MODE
    )
    _attr_icon = "mdi:air-purifier"

    def __init__(
        self,
        coordinator: IamDeviceCoordinator,
        entry: ConfigEntry,
        spec: FanSpec,
    ) -> None:
        super().__init__(coordinator, entry)
        self._spec = spec
        self._attr_unique_id = f"{entry.data[CONF_IOT_ID]}_fan"
        self._attr_speed_count = spec.speed_max
        self._percent_per_gear = max(1, 100 // spec.speed_max)

    def _percent_to_gear(self, percentage: int) -> int:
        gear = round(percentage / self._percent_per_gear)
        return max(1, min(self._spec.speed_max, gear))

    @property
    def is_on(self) -> bool:
        return self.device_data.get(self._spec.power_property) == 1

    @property
    def percentage(self) -> int | None:
        gear = self.device_data.get(self._spec.speed_property)
        if not isinstance(gear, int) or not 1 <= gear <= self._spec.speed_max:
            return None
        return gear * self._percent_per_gear

    @property
    def preset_modes(self) -> list[str]:
        return [label for label, _ in self._spec.presets]

    @property
    def preset_mode(self) -> str | None:
        if not self._spec.mode_property:
            return None
        mode = self.device_data.get(self._spec.mode_property)
        for label, value in self._spec.presets:
            if mode == value:
                return label
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {}
        if self._spec.mode_property:
            attrs["mode_raw"] = self.device_data.get(self._spec.mode_property)
        attrs["speed_raw"] = self.device_data.get(self._spec.speed_property)
        return attrs

    def _preset_value(self, preset_mode: str) -> int:
        for label, value in self._spec.presets:
            if label == preset_mode:
                return value
        raise HomeAssistantError(f"不支持的模式: {preset_mode}")

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        props: dict[str, Any] = {self._spec.power_property: 1}
        if preset_mode is not None and self._spec.mode_property:
            props[self._spec.mode_property] = self._preset_value(preset_mode)
        if percentage is not None and percentage > 0:
            props[self._spec.speed_property] = self._percent_to_gear(percentage)
        await self.coordinator.async_set_properties(props)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_properties({self._spec.power_property: 0})

    async def async_set_percentage(self, percentage: int) -> None:
        if percentage <= 0:
            await self.async_turn_off()
            return
        props: dict[str, Any] = {
            self._spec.speed_property: self._percent_to_gear(percentage)
        }
        if not self.is_on:
            props[self._spec.power_property] = 1
        await self.coordinator.async_set_properties(props)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if not self._spec.mode_property:
            raise HomeAssistantError("此设备不支持模式切换")
        await self.coordinator.async_set_properties(
            {self._spec.mode_property: self._preset_value(preset_mode)}
        )
