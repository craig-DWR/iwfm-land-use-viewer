"""iwfm-io adapter ingestion for the land-use viewer snapshot builder.

The adapter reads IWFM land-use inputs; this module stores its normalized
acreages in the snapshot database layout served by landuse_viewer_backend.
"""

from __future__ import annotations

import json
import struct
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import argparse
    import sqlite3

    from iwfm_input_adapter import LandUseSource

# Rows accumulated before each executemany insert; affects memory use, not results.
AREA_INSERT_BATCH_SIZE = 10000


def add_build_options(parser):
    parser.add_argument(
        "--reader",
        choices=("legacy", "iwfm-io"),
        default="iwfm-io",
        help="Input reader (default: iwfm-io; legacy is retired)",
    )
    parser.add_argument("--rootzone-main", help="Required for all input builds")
    parser.add_argument("--preprocessor-main", help="Required for all input builds")
    parser.add_argument("--simulation-main", help="Read coverage start from simulation BDT")
    parser.add_argument(
        "--coverage-start",
        help="Explicit inclusive ISO date/datetime or IWFM timestamp",
    )
    parser.add_argument("--model-config", help="Optional presentation JSON")


def migration_guidance():
    return (
        "Use `build_viewer.py --config project.json` for the recommended "
        "configuration-driven workflow, or run "
        "`c2vsim_landuse_explorer_expanded.py build --reader iwfm-io --input INPUT_DIR "
        "--output SNAPSHOT_DIR --rootzone-main ROOTZONE_MAIN --preprocessor-main "
        "PREPROCESSOR_MAIN` with `--simulation-main SIMULATION_MAIN` or "
        "`--coverage-start YYYY-MM-DD`. Historical legacy workflow: revision "
        "5181b70cf42110ca129fd9eb235d3f9ba38eb3fa."
    )


def validate_build_options(args):
    reader = getattr(args, "reader", "iwfm-io")
    if reader == "legacy":
        raise ValueError(f"The legacy input reader has been retired. {migration_guidance()}")
    if reader != "iwfm-io":
        raise ValueError(f"Unsupported input reader {reader!r}. {migration_guidance()}")

    missing = [
        option
        for option, value in (
            ("--rootzone-main", getattr(args, "rootzone_main", None)),
            ("--preprocessor-main", getattr(args, "preprocessor_main", None)),
        )
        if not value
    ]
    if missing:
        raise ValueError(f"iwfm-io builds require {' and '.join(missing)}. {migration_guidance()}")
    if not getattr(args, "simulation_main", None) and not getattr(args, "coverage_start", None):
        raise ValueError(
            f"Supply --simulation-main or --coverage-start; interval ends do not define "
            f"coverage start. {migration_guidance()}"
        )


def store_source(
    connection: sqlite3.Connection,
    source: LandUseSource,
    expected_aliases: list[str],
    min_date: str,
    *,
    category_ids: bool = False,
) -> list[str]:
    """Insert one land-use source's element acreages into the snapshot ``areas`` table.

    ``source.acres`` holds adapter-normalized acres indexed by normalized
    midnight interval endpoint and element ID. Each IWFM interval-ending
    timestamp such as ``09/30/2019_24:00`` arrives as the following midnight,
    stored here as the ISO date ``2019-10-01`` in the historical ``effective``
    column. Each row stores one little-endian float32 acreage vector ordered
    by ``expected_aliases``: C2VSimFG legacy aliases by default, or adapter
    category IDs when ``category_ids`` is true.

    Endpoints before ``min_date`` (an ISO date) are not stored. Returns every
    endpoint date of the source, including those not stored. Raises
    InputValidationError if the categories do not match ``expected_aliases``
    or an endpoint is not at midnight. Does not commit.
    """
    from iwfm_input_adapter import InputValidationError

    category_id_by_key = {
        (category.id if category_ids else category.legacy_alias): category.id
        for category in source.categories
    }
    if (
        None in category_id_by_key
        or len(category_id_by_key) != len(source.categories)
        or set(category_id_by_key) != set(expected_aliases)
    ):
        raise InputValidationError(
            f"{source.component_path}: categories do not match C2VSimFG aliases; "
            f"expected {expected_aliases}, found {list(category_id_by_key)}"
        )
    endpoint_dates = [interval_end.date().isoformat() for interval_end in source.interval_ends]
    if any(interval_end.time() != datetime.min.time() for interval_end in source.interval_ends):
        raise InputValidationError(
            f"{source.area_path}: viewer requires midnight interval endpoints"
        )
    selected_acres = source.acres[[category_id_by_key[alias] for alias in expected_aliases]]
    records = []
    inserted = 0
    for row in selected_acres.itertuples(name=None):
        (interval_end, element_id), *acreage_vector = row
        effective = interval_end.date().isoformat()
        if effective < min_date:
            continue
        records.append(
            (
                source.source,
                effective,
                int(element_id),
                struct.pack("<" + "f" * len(acreage_vector), *acreage_vector),
            )
        )
        if len(records) >= AREA_INSERT_BATCH_SIZE:
            connection.executemany("INSERT INTO areas VALUES (?,?,?,?)", records)
            inserted += len(records)
            records.clear()
    if records:
        connection.executemany("INSERT INTO areas VALUES (?,?,?,?)", records)
        inserted += len(records)
    print(
        f"{source.source}: {len(endpoint_dates)} update dates, {inserted:,} adapter records retained",
        flush=True,
    )
    return endpoint_dates


class AdapterBuild:
    """Snapshot-build state for one model read through the iwfm-io adapter.

    Holds the adapter, the input file paths recorded in the manifest, reader
    metadata, and, when a presentation configuration is supplied, the adapter
    category IDs and categories read for each source.
    """

    def __init__(self, args: argparse.Namespace) -> None:
        """Read the preprocessor element IDs and prepare the land-use adapter.

        The coverage start is ``--coverage-start`` when given, otherwise the
        simulation begin date (BDT) from ``--simulation-main``. Raises
        ValueError for invalid options or missing adapter dependencies, and
        InputValidationError for inconsistent inputs.
        """
        validate_build_options(args)
        try:
            from iwfm_io import parse_iwfm_date, strict_mode
            from iwfm_io.readers import preprocessor
            from iwfm_io.readers.simulation import read_simulation_main
            from iwfm_input_adapter import (
                C2VSIMFG_ALIASES,
                IWFMInputAdapter,
                InputValidationError,
                UnitBasis,
            )
        except ModuleNotFoundError as error:
            raise ValueError(
                "--reader iwfm-io requires dependencies from requirements-adapter.txt; "
                "install them in the selected environment"
            ) from error

        rootzone_path = Path(args.rootzone_main).resolve()
        preprocessor_path = Path(args.preprocessor_main).resolve()
        if args.coverage_start:
            coverage_start = (
                parse_iwfm_date(args.coverage_start)
                if "_" in args.coverage_start
                else datetime.fromisoformat(args.coverage_start)
            )
            coverage_start_evidence = "explicit --coverage-start"
        elif args.simulation_main:
            # BDT is authoritative; the first area endpoint only closes a block.
            with strict_mode(True):
                simulation = read_simulation_main(args.simulation_main)
            coverage_start = parse_iwfm_date(simulation.sim_begin)
            simulation_root = Path(simulation.file_paths.get("rootzone_main") or "").resolve()
            if simulation_root != rootzone_path:
                raise InputValidationError(
                    "Simulation main must reference the supplied --rootzone-main"
                )
            coverage_start_evidence = (
                f"{Path(args.simulation_main).name}: BDT={simulation.sim_begin}"
            )
        if coverage_start > datetime(args.start_year, 1, 1):
            raise InputValidationError(
                "Coverage start is after the viewer chart start; choose a later --start-year"
            )
        with strict_mode(True):
            preprocessor_input = preprocessor.read_preprocessor_main(
                preprocessor_path, follow_references=False
            )
            element_path = Path(preprocessor_input.file_paths["element"])
            elements = preprocessor.read_elements(element_path)
        self.adapter = IWFMInputAdapter(
            rootzone_path,
            working_directory=Path(args.simulation_main).resolve().parent
            if args.simulation_main
            else rootzone_path.parent.parent,
            element_ids=set(map(int, elements.data["element_id"])),
            unit_basis=UnitBasis.from_preprocessor(preprocessor_path),
            coverage_start=coverage_start,
            legacy_aliases=C2VSIMFG_ALIASES,
        )
        self.config = None
        if getattr(args, "model_config", None):
            self.config = json.loads(Path(args.model_config).read_text(encoding="utf-8"))
        self.codes = {}
        self.categories = []
        if self.config is None and set(self.adapter.sources) != {
            "nonponded",
            "ponded",
            "native",
            "urban",
        }:
            raise InputValidationError("C2VSimFG viewer requires all four land-use components")
        self.paths = {
            "nodes": Path(preprocessor_input.file_paths["node"]),
            "elements": element_path,
            "rootzone_main": rootzone_path,
            "preprocessor_main": preprocessor_path,
        }
        if args.simulation_main:
            self.paths["simulation_main"] = Path(args.simulation_main)
        self.metadata = {
            "name": "iwfm-io",
            "version": self.adapter.reader_version,
            "coverage_start": coverage_start.isoformat(),
            "coverage_start_evidence": coverage_start_evidence,
            "unit_basis": self.adapter.unit_basis.model_area_unit,
            "sources": {},
        }

    def discover_input_paths(self) -> dict[str, Path]:
        """Resolve active source component and acreage files before output staging."""
        from iwfm_input_adapter import SOURCE_READERS

        for source in self.adapter.sources:
            role, read_component = SOURCE_READERS[source]
            component_path = self.adapter._path(
                self.adapter.rootzone.file_paths.get(role), f"{source} component"
            )
            component = read_component(component_path, n_elements=len(self.adapter.element_ids))
            area_path = self.adapter._path(
                component.file_paths.get("land_use_area"), f"{source} acreage"
            )
            self.paths[source] = area_path
            self.paths[f"{source}_main"] = component_path
        return self.paths

    def parse_area(
        self,
        connection: sqlite3.Connection,
        name: str,
        min_date: str,
        valid_ids: set[int],
        aliases: list[str],
    ) -> list[str]:
        """Read one land-use source and store its element acreages; see store_source.

        ``valid_ids`` are the element IDs of the viewer geometry read from the
        preprocessor element file and must equal the adapter's element IDs.
        Records the source file paths and input units for the manifest. With a
        presentation configuration, stores vectors in adapter category-ID order
        instead of ``aliases``. Returns all endpoint dates of the source.
        """
        if valid_ids != self.adapter.element_ids:
            raise ValueError(
                "Adapter element IDs disagree with the viewer geometry element IDs "
                "read from the preprocessor element file"
            )
        source = self.adapter.read_source(name)
        if (
            self.paths.get(name) != source.area_path
            or self.paths.get(f"{name}_main") != source.component_path
        ):
            raise ValueError(f"{name}: input file references changed after build preflight")
        self.paths[name] = source.area_path
        self.paths[name + "_main"] = source.component_path
        self.metadata["sources"][name] = {
            "input_factor": source.input_factor,
            "input_unit": source.input_unit,
            "original_endpoints": list(source.endpoints),
        }
        if self.config is not None:
            aliases = [category.id for category in source.categories]
            self.codes[name] = aliases
            self.categories.extend(source.categories)
        return store_source(
            connection, source, aliases, min_date, category_ids=self.config is not None
        )

    def presentation(
        self,
        *,
        zone_ids: set[int] | None = None,
        zone_labels: dict[int, str | None] | None = None,
        zone_definition: Path | None = None,
    ) -> dict:
        """Resolve the presentation configuration for the categories read so far."""
        from model_configuration import resolve_configuration

        return resolve_configuration(
            self.config,
            self.categories,
            zone_ids=zone_ids,
            zone_labels=zone_labels,
            zone_definition=zone_definition,
        )
