# imas-interfaces

Command-line tools for validating IMAS interface definitions and checking datasets against them.

## Installation

```bash
pip install -e .
```

## Usage

### Validate interface files

Check that one or more YAML interface definitions have correct syntax and that all Data Dictionary paths are valid:

```bash
imas-interfaces validate interfaces/NICE.yaml
imas-interfaces validate interfaces/*.yaml
```

When a path is invalid, use `--show-suggestions` to see which DD versions it *is* valid in, or get suggestions for similar paths (note: this is slower):

```bash
imas-interfaces validate --show-suggestions interfaces/ASCOT.yaml
```

### Check a dataset against an interface

Verify that a dataset (e.g. a NetCDF file) contains all `input_paths` required by an interface:

```bash
imas-interfaces check_dataset iter-105027_4.1.0.nc interfaces/EFIT++.yaml
```

The interface file is validated first; if it has syntax issues the check is aborted early.

## Web app

An interactive overview of the interface definitions is available in the `site/` folder. To serve it locally:

```bash
uv run python -m http.server -d site/ 8000
```

Then open http://localhost:8000 in your browser.

### Add interface

Add an interface to the folder `interfaces`, check that it validates using
`imas-interfaces validate` and rebuild with `uv run python site/build_data.py`.
