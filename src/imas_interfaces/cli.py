"""CLI for IMAS interface validation."""

from pathlib import Path

import click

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
