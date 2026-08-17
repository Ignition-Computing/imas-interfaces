"""Check whether a dataset contains the input paths of an interface definition."""

import fnmatch
from pathlib import Path
from typing import Any

import yaml
from imas import DBEntry
from imas.exception import DataEntryException


def check_dataset(dataset_path: Path, interface_path: Path) -> list[str]:
    """Check which input_paths from the interface are missing in the dataset.

    Returns a list of human-readable messages for missing paths.
    """
    with open(interface_path) as f:
        interface = yaml.safe_load(f)

    input_paths: list[str] = interface.get("input_paths", [])
    if not input_paths:
        return []

    dataset = DBEntry(dataset_path, "r")
    try:
        return _check_paths(dataset, input_paths)
    finally:
        dataset.close()


def _check_paths(dataset: DBEntry, input_paths: list[str]) -> list[str]:
    missing: list[str] = []

    for full_path in input_paths:
        if not isinstance(full_path, str) or "/" not in full_path:
            continue

        ids_name = full_path.split("/")[0]
        ids_path = full_path[len(ids_name) + 1 :]

        filled = _get_filled_paths(dataset, ids_name)

        if "*" in ids_path or "?" in ids_path:
            if not any(fnmatch.fnmatch(p, ids_path) for p in filled):
                missing.append(full_path)
        elif ids_path not in filled:
            missing.append(full_path)

    return missing


def _get_filled_paths(dataset: DBEntry, ids_name: str) -> list[str]:
    try:
        return dataset.list_filled_paths(ids_name)
    except DataEntryException:
        return []
