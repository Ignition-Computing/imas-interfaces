"""Validate IMAS interface YAML files."""

import difflib
import fnmatch
from functools import lru_cache
import logging
import re
from pathlib import Path
from typing import Any

import yaml
from imas import setup_logging, IDSFactory, dd_zip, util

# imas logger
setup_logging.logger.setLevel(logging.ERROR)

REQUIRED_KEYS = [
    "code_name",
    "url",
    "code_version",
    "schema_version",
    "dd_version",
    "paths",
]

OPTIONAL_KEYS = [
    "executable_name",
]

ALL_KEYS = set(REQUIRED_KEYS + OPTIONAL_KEYS)

EXPECTED_KEY_ORDER = [
    "code_name",
    "executable_name",
    "url",
    "code_version",
    "schema_version",
    "dd_version",
    "paths",
]

GROUPING_KEYS = {"all_of", "any_of", "all_or_none"}

VALID_ANNOTATION_KEYS = {"allowed_values", "value_range", "same_shape_as"}

VALID_DD_VERSIONS = dd_zip.dd_xml_versions()

_INLINE_INDEX_RE = re.compile(r"\(\d+(?::\d+)?\)")


def _normalize_dd_version(version_str: str) -> str:
    """Normalize a DD version like '3.41' to '3.41.0'."""
    parts = version_str.split(".")
    while len(parts) < 3:
        parts.append("0")
    return ".".join(parts)


def _strip_inline_indexing(path: str) -> str:
    """Remove inline indexing like (1) or (1:5) from a path."""
    return _INLINE_INDEX_RE.sub("", path)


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

    for key in ("code_name", "url", "code_version"):
        if key in data:
            _check_string(data, key, errors)

    if "schema_version" in data:
        _check_string(data, "schema_version", errors)

    if "dd_version" in data:
        _check_dd_version_type(data, errors)

    if "executable_name" in data:
        _check_executable_name(data, errors)

    if "paths" in data:
        _check_paths_structure(data["paths"], errors)

    dd_version = _resolve_dd_version(data, errors)
    if dd_version and "paths" in data and isinstance(data["paths"], list):
        all_paths = _collect_paths(data["paths"])
        _check_ids_paths(
            all_paths, dd_version, errors,
            show_suggestions=show_suggestions,
        )

    return errors


def _check_dd_version_type(data: dict[str, Any], errors: list[str]) -> None:
    val = data["dd_version"]
    if not isinstance(val, str):
        if isinstance(val, (int, float)):
            errors.append(
                f"'dd_version' must be a quoted string, got {type(val).__name__} "
                f"({val}). Use dd_version: \"{val}\" in the YAML file."
            )
        else:
            errors.append(
                f"'dd_version' must be a string, got {type(val).__name__}"
            )


def _resolve_dd_version(data: dict[str, Any], errors: list[str]) -> str | None:
    """Resolve and validate the dd_version. Returns the normalized
    version string, or None if it cannot be resolved."""
    raw = data.get("dd_version")
    if isinstance(raw, (int, float)):
        raw = str(raw)
    if not isinstance(raw, str):
        return None

    dd_version = _normalize_dd_version(raw)
    if dd_version not in VALID_DD_VERSIONS:
        errors.append(
            f"'dd_version': '{raw}' (resolved to {dd_version}) "
            f"is not an available Data Dictionary version"
        )
        return None

    return dd_version


def _check_executable_name(data: dict[str, Any], errors: list[str]) -> None:
    val = data["executable_name"]
    if val is None:
        return
    if isinstance(val, str):
        return
    if isinstance(val, list):
        for i, item in enumerate(val):
            if not isinstance(item, str):
                errors.append(
                    f"'executable_name[{i}]' must be a string, "
                    f"got {type(item).__name__}"
                )
        return
    errors.append(
        f"'executable_name' must be a string, list of strings, or empty, "
        f"got {type(val).__name__}"
    )


def _check_paths_structure(paths: Any, errors: list[str]) -> None:
    """Validate the top-level 'paths' structure."""
    if not isinstance(paths, list):
        errors.append(f"'paths' must be a list, got {type(paths).__name__}")
        return
    if not paths:
        errors.append("'paths' must not be empty")
        return

    for i, group in enumerate(paths):
        _check_group(group, f"paths[{i}]", errors)


def _check_group(group: Any, context: str, errors: list[str]) -> None:
    """Validate a grouping dict (all_of, any_of, all_or_none)."""
    if not isinstance(group, dict):
        errors.append(
            f"'{context}': expected a grouping (all_of, any_of, or all_or_none), "
            f"got {type(group).__name__}"
        )
        return

    keys = set(group.keys())
    grouping_keys = keys & GROUPING_KEYS
    if not grouping_keys:
        errors.append(
            f"'{context}': expected a grouping key (all_of, any_of, or all_or_none), "
            f"found: {', '.join(sorted(keys))}"
        )
        return

    if len(keys) > 1:
        errors.append(
            f"'{context}': grouping must have exactly one key, "
            f"found: {', '.join(sorted(keys))}"
        )
        return

    key = grouping_keys.pop()
    items = group[key]
    if not isinstance(items, list):
        errors.append(
            f"'{context}.{key}': must be a list, got {type(items).__name__}"
        )
        return
    if not items:
        errors.append(f"'{context}.{key}': must not be empty")
        return

    for j, item in enumerate(items):
        _check_path_item(item, f"{context}.{key}[{j}]", errors)


def _check_path_item(item: Any, context: str, errors: list[str]) -> None:
    """Validate a single item inside a grouping list."""
    if isinstance(item, str):
        if "/" not in item:
            errors.append(f"'{context}': path '{item}' must contain at least one '/'")
        return

    if isinstance(item, dict):
        keys = set(item.keys())
        if keys & GROUPING_KEYS:
            _check_group(item, context, errors)
            return

        if len(keys) != 1:
            errors.append(
                f"'{context}': annotated path must have exactly one key (the path), "
                f"found {len(keys)}"
            )
            return

        path_key = next(iter(keys))
        if not isinstance(path_key, str):
            errors.append(
                f"'{context}': path key must be a string, "
                f"got {type(path_key).__name__}"
            )
            return

        if "/" not in path_key:
            errors.append(
                f"'{context}': path '{path_key}' must contain at least one '/'"
            )

        annotation = item[path_key]
        if isinstance(annotation, dict):
            _check_annotation(annotation, context, errors)
        elif annotation is not None:
            errors.append(
                f"'{context}': annotation for '{path_key}' must be a mapping, "
                f"got {type(annotation).__name__}"
            )
        return

    errors.append(
        f"'{context}': expected a path string, annotated path, or nested grouping, "
        f"got {type(item).__name__}"
    )


def _check_annotation(annotation: dict, context: str, errors: list[str]) -> None:
    """Validate annotation keys on a path."""
    unknown = set(annotation.keys()) - VALID_ANNOTATION_KEYS
    if unknown:
        errors.append(
            f"'{context}': unknown annotation keys: {', '.join(sorted(unknown))}"
        )

    if "allowed_values" in annotation:
        val = annotation["allowed_values"]
        if not isinstance(val, list):
            errors.append(
                f"'{context}': 'allowed_values' must be a list, "
                f"got {type(val).__name__}"
            )

    if "value_range" in annotation:
        val = annotation["value_range"]
        if not isinstance(val, str):
            errors.append(
                f"'{context}': 'value_range' must be a string, "
                f"got {type(val).__name__}"
            )

    if "same_shape_as" in annotation:
        val = annotation["same_shape_as"]
        if not isinstance(val, str):
            errors.append(
                f"'{context}': 'same_shape_as' must be a string, "
                f"got {type(val).__name__}"
            )


def _collect_paths(paths_structure: list) -> list[str]:
    """Recursively collect all IDS path strings from the paths structure."""
    result = []
    for item in paths_structure:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            keys = set(item.keys())
            if keys & GROUPING_KEYS:
                key = (keys & GROUPING_KEYS).pop()
                sub_items = item[key]
                if isinstance(sub_items, list):
                    result.extend(_collect_paths(sub_items))
            else:
                path_key = next(iter(keys), None)
                if isinstance(path_key, str):
                    result.append(path_key)
    return result


def _check_ids_paths(
    paths: list[str], dd_version: str, errors: list[str],
    *, show_suggestions: bool = False,
) -> None:
    """Check that each path refers to a valid IDS and a valid path within it."""
    ids_names = _get_ids_names(dd_version)

    for full_path in paths:
        if "/" not in full_path:
            continue

        stripped = _strip_inline_indexing(full_path)
        ids_name = stripped.split("/")[0]
        ids_path = stripped[len(ids_name) + 1:]

        if ids_name not in ids_names:
            errors.append(
                f"IDS name '{ids_name}' (from '{full_path}') is not in "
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

        if is_wildcard:
            msg = (
                f"path '{full_path}' does not match any path "
                f"in IDS '{ids_name}' for DD {dd_version}"
            )
        else:
            msg = (
                f"path '{full_path}' is not in "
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
