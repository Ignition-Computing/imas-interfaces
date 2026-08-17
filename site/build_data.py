import json
import os
import re
import sys

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from imas_interfaces.validate import validate_file
from pathlib import Path

INTERFACES_DIR = Path(os.path.join(os.path.dirname(__file__), "..", "interfaces"))
OUT_FILE = os.path.join(os.path.dirname(__file__), "data.js")

GROUPING_KEYS = {"all_of", "any_of", "all_or_none"}

_PATH_ERROR_RE = re.compile(
    r"^path '(.+?)' is not in IDS '(.+?)'"
)
_NO_MATCH_RE = re.compile(
    r"^path '(.+?)' does not match any path in IDS '(.+?)'"
)
_BAD_IDS_RE = re.compile(
    r"^IDS name '(.+?)' \(from '(.+?)'\) is not in"
)


def classify_errors(errors):
    """Split validation errors into path-level issues and structural issues."""
    invalid_paths = set()
    structural_errors = []

    for msg in errors:
        m = _PATH_ERROR_RE.match(msg)
        if m:
            full_path = m.group(1)
            invalid_paths.add(full_path)
            continue

        m = _NO_MATCH_RE.match(msg)
        if m:
            full_path = m.group(1)
            invalid_paths.add(full_path)
            continue

        m = _BAD_IDS_RE.match(msg)
        if m:
            full_path = m.group(2)
            invalid_paths.add(full_path)
            continue

        structural_errors.append(msg)

    return sorted(invalid_paths), structural_errors


def collect_flat_paths(items):
    """Recursively extract all path strings from a paths structure."""
    result = []
    for item in items:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            keys = set(item.keys())
            grouping = keys & GROUPING_KEYS
            if grouping:
                key = grouping.pop()
                sub = item[key]
                if isinstance(sub, list):
                    result.extend(collect_flat_paths(sub))
            else:
                path_key = next(iter(keys), None)
                if isinstance(path_key, str):
                    result.append(path_key)
    return result


def load_interface_file(fpath):
    """Load a single interface YAML file and return its data dict."""
    with open(fpath, "r") as f:
        try:
            doc = yaml.safe_load(f)
        except yaml.YAMLError as exc:
            return {
                "file": fpath.name,
                "rel_path": str(fpath.relative_to(INTERFACES_DIR)),
                "executable_name": None,
                "code_name": None,
                "url": None,
                "code_version": None,
                "dd_version": None,
                "schema_version": None,
                "paths_structure": [],
                "flat_paths": [],
                "invalid_paths": [],
                "structural_errors": [f"Invalid YAML: {exc}"],
            }

    if not isinstance(doc, dict):
        return None

    errors = validate_file(fpath)
    invalid_paths, structural_errors = classify_errors(errors)

    paths_structure = doc.get("paths", [])
    flat_paths = collect_flat_paths(paths_structure) if paths_structure else []

    dd_version = doc.get("dd_version")
    if isinstance(dd_version, (int, float)):
        dd_version = str(dd_version)

    code_version = doc.get("code_version")
    if isinstance(code_version, (int, float)):
        code_version = str(code_version)

    return {
        "file": fpath.name,
        "rel_path": str(fpath.relative_to(INTERFACES_DIR)),
        "executable_name": doc.get("executable_name"),
        "code_name": doc.get("code_name"),
        "url": doc.get("url"),
        "code_version": code_version,
        "dd_version": dd_version,
        "schema_version": doc.get("schema_version"),
        "paths_structure": paths_structure,
        "flat_paths": flat_paths,
        "invalid_paths": invalid_paths,
        "structural_errors": structural_errors,
    }


def load_codes():
    codes = []

    for code_dir in sorted(INTERFACES_DIR.iterdir()):
        if not code_dir.is_dir():
            continue

        code_id = code_dir.name
        input_dir = code_dir / "input_interfaces"
        output_dir = code_dir / "output_interfaces"

        input_interfaces = []
        output_interfaces = []

        if input_dir.is_dir():
            for fpath in sorted(input_dir.glob("*.yaml")):
                data = load_interface_file(fpath)
                if data:
                    input_interfaces.append(data)

        if output_dir.is_dir():
            for fpath in sorted(output_dir.glob("*.yaml")):
                data = load_interface_file(fpath)
                if data:
                    output_interfaces.append(data)

        if not input_interfaces and not output_interfaces:
            continue

        first = input_interfaces[0] if input_interfaces else output_interfaces[0]

        all_input_paths = []
        for iface in input_interfaces:
            all_input_paths.extend(iface["flat_paths"])

        all_output_paths = []
        for iface in output_interfaces:
            all_output_paths.extend(iface["flat_paths"])

        codes.append({
            "id": code_id,
            "code_name": first.get("code_name", code_id),
            "url": first.get("url"),
            "code_version": first.get("code_version"),
            "dd_version": first.get("dd_version"),
            "schema_version": first.get("schema_version"),
            "input_interfaces": input_interfaces,
            "output_interfaces": output_interfaces,
            "all_input_paths": all_input_paths,
            "all_output_paths": all_output_paths,
        })

    return codes


def main():
    codes = load_codes()
    with open(OUT_FILE, "w") as f:
        f.write("// Auto-generated by build_data.py — do not edit by hand.\n")
        f.write("const CODES = ")
        json.dump(codes, f, indent=2)
        f.write(";\n")
    total_interfaces = sum(
        len(c["input_interfaces"]) + len(c["output_interfaces"]) for c in codes
    )
    print(f"Wrote {len(codes)} codes ({total_interfaces} interface files) to {OUT_FILE}")


if __name__ == "__main__":
    main()
