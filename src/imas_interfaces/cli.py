"""CLI for IMAS interface validation."""

from pathlib import Path

import click

from imas_interfaces.check_dataset import check_dataset
from imas_interfaces.validate import validate_file


@click.group()
def main():
    """IMAS standard interface tools."""


@main.command()
@click.argument("files", nargs=-1, required=True, type=click.Path(exists=True))
@click.option(
    "--show-suggestions", is_flag=True, default=False,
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


@main.command("check_dataset")
@click.argument("dataset", type=click.Path(exists=True, path_type=Path))
@click.argument("interface", type=click.Path(exists=True, path_type=Path))
def check_dataset_cmd(dataset: Path, interface: Path):
    """Check whether a dataset contains the paths of an interface.

    Example: imas-interfaces check_dataset iter-105027_4.1.0.nc interfaces/TORAX/input_interfaces/torax_input.yaml
    """
    errors = validate_file(interface)
    if errors:
        click.secho(
            f"Provided interface {interface.name} has syntax issues", fg="red"
        )
        raise SystemExit(1)

    missing = check_dataset(dataset, interface)

    if missing:
        click.secho(
            f"Dataset does not satisfy {len(missing)} requirement(s) "
            f"of {interface.name}:",
            fg="red", bold=True,
        )
        for msg in missing:
            click.echo(f"  - {msg}")
        raise SystemExit(1)
    else:
        click.secho(
            f"Dataset satisfies all paths of {interface.name}", fg="green"
        )
