"""Adapter for IAM KJ-series air purifiers (KJ800F-M8, KJ500F, ...)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
    CONCENTRATION_MILLIGRAMS_PER_CUBIC_METER,
    PERCENTAGE,
    UnitOfTemperature,
)

from ..const import (
    CONF_FILTER_MAX_RUNTIMES,
    CONF_FUNC_LIST,
    DEFAULT_FILTER_MAX_RUNTIME,
)
from .base import DeviceAdapter, FanSpec, NumberSpec, SensorSpec, SwitchSpec

WORK_MODE_SMART = 1
WORK_MODE_SLEEP = 2
PRESET_SMART = "智能"
PRESET_SLEEP = "睡眠"

LEVEL_NAMES: dict[int, str] = {
    1: "优",
    2: "良",
    3: "中",
    4: "差",
}


def _level_name(data: Mapping[str, Any], key: str) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    try:
        return LEVEL_NAMES.get(int(value), str(value))
    except (TypeError, ValueError):
        return str(value)


def _level_attrs(key: str):
    def _attrs(
        data: Mapping[str, Any], config: Mapping[str, Any]
    ) -> dict[str, Any] | None:
        value = data.get(key)
        if value is None:
            return None
        attrs: dict[str, Any] = {"level": value}
        try:
            attrs["level_name"] = LEVEL_NAMES.get(int(value))
        except (TypeError, ValueError):
            pass
        return attrs

    return _attrs


def _filter_max_runtime(config: Mapping[str, Any]) -> int:
    runtimes = config.get(CONF_FILTER_MAX_RUNTIMES)
    if isinstance(runtimes, (list, tuple)) and runtimes:
        try:
            value = int(runtimes[0] or 0)
        except (TypeError, ValueError):
            value = 0
        if value > 0:
            return value
    return DEFAULT_FILTER_MAX_RUNTIME


def _filter_remaining_percent(
    data: Mapping[str, Any], config: Mapping[str, Any]
) -> int | None:
    used = data.get("FilterRunTime")
    max_runtime = _filter_max_runtime(config)
    if used is None or max_runtime <= 0:
        return None
    try:
        used_int = int(used)
    except (TypeError, ValueError):
        return None
    remaining = max(0, max_runtime - used_int)
    return round(remaining * 100 / max_runtime)


def _filter_attrs(
    data: Mapping[str, Any], config: Mapping[str, Any]
) -> dict[str, Any] | None:
    used = data.get("FilterRunTime")
    if used is None:
        return None
    max_runtime = _filter_max_runtime(config)
    try:
        used_int = int(used)
    except (TypeError, ValueError):
        return None
    return {
        "used_hours": used_int,
        "max_hours": max_runtime,
        "remaining_hours": max(0, max_runtime - used_int),
    }


class KJAdapter(DeviceAdapter):
    """Air purifier adapter."""

    category = "KJ"

    def fan_spec(self, config: Mapping[str, Any]) -> FanSpec | None:
        return FanSpec(
            power_property="PowerSwitch",
            speed_property="WindSpeed",
            speed_max=5,
            mode_property="WorkMode",
            presets=(
                (PRESET_SMART, WORK_MODE_SMART),
                (PRESET_SLEEP, WORK_MODE_SLEEP),
            ),
        )

    def switch_specs(self, config: Mapping[str, Any]) -> list[SwitchSpec]:
        specs = [
            SwitchSpec("uv", "uv", "UVSwitch", "mdi:lightbulb-on-outline"),
            SwitchSpec("ions", "ions", "IonsSwitch", "mdi:weather-windy"),
            SwitchSpec("child_lock", "child_lock", "ChildLockSwitch", "mdi:lock"),
        ]
        funcs = config.get(CONF_FUNC_LIST)
        has_trust = False
        if isinstance(funcs, Mapping):
            try:
                has_trust = bool(int(funcs.get("hasTrust") or 0))
            except (TypeError, ValueError):
                has_trust = False
        if has_trust:
            specs.append(
                SwitchSpec(
                    "trusteeship",
                    "trusteeship",
                    "Trusteeship",
                    "mdi:robot-outline",
                )
            )
        return specs

    def sensor_specs(self, config: Mapping[str, Any]) -> list[SensorSpec]:
        return [
            SensorSpec(
                key="pm25",
                translation_key="pm25",
                value_fn=lambda d, c: d.get("PM25"),
                attrs_fn=_level_attrs("PM25Level"),
                unit=CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
                device_class=SensorDeviceClass.PM25,
                state_class=SensorStateClass.MEASUREMENT,
                icon="mdi:blur",
            ),
            SensorSpec(
                key="hcho",
                translation_key="hcho",
                value_fn=lambda d, c: d.get("HCHO"),
                attrs_fn=_level_attrs("HCHOLevel"),
                unit=CONCENTRATION_MILLIGRAMS_PER_CUBIC_METER,
                state_class=SensorStateClass.MEASUREMENT,
                icon="mdi:molecule",
            ),
            SensorSpec(
                key="tvoc_level",
                translation_key="tvoc_level",
                value_fn=lambda d, c: _level_name(d, "TVOCLevel"),
                attrs_fn=_level_attrs("TVOCLevel"),
                icon="mdi:air-filter",
            ),
            SensorSpec(
                key="temperature",
                translation_key="temperature",
                value_fn=lambda d, c: d.get("CurrentTemperature"),
                unit=UnitOfTemperature.CELSIUS,
                device_class=SensorDeviceClass.TEMPERATURE,
                state_class=SensorStateClass.MEASUREMENT,
            ),
            SensorSpec(
                key="humidity",
                translation_key="humidity",
                value_fn=lambda d, c: d.get("CurrentHumidity"),
                unit=PERCENTAGE,
                device_class=SensorDeviceClass.HUMIDITY,
                state_class=SensorStateClass.MEASUREMENT,
            ),
            SensorSpec(
                key="filter_life",
                translation_key="filter_life",
                value_fn=_filter_remaining_percent,
                attrs_fn=_filter_attrs,
                unit=PERCENTAGE,
                state_class=SensorStateClass.MEASUREMENT,
                icon="mdi:air-filter",
            ),
            SensorSpec(
                key="timing_remain",
                translation_key="timing_remain",
                value_fn=lambda d, c: d.get("TimingRemain"),
                attrs_fn=lambda d, c: (
                    {"timing_off_hours": d.get("TimingOff")}
                    if d.get("TimingOff") is not None
                    else None
                ),
                unit="min",
                state_class=SensorStateClass.MEASUREMENT,
                icon="mdi:timer-outline",
            ),
        ]

    def number_specs(self, config: Mapping[str, Any]) -> list[NumberSpec]:
        return [
            NumberSpec(
                key="timing_off",
                translation_key="timing_off",
                property_key="TimingOff",
                minimum=0,
                maximum=12,
                step=1,
                unit="h",
                icon="mdi:timer-outline",
            ),
        ]


ADAPTER = KJAdapter()
