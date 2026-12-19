"""Device adapter registry for IAM Smart Home.

Every ``adapters/<name>.py`` module (except ``base.py``) must expose::

    ADAPTER = XxxAdapter()

where ``XxxAdapter`` subclasses :class:`DeviceAdapter` and declares a unique
``category`` (e.g. ``"KJ"``). Adapters are discovered automatically so
contributors do not need to edit a central registry file.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path
import pkgutil

from .base import DeviceAdapter, FanSpec, NumberSpec, SensorSpec, SwitchSpec

_ADAPTERS: dict[str, DeviceAdapter] | None = None


def _load_adapters() -> dict[str, DeviceAdapter]:
    package_name = __package__ or ""
    package_path = Path(__file__).parent
    adapters: dict[str, DeviceAdapter] = {}
    for module_info in pkgutil.iter_modules([str(package_path)]):
        name = module_info.name
        if name.startswith("_") or name == "base":
            continue
        module = import_module(f"{package_name}.{name}")
        adapter = getattr(module, "ADAPTER", None)
        category = getattr(adapter, "category", None)
        if (
            not isinstance(adapter, DeviceAdapter)
            or not isinstance(category, str)
            or not category.strip()
        ):
            raise ValueError(
                f"adapters/{name}.py must expose ADAPTER = <DeviceAdapter>() "
                "with a non-empty category"
            )
        key = category.strip().upper()
        if key in adapters:
            raise ValueError(f"duplicate adapter category: {category}")
        adapters[key] = adapter
    return adapters


def load_adapters() -> dict[str, DeviceAdapter]:
    """Load and cache all adapter modules."""
    global _ADAPTERS
    if _ADAPTERS is None:
        _ADAPTERS = _load_adapters()
    return _ADAPTERS


def get_adapter(category: str | None) -> DeviceAdapter | None:
    """Return the adapter for a product category (KJ, JS, JW, ...)."""
    if not category:
        return None
    return load_adapters().get(str(category).upper())


__all__ = [
    "DeviceAdapter",
    "FanSpec",
    "NumberSpec",
    "SensorSpec",
    "SwitchSpec",
    "get_adapter",
    "load_adapters",
]
