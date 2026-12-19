"""Base definitions for IAM device adapters."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FanSpec:
    """How to map a device's properties onto the HA fan entity."""

    power_property: str
    speed_property: str
    speed_max: int
    mode_property: str | None = None
    presets: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True)
class SwitchSpec:
    """A boolean device property exposed as a HA switch."""

    key: str
    translation_key: str
    property_key: str
    icon: str | None = None


@dataclass(frozen=True)
class SensorSpec:
    """A read-only device metric exposed as a HA sensor."""

    key: str
    translation_key: str
    value_fn: Callable[[Mapping[str, Any], Mapping[str, Any]], Any]
    attrs_fn: Callable[[Mapping[str, Any], Mapping[str, Any]], dict[str, Any] | None] | None = None
    unit: str | None = None
    device_class: Any | None = None
    state_class: Any | None = None
    icon: str | None = None


@dataclass(frozen=True)
class NumberSpec:
    """A numeric, writable device property exposed as a HA number entity."""

    key: str
    translation_key: str
    property_key: str
    minimum: float = 0
    maximum: float = 100
    step: float = 1
    unit: str | None = None
    icon: str | None = None


class DeviceAdapter:
    """Base class for a product category adapter (KJ, JS, JW, ...).

    ``config`` is the config entry data containing device metadata, the
    product config (``func_list``, ``filter_max_runtimes``) and account info.
    """

    category: str = ""

    def fan_spec(self, config: Mapping[str, Any]) -> FanSpec | None:
        return None

    def switch_specs(self, config: Mapping[str, Any]) -> list[SwitchSpec]:
        return []

    def sensor_specs(self, config: Mapping[str, Any]) -> list[SensorSpec]:
        return []

    def number_specs(self, config: Mapping[str, Any]) -> list[NumberSpec]:
        return []
