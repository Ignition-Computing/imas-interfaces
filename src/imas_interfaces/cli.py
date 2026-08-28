"""CLI for IMAS interface validation."""

from pathlib import Path

import click

from imas_interfaces.check_dataset import check_dataset
from imas_interfaces.translate import translate_interface
from imas_interfaces.validate import validate_file
from imas_interfaces.compare import compare


@click.group()
def main():
    """IMAS standard interface tools."""


@main.command()
@click.argument("files", nargs=-1, required=True, type=click.Path(exists=True))
@click.option(
    "--show-suggestions",
    is_flag=True,
    default=False,
    help="Show which DD versions a path is valid in, or suggest similar paths.",
)
def validate(files: tuple[str, ...], show_suggestions: bool):
    """Validate one or more IMAS interface YAML files.

    Example: imas-interfaces validate interfaces/NICE.yaml
    """
    has_errors = False

    for filepath in files:
        path = Path(filepath)
        errors = validate_file(path, show_suggestions=show_suggestions)

        if errors:
            has_errors = True
            click.secho(f"{path.name}: FAILED", fg="red", bold=True)
            for error in errors:
                click.echo(f"  - {error}")
        else:
            click.secho(f"{path.name}: OK", fg="green")

    raise SystemExit(1 if has_errors else 0)


@main.command()
@click.argument("file", type=click.Path(exists=True, path_type=Path))
@click.argument("target_version", type=str)
@click.option(
    "-o",
    "--output",
    type=click.Path(path_type=Path),
    default=None,
    help="Write output to a file instead of stdout.",
)
def translate(file: Path, target_version: str, output: Path | None):
    """Translate an interface YAML file to a different DD version.

    Example: imas-interfaces translate interfaces/CHEASE.yaml 3.42.0
    """
    try:
        yaml_output, untranslated = translate_interface(file, target_version)
    except ValueError as exc:
        click.secho(str(exc), fg="red")
        raise SystemExit(1)

    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(yaml_output, encoding="utf-8")
        click.secho(f"Written to {output}", fg="green")
    else:
        click.echo(yaml_output, nl=False)

    if untranslated:
        click.secho(
            f"{len(untranslated)} path(s) could not be translated.",
            fg="yellow",
            err=True,
        )


@main.command("check_dataset")
@click.argument("dataset", type=click.Path(exists=True, path_type=Path))
@click.argument("interface", type=click.Path(exists=True, path_type=Path))
def check_dataset_cmd(dataset: Path, interface: Path):
    """Check whether a dataset contains the input paths of an interface.

    Example: imas-interfaces check_dataset iter-105027_4.1.0.nc interfaces/EFIT++.yaml
    """
    errors = validate_file(interface)
    if errors:
        click.secho(f"Provided interface {interface.name} has syntax issues", fg="red")
        raise SystemExit(1)

    missing = check_dataset(dataset, interface)

    if missing:
        click.secho(
            f"Dataset is missing {len(missing)} input path(s) "
            f"required by {interface.name}:",
            fg="red",
            bold=True,
        )
        for path in missing:
            click.echo(f"  - {path}")
        raise SystemExit(1)
    else:
        click.secho(f"Dataset contains all input paths of {interface.name}", fg="green")


@main.command("compare")
@click.argument("interf_1_path", type=click.Path(exists=True, path_type=Path))
@click.argument("interf_2_path", type=click.Path(exists=True, path_type=Path))
def compare_interfaces(interf_1_path, interf_2_path):
    """Compare two interfaces and show which IDS paths are not present in both
    YAML files.
    """

    errors = validate_file(interf_1_path)
    if errors:
        click.secho(
            f"Provided interface {interf_1_path.name} has syntax issues", fg="red"
        )
        raise SystemExit(1)

    errors = validate_file(interf_2_path)
    if errors:
        click.secho(
            f"Provided interface {interf_2_path.name} has syntax issues", fg="red"
        )
        raise SystemExit(1)

    compare(interf_1_path, interf_2_path)
