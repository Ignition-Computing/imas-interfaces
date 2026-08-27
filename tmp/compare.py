import yaml
from pathlib import Path
import click


def _compute_missing_paths(path_list_1, path_list_2):
    missing_paths = []

    for path in path_list_1:
        if path not in path_list_2:
            missing_paths.append(path)

    return missing_paths


def compare(interf_dict_1, interf_dict_2):

    inpaths_1 = interf_dict_1["input_paths"]
    inpaths_2 = interf_dict_2["input_paths"]

    outpaths_1 = interf_dict_1["output_paths"]
    outpaths_2 = interf_dict_2["output_paths"]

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
        f"Input interface 1 ({len(inpaths_in_1_missing_in_2)})"
        + tabs
        + f"Input interface 2 ({len(inpaths_in_2_missing_in_1)})"
    )
    print("\n".join(inpaths_in_1_missing_in_2))
    print(f"\n{tabs}" + f"\n{tabs}".join(inpaths_in_2_missing_in_1))
    print(
        f"Output interface 1 ({len(outpaths_in_1_missing_in_2)})"
        + tabs
        + f"Output interface 2 ({len(outpaths_in_2_missing_in_1)})"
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
