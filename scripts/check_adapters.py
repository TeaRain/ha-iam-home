#!/usr/bin/env python3
"""Validate IAM Smart Home device adapters without importing Home Assistant.

Checks:
  * every adapters/<name>.py (except base.py) exposes ADAPTER = <Class>()
  * adapter classes declare a unique, non-empty ``category``
  * every SwitchSpec/SensorSpec/NumberSpec translation_key exists in
    strings.json and all translation files
  * every adapter category is listed in docs/supported-devices.md (and no
    stale categories remain in the document)
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = ROOT / "custom_components" / "iam_home"
ADAPTER_DIR = INTEGRATION / "adapters"
SUPPORTED_DOC = ROOT / "docs" / "supported-devices.md"
TRANSLATION_FILES = [
    INTEGRATION / "strings.json",
    INTEGRATION / "translations" / "en.json",
    INTEGRATION / "translations" / "zh-Hans.json",
]

SPEC_PLATFORM = {
    "SwitchSpec": "switch",
    "SensorSpec": "sensor",
    "NumberSpec": "number",
}

CATEGORY_RE = re.compile(r"^[A-Z][A-Z0-9]{1,3}$")


def _string_constants(tree: ast.Module) -> dict[str, str]:
    constants: dict[str, str] = {}
    for statement in tree.body:
        if isinstance(statement, ast.Assign):
            if isinstance(statement.value, ast.Constant) and isinstance(
                statement.value.value, str
            ):
                for target in statement.targets:
                    if isinstance(target, ast.Name):
                        constants[target.id] = statement.value.value
    return constants


def _adapter_class(tree: ast.Module) -> str | None:
    for statement in tree.body:
        if not isinstance(statement, ast.Assign):
            continue
        if not any(
            isinstance(target, ast.Name) and target.id == "ADAPTER"
            for target in statement.targets
        ):
            continue
        value = statement.value
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
            return value.func.id
    return None


def _class_category(tree: ast.Module, class_name: str) -> str | None:
    constants = _string_constants(tree)
    for statement in tree.body:
        if not isinstance(statement, ast.ClassDef) or statement.name != class_name:
            continue
        for item in statement.body:
            if isinstance(item, ast.Assign):
                targets, value = item.targets, item.value
            elif isinstance(item, ast.AnnAssign):
                targets, value = [item.target], item.value
            else:
                continue
            if not any(
                isinstance(target, ast.Name) and target.id == "category"
                for target in targets
            ):
                continue
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                return value.value.strip()
            if isinstance(value, ast.Name) and value.id in constants:
                return constants[value.id].strip()
    return None


def _spec_translation_key(call: ast.Call) -> str | None:
    for keyword in call.keywords:
        if keyword.arg == "translation_key":
            if isinstance(keyword.value, ast.Constant) and isinstance(
                keyword.value.value, str
            ):
                return keyword.value.value
    if len(call.args) >= 2 and isinstance(call.args[1], ast.Constant):
        value = call.args[1].value
        if isinstance(value, str):
            return value
    return None


def _has_translation(data: dict[str, Any], platform: str, key: str) -> bool:
    entity = data.get("entity")
    if not isinstance(entity, dict):
        return False
    platform_data = entity.get(platform)
    if not isinstance(platform_data, dict):
        return False
    entry = platform_data.get(key)
    return isinstance(entry, dict) and bool(entry.get("name"))


def _documented_categories(path: Path) -> list[tuple[int, str]]:
    rows: list[tuple[int, str]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if not cells:
            continue
        category = cells[0].strip("`").strip()
        if CATEGORY_RE.fullmatch(category):
            rows.append((line_number, category))
    return rows


def validate() -> list[str]:
    errors: list[str] = []
    translations: dict[Path, dict[str, Any]] = {}
    for path in TRANSLATION_FILES:
        try:
            translations[path] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            errors.append(f"{path.relative_to(ROOT)}: cannot read JSON: {error}")

    if not ADAPTER_DIR.is_dir():
        return [f"adapter directory does not exist: {ADAPTER_DIR}"]

    adapter_files = sorted(
        path
        for path in ADAPTER_DIR.glob("*.py")
        if path.name not in {"__init__.py", "base.py"} and not path.name.startswith("_")
    )
    categories: dict[str, Path] = {}
    for path in adapter_files:
        rel = path.relative_to(ROOT)
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError) as error:
            errors.append(f"{rel}: cannot parse: {error}")
            continue
        class_name = _adapter_class(tree)
        if class_name is None:
            errors.append(f"{rel}: missing ADAPTER = <AdapterClass>()")
            continue
        category = _class_category(tree, class_name)
        if not category:
            errors.append(f"{rel}: {class_name}.category must be a non-empty string")
            continue
        key = category.upper()
        if key in categories:
            errors.append(
                f"{rel}: duplicate adapter category {category!r} "
                f"(already used by {categories[key].relative_to(ROOT)})"
            )
            continue
        categories[key] = path

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                continue
            platform = SPEC_PLATFORM.get(node.func.id)
            if platform is None:
                continue
            translation_key = _spec_translation_key(node)
            if not translation_key:
                errors.append(
                    f"{rel}:{node.lineno}: {node.func.id} is missing translation_key"
                )
                continue
            for translation_path, data in translations.items():
                if not _has_translation(data, platform, translation_key):
                    errors.append(
                        f"{rel}:{node.lineno}: {platform}.{translation_key} missing in "
                        f"{translation_path.relative_to(ROOT)}"
                    )

    try:
        documented = _documented_categories(SUPPORTED_DOC)
    except OSError as error:
        errors.append(f"{SUPPORTED_DOC.relative_to(ROOT)}: cannot read: {error}")
        documented = []

    documented_map: dict[str, int] = {}
    for line_number, category in documented:
        key = category.upper()
        if key in documented_map:
            errors.append(
                f"{SUPPORTED_DOC.relative_to(ROOT)}:{line_number}: duplicate category "
                f"{category!r} (first on line {documented_map[key]})"
            )
            continue
        documented_map[key] = line_number

    for key in sorted(set(categories) - set(documented_map)):
        errors.append(
            f"{SUPPORTED_DOC.relative_to(ROOT)}: adapter category {key!r} is not listed"
        )
    for key in sorted(set(documented_map) - set(categories)):
        errors.append(
            f"{SUPPORTED_DOC.relative_to(ROOT)}:{documented_map[key]}: category {key!r} "
            "has no adapter file"
        )

    if not errors:
        print(f"Validated {len(categories)} adapter(s): {', '.join(sorted(categories))}")
    return errors


def main() -> int:
    errors = validate()
    if errors:
        print("Adapter validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
