"""Translate IMAS interface YAML files to a different Data Dictionary version."""

import fnmatch
from functools import lru_cache
from pathlib import Path

import yaml
from imas import IDSFactory, dd_zip, util
from imas.ids_convert import dd_version_map_from_factories

VALID_DD_VERSIONS = dd_zip.dd_xml_versions()


def _normalize_dd_version(version_str: str) -> str:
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


@lru_cache(maxsize=None)
def _get_version_map(ids_name: str, source_version: str, target_version: str):
    """Build the NBC path map from source to target DD version for an IDS."""
    f_source = IDSFactory(source_version)
    f_target = IDSFactory(target_version)
    vmap, source_is_old = dd_version_map_from_factories(ids_name, f_source, f_target)
    if source_is_old:
        return vmap.old_to_new
    return vmap.new_to_old


def translate_interface(
    interface_path: Path, target_version: str
) -> tuple[str, list[str]]:
    """Translate an interface YAML file to a target DD version.

    Returns (yaml_output, untranslated_paths).
    """
    with open(interface_path) as f:
        data = yaml.safe_load(f)

    target_normalized = _normalize_dd_version(target_version)
    if target_normalized not in VALID_DD_VERSIONS:
        raise ValueError(
            f"'{target_version}' (resolved to {target_normalized}) "
            f"is not an available Data Dictionary version"
        )

    raw_source = data.get("data_dictionary_version")
    if not isinstance(raw_source, str):
        raise ValueError("YAML file has no valid 'data_dictionary_version'")
    source_normalized = _normalize_dd_version(raw_source)
    if source_normalized not in VALID_DD_VERSIONS:
        raise ValueError(
            f"Source DD version '{raw_source}' (resolved to {source_normalized}) "
            f"is not an available Data Dictionary version"
        )

    if source_normalized == target_normalized:
        raise ValueError(
            f"Source DD version '{raw_source}' (resolved to {source_normalized}) "
            f"equals the target DD version '{target_version}'"
        )

    untranslated: list[str] = []

    for key in ("input_paths", "output_paths"):
        if key not in data or not isinstance(data[key], list):
            continue

        new_paths = []
        for full_path in data[key]:
            translated = _translate_path(
                full_path, source_normalized, target_normalized
            )
            if translated is not None:
                new_paths.append(translated)
            else:
                untranslated.append(full_path)

        data[key] = new_paths

    data["data_dictionary_version"] = target_version

    output = yaml.safe_dump(data, sort_keys=False, default_flow_style=False)

    if untranslated:
        output += f"\n# Paths that could not be translated to DD {target_version}:\n"
        for path in untranslated:
            output += f"#   {path}\n"

    return output, untranslated


def _translate_path(
    full_path: str, source_version: str, target_version: str
) -> str | None:
    """Translate a single IDS path to the target DD version.

    Returns the translated path, or None if translation is not possible.
    """
    if not isinstance(full_path, str) or "/" not in full_path:
        return full_path

    ids_name = full_path.split("/")[0]
    ids_path = full_path[len(ids_name) + 1 :]

    target_ids_names = _get_ids_names(target_version)
    if ids_name not in target_ids_names:
        return None

    # Check the NBC rename map for a known migration
    nbc_map = _get_version_map(ids_name, source_version, target_version)
    if ids_path in nbc_map.path:
        new_path = nbc_map.path[ids_path]
        if new_path is not None:
            return f"{ids_name}/{new_path}"
        return None

    # Path not in the rename map: check if it exists as-is in target version
    valid_paths = _get_valid_paths(target_version, ids_name)

    is_wildcard = "*" in ids_path or "?" in ids_path
    if is_wildcard:
        if any(fnmatch.fnmatch(p, ids_path) for p in valid_paths):
            return full_path
        return None

    if ids_path in valid_paths:
        return full_path

    return None
