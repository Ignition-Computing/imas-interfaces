"""Validate IMAS interface YAML files."""

import difflib
import fnmatch
from functools import lru_cache
import logging
from pathlib import Path
from typing import Any

import yaml
from imas import setup_logging, IDSFactory, dd_zip, util

# imas logger
setup_logging.logger.setLevel(logging.ERROR)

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

VALID_DD_VERSIONS = dd_zip.dd_xml_versions()


def _normalize_dd_version(version_str: str) -> str:
    """Normalize a DD version like '3.41' to '3.41.0'."""
    parts = version_str.split(".")
    while len(parts) < 3:
        parts.append("0")
    return ".".join(parts)


@lru_cache(maxsize=None)
def _get_ids_names(dd_version: str) -> list[str]:
    return IDSFactory(dd_version).ids_names()


@lru_cache(maxsize=None)
def _get_valid_paths(dd_version: str, ids_name: str) -> set[str]:
    ids_instance = IDSFactory(dd_version).new(ids_name)
    return set(util.find_paths(ids_instance, ""))


def validate_file(path: Path, *, show_suggestions: bool = False) -> list[str]:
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

    dd_version = _resolve_dd_version(data, errors)
    if dd_version:
        for key in ("input_paths", "output_paths"):
            if key in data and isinstance(data[key], list):
                _check_ids_paths(
                    data[key], key, dd_version, errors,
                    show_suggestions=show_suggestions,
                )

    return errors


def _resolve_dd_version(data: dict[str, Any], errors: list[str]) -> str | None:
    """Resolve and validate the data_dictionary_version. Returns the normalized
    version string, or None if it cannot be resolved."""
    raw = data.get("data_dictionary_version")
    if not isinstance(raw, str):
        return None

    dd_version = _normalize_dd_version(raw)
    if dd_version not in VALID_DD_VERSIONS:
        errors.append(
            f"'data_dictionary_version': '{raw}' (resolved to {dd_version}) "
            f"is not an available Data Dictionary version"
        )
        return None

    return dd_version


def _check_ids_paths(
    paths: list[Any], key: str, dd_version: str, errors: list[str],
    *, show_suggestions: bool = False,
) -> None:
    """Check that each path refers to a valid IDS and a valid path within it."""
    ids_names = _get_ids_names(dd_version)

    for i, full_path in enumerate(paths):
        if not isinstance(full_path, str) or "/" not in full_path:
            continue

        ids_name = full_path.split("/")[0]
        ids_path = full_path[len(ids_name) + 1 :]

        if ids_name not in ids_names:
            errors.append(
                f"'{key}[{i}]': IDS name '{ids_name}' is not in "
                f"Data Dictionary version {dd_version}"
            )
            continue

        valid_paths = _get_valid_paths(dd_version, ids_name)

        is_wildcard = _has_wildcard(ids_path)
        if is_wildcard:
            path_valid = _wildcard_matches_any(ids_path, valid_paths)
        else:
            path_valid = ids_path in valid_paths

        if path_valid:
            continue

        msg = (
            f"'{key}[{i}]': path '{full_path}' does not match any path "
            f"in IDS '{ids_name}' for DD {dd_version}"
            if is_wildcard
            else f"'{key}[{i}]': path '{ids_path}' is not in "
            f"IDS '{ids_name}' for DD {dd_version}"
        )

        if show_suggestions:
            hint = _path_hint(ids_name, ids_path, dd_version, is_wildcard)
            if hint:
                msg += f". {hint}"

        errors.append(msg)


def _path_hint(
    ids_name: str, ids_path: str, dd_version: str, is_wildcard: bool
) -> str:
    """Build a hint string: either list DD versions where the path IS valid, or
    suggest close matches if it is not valid in any version."""
    valid_in_versions: list[str] = []
    for other_version in VALID_DD_VERSIONS:
        if other_version == dd_version:
            continue
        other_ids_names = _get_ids_names(other_version)
        if ids_name not in other_ids_names:
            continue
        other_paths = _get_valid_paths(other_version, ids_name)
        if is_wildcard:
            if _wildcard_matches_any(ids_path, other_paths):
                valid_in_versions.append(other_version)
        elif ids_path in other_paths:
            valid_in_versions.append(other_version)

    if valid_in_versions:
        return f"Path is valid in DD version(s): {', '.join(valid_in_versions)}"

    if is_wildcard:
        return ""

    valid_paths = _get_valid_paths(dd_version, ids_name)
    close = difflib.get_close_matches(ids_path, valid_paths, n=3, cutoff=0.6)
    if close:
        suggestions = ", ".join(close)
        return f"Did you mean: {suggestions}?"
    return ""


def _has_wildcard(path: str) -> bool:
    return "*" in path or "?" in path


def _wildcard_matches_any(pattern: str, valid_paths: set[str]) -> bool:
    return any(fnmatch.fnmatch(p, pattern) for p in valid_paths)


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
            errors.append(f"'{key}[{i}]' must be a string, got {type(item).__name__}")
        elif "/" not in item:
            errors.append(f"'{key}[{i}]': path '{item}' must contain at least one '/'")
