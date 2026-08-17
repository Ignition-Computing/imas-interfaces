"""Validate IMAS interface YAML files."""

from pathlib import Path
from typing import Any

import yaml


REQUIRED_KEYS = [
    "name",
    "url",
    "version",
    "data_dictionary_version",
    "interface_source_files",
    "input_paths",
    "output_paths",
]

OPTIONAL_KEYS = [
    "notes",
]

ALL_KEYS = set(REQUIRED_KEYS + OPTIONAL_KEYS)

EXPECTED_KEY_ORDER = [
    "name",
    "url",
    "version",
    "data_dictionary_version",
    "interface_source_files",
    "notes",
    "input_paths",
    "output_paths",
]


def validate_file(path: Path) -> list[str]:
    """Validate an IMAS interface YAML file. Returns a list of error messages."""
    errors: list[str] = []

    text = path.read_text(encoding="utf-8")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        errors.append(f"Invalid YAML: {exc}")
        return errors

    if not isinstance(data, dict):
        errors.append(
            f"Expected a YAML mapping at the top level, got {type(data).__name__}"
        )
        return errors

    for key in REQUIRED_KEYS:
        if key not in data:
            errors.append(f"Missing required key: '{key}'")

    unknown = set(data.keys()) - ALL_KEYS
    if unknown:
        errors.append(f"Unknown keys: {', '.join(sorted(unknown))}")

    _check_key_order(data, errors)

    if "name" in data:
        _check_string(data, "name", errors)

    if "url" in data:
        _check_string(data, "url", errors)

    if "version" in data:
        _check_string(data, "version", errors)

    if "data_dictionary_version" in data:
        _check_string(data, "data_dictionary_version", errors)

    if "notes" in data:
        _check_string(data, "notes", errors)

    if "interface_source_files" in data:
        _check_string_or_list_of_strings(data, "interface_source_files", errors)

    if "input_paths" in data:
        _check_path_list(data, "input_paths", errors)

    if "output_paths" in data:
        _check_path_list(data, "output_paths", errors)

    return errors


def _check_key_order(data: dict[str, Any], errors: list[str]) -> None:
    present_keys = list(data.keys())
    expected_order = [k for k in EXPECTED_KEY_ORDER if k in data]
    if present_keys != expected_order:
        errors.append(
            f"Keys are not in the expected order. "
            f"Expected: {', '.join(expected_order)}; "
            f"got: {', '.join(present_keys)}"
        )


def _check_string(data: dict[str, Any], key: str, errors: list[str]) -> None:
    if not isinstance(data[key], str):
        errors.append(f"'{key}' must be a string, got {type(data[key]).__name__}")


def _check_string_or_list_of_strings(
    data: dict[str, Any], key: str, errors: list[str]
) -> None:
    value = data[key]
    if isinstance(value, str):
        return
    if isinstance(value, list):
        for i, item in enumerate(value):
            if not isinstance(item, str):
                errors.append(
                    f"'{key}[{i}]' must be a string, got {type(item).__name__}"
                )
    else:
        errors.append(
            f"'{key}' must be a string or list of strings, "
            f"got {type(value).__name__}"
        )


def _check_path_list(data: dict[str, Any], key: str, errors: list[str]) -> None:
    value = data[key]
    if not isinstance(value, list):
        errors.append(f"'{key}' must be a list, got {type(value).__name__}")
        return
    if not value:
        errors.append(f"'{key}' must not be empty")
        return
    for i, item in enumerate(value):
        if not isinstance(item, str):
            errors.append(
                f"'{key}[{i}]' must be a string, got {type(item).__name__}"
            )
        elif "/" not in item:
            errors.append(
                f"'{key}[{i}]': path '{item}' must contain at least one '/'"
            )
