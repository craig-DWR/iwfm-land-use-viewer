"""Build a standalone viewer from one project JSON using the existing workflow."""

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from viewer_metadata import load_dataset_configuration
from viewer_presentation import DEFAULT_DESIGN_TOKENS_PATH, load_design_tokens
from viewer_publication import (
    publish_file_pair,
    validate_distinct_output_paths,
    validate_output_path,
)


class ProjectError(ValueError):
    pass


@dataclass(frozen=True)
class Project:
    schema_version: int
    config_path: Path
    model_directory: Path | None
    rootzone_main: Path
    preprocessor_main: Path
    simulation_main: Path | None
    presentation_config: Path
    dataset_config: Path | None
    dataset: dict[str, str] | None
    design_tokens: Path
    design_tokens_custom: bool
    zone_definition: Path | None
    coverage_start: str | None
    start_year: int
    export_start_year: int | None
    export_end_year: int | None
    utm_zone: int
    imagery: str
    output_html: Path
    snapshot_directory: Path | None
    overwrite: bool
    snapshot_overwrite: bool
    keep_backup: bool
    snapshot_keep_backup: bool


def read_json(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ProjectError(f"config: cannot read JSON at {path}: {error}") from error
    if not isinstance(value, dict):
        raise ProjectError(f"config: expected a JSON object at {path}")
    return value


def fields(value, required, optional, setting):
    if not isinstance(value, dict):
        raise ProjectError(f"{setting}: expected an object")
    missing = set(required) - set(value)
    unknown = set(value) - set(required) - set(optional)
    if missing or unknown:
        raise ProjectError(
            f"{setting}: missing fields {sorted(missing)}; unsupported fields {sorted(unknown)}"
        )


def resolve_path(base, value, setting, *, kind=None):
    """Resolve a project path against its declared base directory."""
    if not isinstance(value, str) or not value.strip():
        raise ProjectError(f"{setting}: supply a nonempty relative path or an absolute path")
    path = Path(value.replace("\\", "/"))
    path = (base / path).resolve() if not path.is_absolute() else path.resolve()
    if kind == "file" and not path.is_file():
        raise ProjectError(f"{setting}: input file does not exist: {path}")
    if kind == "directory" and not path.is_dir():
        raise ProjectError(f"{setting}: directory does not exist: {path}")
    return path


def resolve_output_path(base, value, setting):
    """Resolve an output without following its final symlink or reparse point."""
    if not isinstance(value, str) or not value.strip():
        raise ProjectError(f"{setting}: supply a nonempty relative path or an absolute path")
    path = Path(value.replace("\\", "/"))
    return Path(os.path.abspath(path if path.is_absolute() else base / path))


def load_project(config_path):
    path = Path(config_path).resolve()
    config = read_json(path)
    schema_version = config.get("version")
    if type(schema_version) is not int or schema_version not in (1, 2):
        raise ProjectError("version: supported project formats are 1 and 2")
    required = [
        "version",
        "reader",
        "inputs",
        "presentation_config",
        "map",
        "coordinates",
        "units",
        "imagery",
        "output_html",
    ]
    optional = [
        "coverage_start",
        "snapshot_directory",
        "overwrite",
        "snapshot_overwrite",
        "keep_backup",
        "snapshot_keep_backup",
        "standalone_export_period",
    ]
    if schema_version == 2:
        required.append("dataset_config")
        optional.extend(["design_tokens"])
    fields(
        config,
        required,
        optional,
        "project",
    )
    if config["reader"] != "iwfm-io":
        raise ProjectError("reader: the only supported value is iwfm-io (exactly 2.18.0)")
    inputs = config["inputs"]
    input_optional = ["simulation_main", "zone_definition"]
    if schema_version == 2:
        input_optional.append("model_directory")
    fields(
        inputs,
        ["rootzone_main", "preprocessor_main"],
        input_optional,
        "inputs",
    )
    base = path.parent
    model_directory = (
        resolve_path(base, inputs["model_directory"], "inputs.model_directory", kind="directory")
        if "model_directory" in inputs
        else None
    )
    input_base = model_directory or base
    root = resolve_path(input_base, inputs["rootzone_main"], "inputs.rootzone_main", kind="file")
    pp = resolve_path(
        input_base, inputs["preprocessor_main"], "inputs.preprocessor_main", kind="file"
    )
    simulation = (
        resolve_path(input_base, inputs["simulation_main"], "inputs.simulation_main", kind="file")
        if inputs.get("simulation_main")
        else None
    )
    zone = (
        resolve_path(input_base, inputs["zone_definition"], "inputs.zone_definition", kind="file")
        if inputs.get("zone_definition")
        else None
    )
    presentation = resolve_path(
        base, config["presentation_config"], "presentation_config", kind="file"
    )
    dataset_config = (
        resolve_path(base, config["dataset_config"], "dataset_config", kind="file")
        if schema_version == 2
        else None
    )
    try:
        dataset = load_dataset_configuration(dataset_config) if dataset_config is not None else None
    except ValueError as error:
        raise ProjectError(f"dataset_config: {error}") from error
    design_tokens_custom = schema_version == 2 and "design_tokens" in config
    design_tokens = (
        resolve_path(base, config["design_tokens"], "design_tokens", kind="file")
        if design_tokens_custom
        else DEFAULT_DESIGN_TOKENS_PATH.resolve()
    )
    try:
        load_design_tokens(design_tokens)
    except ValueError as error:
        raise ProjectError(f"design_tokens: {error}") from error
    if not simulation and not config.get("coverage_start"):
        raise ProjectError(
            "inputs.simulation_main or coverage_start: supply an authoritative coverage beginning"
        )
    if config.get("coverage_start") is not None and (
        not isinstance(config["coverage_start"], str) or not config["coverage_start"].strip()
    ):
        raise ProjectError(
            "coverage_start: expected a nonempty ISO date/datetime or IWFM timestamp string"
        )
    fields(config["map"], ["start_year"], [], "map")
    year = config["map"]["start_year"]
    if type(year) is not int or not 1 <= year <= 9999:
        raise ProjectError("map.start_year: expected an integer calendar year")
    export_start_year = None
    export_end_year = None
    if "standalone_export_period" in config:
        export_period = config["standalone_export_period"]
        fields(
            export_period,
            [],
            ["start_year", "end_year"],
            "standalone_export_period",
        )
        export_start_year = export_period.get("start_year")
        export_end_year = export_period.get("end_year")
        if not export_period:
            raise ProjectError("standalone_export_period: provide start_year, end_year, or both")
        if "start_year" in export_period and (
            type(export_start_year) is not int or not 1 <= export_start_year <= 9999
        ):
            raise ProjectError(
                "standalone_export_period.start_year: expected an integer calendar year"
            )
        if "end_year" in export_period and (
            type(export_end_year) is not int or not 1 <= export_end_year <= 9998
        ):
            raise ProjectError(
                "standalone_export_period.end_year: expected an integer calendar year from 1 through 9998"
            )
        if (
            export_start_year is not None
            and export_end_year is not None
            and export_start_year > export_end_year
        ):
            raise ProjectError("standalone_export_period.start_year must not be after end_year")
        if export_start_year is not None and export_start_year < year:
            raise ProjectError(
                "standalone_export_period.start_year must be at least map.start_year; "
                "build a snapshot with an earlier map.start_year to retain earlier chart coverage"
            )
        if export_end_year is not None and export_end_year < year:
            raise ProjectError("standalone_export_period.end_year must include map.start_year")
    coordinates = config["coordinates"]
    fields(
        coordinates,
        ["datum", "projection", "hemisphere", "zone", "units"],
        [],
        "coordinates",
    )
    for key, expected in [
        ("datum", "NAD83"),
        ("projection", "UTM"),
        ("hemisphere", "north"),
        ("units", "metres"),
    ]:
        if coordinates[key] != expected:
            raise ProjectError(
                f"coordinates.{key}: current geometry requires {expected!r}; found {coordinates[key]!r}"
            )
    utm_zone = coordinates["zone"]
    if type(utm_zone) is not int or not 1 <= utm_zone <= 60:
        raise ProjectError("coordinates.zone: expected an integer UTM zone from 1 through 60")
    fields(config["units"], ["model_area"], [], "units")
    if config["units"]["model_area"] != "square_feet":
        raise ProjectError(
            "units.model_area: current input normalization requires verified square_feet"
        )
    if config["imagery"] not in ("current", "historical-naip"):
        raise ProjectError("imagery: supported values are current and historical-naip")
    output = resolve_output_path(base, config["output_html"], "output_html")
    overwrite = config.get("overwrite", False)
    if type(overwrite) is not bool:
        raise ProjectError("overwrite: expected true or false")
    snapshot_overwrite = config.get("snapshot_overwrite", False)
    if type(snapshot_overwrite) is not bool:
        raise ProjectError("snapshot_overwrite: expected true or false")
    keep_backup = config.get("keep_backup", False)
    if type(keep_backup) is not bool:
        raise ProjectError("keep_backup: expected true or false")
    snapshot_keep_backup = config.get("snapshot_keep_backup", False)
    if type(snapshot_keep_backup) is not bool:
        raise ProjectError("snapshot_keep_backup: expected true or false")
    if keep_backup and not overwrite:
        raise ProjectError("keep_backup: requires overwrite=true")
    if snapshot_keep_backup and not snapshot_overwrite:
        raise ProjectError("snapshot_keep_backup: requires snapshot_overwrite=true")
    if output.suffix.lower() not in (".html", ".htm"):
        raise ProjectError(f"output_html: use an .html or .htm filename: {output}")
    export_sidecar = output.with_name(output.name + ".provenance.json")
    try:
        protected = [
            path
            for path in (
                path,
                root,
                pp,
                simulation,
                zone,
                presentation,
                dataset_config,
                design_tokens if design_tokens_custom else None,
            )
            if path is not None
        ]
        validate_output_path(
            output,
            [*protected, Path(__file__).resolve().parent],
            setting="output_html",
            allow_existing=overwrite,
            expected_kind="file",
        )
        validate_output_path(
            export_sidecar,
            [output, *protected, Path(__file__).resolve().parent],
            setting="output_html provenance sidecar",
            allow_existing=overwrite,
            expected_kind="file",
        )
    except ValueError as error:
        raise ProjectError(str(error)) from error
    for parent in output.parents:
        if parent.exists() and not parent.is_dir():
            raise ProjectError(f"output_html: parent is not a directory: {parent}")
    snapshot = (
        resolve_output_path(base, config["snapshot_directory"], "snapshot_directory")
        if config.get("snapshot_directory")
        else None
    )
    if snapshot_keep_backup and snapshot is None:
        raise ProjectError("snapshot_keep_backup: requires snapshot_directory to be configured")
    if (
        snapshot
        and snapshot.exists()
        and (not snapshot.is_dir() or (any(snapshot.iterdir()) and not snapshot_overwrite))
    ):
        raise ProjectError(
            f"snapshot_directory: must be new or empty unless snapshot_overwrite=true: {snapshot}"
        )
    if snapshot:
        for parent in snapshot.parents:
            if parent.exists() and not parent.is_dir():
                raise ProjectError(f"snapshot_directory: parent is not a directory: {parent}")
        try:
            validate_distinct_output_paths(
                (output, export_sidecar, snapshot),
                setting="output_html conflicts with snapshot_directory or its sidecar",
            )
        except ValueError as error:
            raise ProjectError(str(error)) from error
    try:
        if snapshot is not None:
            validate_output_path(
                snapshot,
                [
                    path,
                    root,
                    pp,
                    simulation,
                    zone,
                    presentation,
                    dataset_config,
                    design_tokens if design_tokens_custom else None,
                    Path(__file__).resolve().parent,
                ],
                setting="snapshot_directory",
                allow_existing=snapshot_overwrite,
                allow_empty_directory=True,
                expected_kind="directory",
            )
    except ValueError as error:
        raise ProjectError(str(error)) from error
    return Project(
        schema_version=schema_version,
        config_path=path,
        model_directory=model_directory,
        rootzone_main=root,
        preprocessor_main=pp,
        simulation_main=simulation,
        presentation_config=presentation,
        dataset_config=dataset_config,
        dataset=dataset,
        design_tokens=design_tokens,
        design_tokens_custom=design_tokens_custom,
        zone_definition=zone,
        coverage_start=config.get("coverage_start"),
        start_year=year,
        export_start_year=export_start_year,
        export_end_year=export_end_year,
        utm_zone=utm_zone,
        imagery=config["imagery"],
        output_html=output,
        snapshot_directory=snapshot,
        overwrite=overwrite,
        snapshot_overwrite=snapshot_overwrite,
        keep_backup=keep_backup,
        snapshot_keep_backup=snapshot_keep_backup,
    )


def preflight(project, *, snapshot_is_current=False):
    """Reject unverified build settings before creating intermediate snapshots."""
    context = f"inputs in {project.config_path}"
    try:
        from iwfm_build import AdapterBuild
        from iwfm_input_adapter import Category, FIXED_SLOTS, SOURCE_READERS
        from iwfm_io import parse_iwfm_date
        from iwfm_io._tokens import (
            is_comment,
            is_iwfm_date,
            is_version_header,
            split_keyed_line,
        )
        from iwfm_io.readers import preprocessor
        from model_configuration import UNASSIGNED_ZONE_ID, resolve_configuration

        if project.coverage_start:
            context = f"coverage_start in {project.config_path}"
            start = (
                parse_iwfm_date(project.coverage_start)
                if "_" in project.coverage_start
                else datetime.fromisoformat(project.coverage_start)
            )
            if start.tzinfo is not None:
                raise ProjectError(
                    f"coverage_start: use a naive model datetime without a timezone in {project.config_path}"
                )
        context = f"inputs in {project.config_path}"
        args = SimpleNamespace(
            rootzone_main=str(project.rootzone_main),
            preprocessor_main=str(project.preprocessor_main),
            simulation_main=str(project.simulation_main) if project.simulation_main else None,
            coverage_start=project.coverage_start,
            start_year=project.start_year,
            model_config=str(project.presentation_config),
        )
        prepared = AdapterBuild(args)
        protected = [
            project.config_path,
            project.presentation_config,
            project.dataset_config,
            project.design_tokens,
            project.rootzone_main,
            project.preprocessor_main,
            project.simulation_main,
            project.zone_definition,
            Path(__file__).resolve().parent,
        ]
        for name in ["nodes", "elements"]:
            if not prepared.paths[name].is_file():
                raise ProjectError(
                    f"inputs.preprocessor_main: referenced {name} file unavailable: {prepared.paths[name]}"
                )
            protected.append(prepared.paths[name].resolve())
        nodes = preprocessor.read_nodes(prepared.paths["nodes"])
        if not math.isclose(float(nodes.factor.value), 1 / 0.3048, rel_tol=0, abs_tol=0.0001):
            raise ProjectError(
                f"coordinates.units: declared metres with model feet requires node FACT approximately 3.28084; "
                f"found {nodes.factor.value} in {prepared.paths['nodes']}"
            )
        if "nonponded" in prepared.adapter.sources:
            context = "nonponded crop input"
            prepared.adapter.validate_nonponded_codes()
        categories = []
        for source in prepared.adapter.sources:
            role, read_component = SOURCE_READERS[source]
            component_path = prepared.adapter._path(
                prepared.adapter.rootzone.file_paths.get(role),
                f"inputs.rootzone_main references {source}",
            )
            context = f"inputs.rootzone_main references {source} component {component_path}"
            component = read_component(component_path, n_elements=len(prepared.adapter.element_ids))
            area_path = prepared.adapter._path(
                component.file_paths.get("land_use_area"), f"{source} area reference"
            )
            context = f"inputs.rootzone_main references {source} acreage {area_path}"
            protected.extend([component_path.resolve(), area_path.resolve()])
            prepared.paths[source] = area_path
            prepared.paths[f"{source}_main"] = component_path
            spec = []
            final_endpoint = None
            with area_path.open(encoding="utf-8", errors="replace") as stream:
                for line in stream:
                    if is_comment(line) or is_version_header(line):
                        continue
                    value, annotation = split_keyed_line(line)
                    if len(spec) < 4:
                        spec.append(value.strip())
                        continue
                    token = line.split()[0] if line.split() else ""
                    if is_iwfm_date(token):
                        endpoint = parse_iwfm_date(token)
                        final_endpoint = endpoint
            if (
                len(spec) != 4
                or float(spec[0]) not in (1.0, 43560.0)
                or int(spec[2]) != 0
                or spec[3]
            ):
                raise ProjectError(
                    f"inputs.rootzone_main: unsupported {source} area settings in {area_path}; "
                    "require FACT=1 or 43560, no repetition, and blank DSSFL"
                )
            if final_endpoint is None or final_endpoint <= datetime(project.start_year, 7, 1):
                raise ProjectError(
                    f"map.start_year: {project.start_year} July 1 is outside {source} final coverage: {area_path}"
                )
            codes = (
                tuple(component.crop_codes)
                if source == "nonponded"
                else tuple(code for code, label in FIXED_SLOTS[source])
            )
            categories.extend(
                Category(f"{source}:{code}", source, column, code, code, "preflight")
                for column, code in enumerate(codes, 1)
            )
        zone_ids = None
        zone_labels = None
        if project.zone_definition:
            context = f"inputs.zone_definition: {project.zone_definition}"
            name = project.zone_definition.stem.lower()
            if project.zone_definition.suffix.lower() not in (".dat", ".zip") or not (
                "zbudget" in name or "zonedef" in name
            ):
                raise ProjectError(
                    f"inputs.zone_definition: existing builder requires a ZBudget/ZoneDef DAT or ZIP filename: {project.zone_definition}"
                )
            from c2vsim_landuse_explorer_expanded import subbasins

            zone_labels, _ = subbasins(project.zone_definition, prepared.adapter.element_ids)
            zone_ids = set(zone_labels) - {UNASSIGNED_ZONE_ID}
            zone_labels = {
                zone_id: label
                for zone_id, label in zone_labels.items()
                if zone_id != UNASSIGNED_ZONE_ID
            }
        context = f"presentation_config: {project.presentation_config}"
        resolve_configuration(
            read_json(project.presentation_config),
            categories,
            zone_ids=zone_ids,
            zone_labels=zone_labels,
            zone_definition=project.zone_definition,
        )
        protected_paths = tuple(
            dict.fromkeys(Path(path).resolve() for path in protected if path is not None)
        )
        sidecar = project.output_html.with_name(project.output_html.name + ".provenance.json")
        validate_output_path(
            project.output_html,
            protected_paths,
            setting="output_html",
            allow_existing=project.overwrite,
            expected_kind="file",
        )
        validate_output_path(
            sidecar,
            [project.output_html, *protected_paths],
            setting="output_html provenance sidecar",
            allow_existing=project.overwrite,
            expected_kind="file",
        )
        destinations = [project.output_html, sidecar]
        if project.snapshot_directory is not None:
            validate_output_path(
                project.snapshot_directory,
                protected_paths,
                setting="snapshot_directory",
                allow_existing=project.snapshot_overwrite or snapshot_is_current,
                allow_empty_directory=True,
                expected_kind="directory",
            )
            destinations.append(project.snapshot_directory)
        validate_distinct_output_paths(
            destinations,
            setting="output_html conflicts with snapshot_directory or its sidecar",
        )
        return protected_paths
    except ProjectError:
        raise
    except ModuleNotFoundError as error:
        raise ProjectError(
            f"reader: install the pinned dependencies with python -m pip install -r requirements-adapter.txt; "
            f"project {project.config_path}: {error}"
        ) from error
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise ProjectError(f"{context}: {error}") from error


def _export_and_publish(project, scripts, entry, snapshot, input_directory, stack):
    """Export a completed snapshot and publish its HTML/sidecar pair."""
    project.output_html.parent.mkdir(parents=True, exist_ok=True)
    export_directory = Path(
        stack.enter_context(
            tempfile.TemporaryDirectory(
                prefix=".iwfm-viewer-export-", dir=project.output_html.parent
            )
        )
    )
    html = export_directory / "viewer.html"
    subprocess.run(
        [
            sys.executable,
            "-B",
            str(scripts / "export_landuse_standalone.py"),
            "--data",
            str(snapshot),
            "--viewer",
            str(entry),
            "--html",
            str(html),
            *(
                ["--export-start-year", str(project.export_start_year)]
                if project.export_start_year is not None
                else []
            ),
            *(
                ["--export-end-year", str(project.export_end_year)]
                if project.export_end_year is not None
                else []
            ),
        ],
        check=True,
    )
    sidecar = html.with_name(html.name + ".provenance.json")
    final_sidecar = project.output_html.with_name(project.output_html.name + ".provenance.json")
    if not project.overwrite and (project.output_html.exists() or final_sidecar.exists()):
        raise ProjectError(
            f"output_html appeared during build and was not overwritten: {project.output_html}"
        )
    protected_paths = [
        *preflight(project, snapshot_is_current=True),
        snapshot,
        input_directory,
        scripts,
    ]
    validate_distinct_output_paths(
        (project.output_html, final_sidecar, snapshot),
        setting="output_html, provenance sidecar, and snapshot_directory",
    )
    backup_paths = publish_file_pair(
        (html, sidecar),
        (project.output_html, final_sidecar),
        overwrite=project.overwrite,
        keep_backup=project.keep_backup,
        protected_paths=protected_paths,
        setting="output_html and provenance sidecar",
    )
    for backup in backup_paths:
        print(f"Previous viewer artifact retained at: {backup}")


def build_project(project):
    """Build a retained snapshot first, then publish the HTML and sidecar together."""
    preflight(project)
    if project.snapshot_directory:
        snapshot = project.snapshot_directory
        if snapshot.exists() and (
            not snapshot.is_dir() or (any(snapshot.iterdir()) and not project.snapshot_overwrite)
        ):
            raise ProjectError(
                f"snapshot_directory: became nonempty or unavailable during preflight: {snapshot}"
            )
    scripts = Path(__file__).resolve().parent
    entry = scripts / (
        "c2vsim_landuse_explorer_naip.py"
        if project.imagery == "historical-naip"
        else "c2vsim_landuse_explorer_expanded.py"
    )
    with ExitStack() as stack:
        scratch = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="iwfm-viewer-")))
        inputs = scratch / "inputs"
        inputs.mkdir()
        if project.zone_definition:
            shutil.copy2(project.zone_definition, inputs / project.zone_definition.name)
        snapshot = project.snapshot_directory or scratch / "snapshot"
        command = [
            sys.executable,
            "-B",
            str(entry),
            "build",
            "--reader",
            "iwfm-io",
            "--input",
            str(inputs),
            "--output",
            str(snapshot),
            "--start-year",
            str(project.start_year),
            "--utm-zone",
            str(project.utm_zone),
            "--rootzone-main",
            str(project.rootzone_main),
            "--preprocessor-main",
            str(project.preprocessor_main),
            "--model-config",
            str(project.presentation_config),
            "--project-schema-version",
            str(project.schema_version),
            "--project-config",
            str(project.config_path),
        ]
        if project.model_directory:
            command += ["--model-directory", str(project.model_directory)]
        if project.snapshot_overwrite:
            command.append("--overwrite")
        if project.snapshot_keep_backup:
            command.append("--keep-backup")
        if project.zone_definition:
            command += ["--zone-definition-source", str(project.zone_definition)]
        if project.dataset_config:
            command += ["--dataset-config", str(project.dataset_config)]
        if project.design_tokens_custom:
            command += ["--design-tokens", str(project.design_tokens)]
        if project.simulation_main:
            command += ["--simulation-main", str(project.simulation_main)]
        if project.coverage_start:
            command += ["--coverage-start", project.coverage_start]
        subprocess.run(command, check=True)
        try:
            _export_and_publish(project, scripts, entry, snapshot, inputs, stack)
        except (
            ProjectError,
            OSError,
            RuntimeError,
            ValueError,
            subprocess.CalledProcessError,
        ) as error:
            if project.snapshot_directory is not None:
                raise ProjectError(
                    f"Snapshot construction succeeded and the snapshot remains at {snapshot}; "
                    f"standalone viewer generation or publication failed: {error}"
                ) from error
            if isinstance(error, ProjectError):
                raise
            raise ProjectError(
                f"standalone viewer generation or publication failed: {error}"
            ) from error
    print(f"Finished HTML: {project.output_html}")
    print(
        f"Snapshot retained: {project.snapshot_directory}"
        if project.snapshot_directory
        else "Intermediate snapshot removed (temporary build)."
    )
    return project.output_html


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        required=True,
        type=Path,
        help="Project JSON; paths resolve relative to this file",
    )
    args = parser.parse_args()
    try:
        build_project(load_project(args.config))
    except (ProjectError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"build_viewer: {error}\n")


if __name__ == "__main__":
    main()
