"""Check whether a dataset contains the paths of an interface definition."""

import fnmatch
import re
from pathlib import Path
from typing import Any

import yaml
from imas import DBEntry
from imas.exception import DataEntryException

GROUPING_KEYS = {"all_of", "any_of", "all_or_none"}

_INLINE_INDEX_RE = re.compile(r"\(\d+(?::\d+)?\)")


def check_dataset(dataset_path: Path, interface_path: Path) -> list[str]:
    """Check which paths from the interface are missing in the dataset.

    Returns a list of human-readable messages for missing/unsatisfied paths.
    """
    with open(interface_path) as f:
        interface = yaml.safe_load(f)

    paths_structure = interface.get("paths", [])
    if not paths_structure:
        return []

    dataset = DBEntry(dataset_path, "r")
    try:
        cache: dict[str, tuple[list[str], set[str]]] = {}
        messages: list[str] = []

        for group in paths_structure:
            if not isinstance(group, dict):
                continue
            grouping = set(group.keys()) & GROUPING_KEYS
            if not grouping:
                continue
            key = grouping.pop()
            items = group[key]
            if isinstance(items, list):
                _check_group(dataset, cache, key, items, messages)

        return messages
    finally:
        dataset.close()


def _check_group(
    dataset: DBEntry,
    cache: dict,
    group_type: str,
    items: list,
    messages: list[str],
) -> None:
    """Check a group and populate messages with human-readable errors."""
    if group_type == "all_of":
        for item in items:
            if isinstance(item, dict) and set(item.keys()) & GROUPING_KEYS:
                key = (set(item.keys()) & GROUPING_KEYS).pop()
                _check_group(dataset, cache, key, item[key], messages)
            else:
                path = _extract_path(item)
                if path and not _is_path_filled(dataset, cache, path):
                    messages.append(path)

    elif group_type == "any_of":
        if not any(_is_item_satisfied(dataset, cache, item) for item in items):
            alternatives = [_describe_alternative(item) for item in items]
            messages.append(
                "any_of not satisfied, need one of: "
                + "; ".join(alternatives)
            )

    elif group_type == "all_or_none":
        present = []
        missing = []
        for item in items:
            path = _extract_path(item)
            if not path:
                continue
            if _is_path_filled(dataset, cache, path):
                present.append(path)
            else:
                missing.append(path)
        if present and missing:
            messages.append(
                f"all_or_none partially satisfied: "
                f"found {', '.join(present)} "
                f"but missing {', '.join(missing)}"
            )


def _is_item_satisfied(dataset: DBEntry, cache: dict, item: Any) -> bool:
    """Recursively check if an item is satisfied in the dataset."""
    path = _extract_path(item)
    if path is not None:
        return _is_path_filled(dataset, cache, path)

    if isinstance(item, dict):
        grouping = set(item.keys()) & GROUPING_KEYS
        if grouping:
            key = grouping.pop()
            sub_items = item[key]
            if not isinstance(sub_items, list):
                return False
            if key == "all_of":
                return all(
                    _is_item_satisfied(dataset, cache, i) for i in sub_items
                )
            if key == "any_of":
                return any(
                    _is_item_satisfied(dataset, cache, i) for i in sub_items
                )
            if key == "all_or_none":
                results = [
                    _is_item_satisfied(dataset, cache, i) for i in sub_items
                ]
                return all(results) or not any(results)

    return True


def _is_path_filled(dataset: DBEntry, cache: dict, full_path: str) -> bool:
    """Check if a single IDS path is present in the dataset."""
    stripped = _strip_inline_indexing(full_path)
    if "/" not in stripped:
        return False

    ids_name = stripped.split("/")[0]
    ids_path = stripped[len(ids_name) + 1:]

    if ids_name not in cache:
        filled = _get_filled_paths(dataset, ids_name)
        cache[ids_name] = (filled, set(filled))

    filled_list, filled_set = cache[ids_name]

    if "*" in ids_path or "?" in ids_path:
        return any(fnmatch.fnmatch(p, ids_path) for p in filled_list)

    return ids_path in filled_set


def _extract_path(item: Any) -> str | None:
    """Extract the IDS path string from a path item (string or annotated dict)."""
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        keys = set(item.keys())
        if not (keys & GROUPING_KEYS):
            path_key = next(iter(keys), None)
            if isinstance(path_key, str):
                return path_key
    return None


def _describe_alternative(item: Any) -> str:
    """Describe a single alternative for any_of error messages."""
    path = _extract_path(item)
    if path is not None:
        return path

    if isinstance(item, dict):
        grouping = set(item.keys()) & GROUPING_KEYS
        if grouping:
            key = grouping.pop()
            sub_items = item[key]
            if isinstance(sub_items, list):
                parts = [_describe_alternative(sub) for sub in sub_items]
                if key == "all_of":
                    return "(" + " + ".join(parts) + ")"
                return "(" + " | ".join(parts) + ")"

    return str(item)


def _strip_inline_indexing(path: str) -> str:
    """Remove inline indexing like (1) or (1:5) from a path."""
    return _INLINE_INDEX_RE.sub("", path)


def _get_filled_paths(dataset: DBEntry, ids_name: str) -> list[str]:
    try:
        return dataset.list_filled_paths(ids_name)
    except DataEntryException:
        return []
