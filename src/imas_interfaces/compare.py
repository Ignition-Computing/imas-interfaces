import yaml
from pathlib import Path
import click
from imas import IDSFactory, util


def _normalize_dd_version(version_str: str) -> str:
    """Normalize a DD version like '3.41' to '3.41.0'."""
    parts = version_str.split(".")
    while len(parts) < 3:
        parts.append("0")
    return ".".join(parts)


def _compute_missing_paths(path_list_1, path_list_2):
    missing_paths = []

    for path in path_list_1:
        if path not in path_list_2:
            missing_paths.append(path)

    return missing_paths


def _get_all_child_paths(list_full_IDS_path: list[str], dd_version: str) -> list:
    """Given a list of full IDS paths of the form IDS_name/IDS_node_path, return list of
    all lowest level child paths that start with full_IDS_path.

    Args:
        full_IDS_path: IDS path of the form IDS_name/IDS_node_path
        dd_version: version of Data Dictionary to use

    Returns:
        list of all lowest level child paths having the form IDS_name/IDS_node_path.
    """
    # Use same IDS instance to save time
    current_IDS_name = ""
    ids_instance = None

    all_paths = []

    for full_IDS_path in list_full_IDS_path:
        IDS_name = full_IDS_path.split("/")[0]
        IDS_path = full_IDS_path.replace(f"{IDS_name}/", "")

        if IDS_name != current_IDS_name:
            # Create empty IDS to extract child paths
            ids_instance = IDSFactory(dd_version).new(IDS_name)
            current_IDS_name = IDS_name

        # Search for lower level paths
        all_child_paths = [
            f"{IDS_name}/{child_path}"
            for child_path in util.find_paths(ids_instance, f"{IDS_path}/")
        ]

        if not all_child_paths:
            # No paths underneath, so full_IDS_path was lowest level child path
            all_paths.append(full_IDS_path)

        # Add all lowest level child paths
        all_paths += [
            path
            for path in all_child_paths
            if not util.find_paths(ids_instance, f"{path}/")
        ]

    return all_paths


def compare(interf_1_path: Path, interf_2_path: Path):

    with interf_1_path.open() as file:
        interf_dict_1 = yaml.safe_load(file)

    with interf_2_path.open() as file:
        interf_dict_2 = yaml.safe_load(file)

    # Get DD version
    dd_version_1 = _normalize_dd_version(interf_dict_1["data_dictionary_version"])
    dd_version_2 = _normalize_dd_version(interf_dict_2["data_dictionary_version"])

    # Get list of all input / output child paths.
    inpaths_1 = _get_all_child_paths(interf_dict_1["input_paths"], dd_version_1)

    inpaths_2 = _get_all_child_paths(interf_dict_2["input_paths"], dd_version_2)

    outpaths_1 = _get_all_child_paths(interf_dict_1["output_paths"], dd_version_1)
    outpaths_2 = _get_all_child_paths(interf_dict_2["output_paths"], dd_version_2)

    inpaths_in_1_missing_in_2 = _compute_missing_paths(inpaths_1, inpaths_2)
    inpaths_in_2_missing_in_1 = _compute_missing_paths(inpaths_2, inpaths_1)

    outpaths_in_1_missing_in_2 = _compute_missing_paths(outpaths_1, outpaths_2)
    outpaths_in_2_missing_in_1 = _compute_missing_paths(outpaths_2, outpaths_1)

    tabs = "\t\t\t\t"
    print("code version: ")
    print(interf_dict_1["version"])
    print(tabs + interf_dict_2["version"])
    print("DD version: ")
    print(interf_dict_1["data_dictionary_version"])
    print(tabs + interf_dict_2["data_dictionary_version"])
    print("DIFFERENCE")
    print(
        f"Input interface 1 ({len(inpaths_in_1_missing_in_2)} / {len(inpaths_1)})"
        + tabs
        + f"Input interface 2 ({len(inpaths_in_2_missing_in_1)} / {len(inpaths_2)} )"
    )
    print("\n".join(inpaths_in_1_missing_in_2))
    print(f"\n{tabs}" + f"\n{tabs}".join(inpaths_in_2_missing_in_1))
    print(
        f"Output interface 1 ({len(outpaths_in_1_missing_in_2)} / {len(outpaths_1)})"
        + tabs
        + f"Output interface 2 ({len(outpaths_in_2_missing_in_1)} / {len(outpaths_2)})"
    )
    print("\n".join(outpaths_in_1_missing_in_2))
    print(f"\n{tabs}" + f"\n{tabs}".join(outpaths_in_2_missing_in_1))


@click.command()
@click.argument("interf_1", type=Path)
@click.argument("interf_2", type=Path)
def main(interf_1, interf_2):

    with interf_1.open() as file:
        interf_dict_1 = yaml.safe_load(file)

    with interf_2.open() as file:
        interf_dict_2 = yaml.safe_load(file)

    compare(interf_dict_1, interf_dict_2)


if __name__ == "__main__":
    main()
