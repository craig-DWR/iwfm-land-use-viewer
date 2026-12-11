#!/usr/bin/env python3
"""Shared adapter build, snapshot serving, and export for the IWFM land-use viewer.

Build from an IWFM model with build_viewer.py --config or the explicit iwfm-io
options on either compatibility entry point. Serve and export existing SQLite
snapshots independently of the input reader.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import struct
import sys
import tempfile
import zipfile
from contextlib import closing, contextmanager
from datetime import date, timedelta
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from typing import TYPE_CHECKING

from model_configuration import (
    UNASSIGNED_ZONE_ID,
    UNASSIGNED_ZONE_KEY,
    UNASSIGNED_ZONE_LABEL,
    apply_legacy_zone_names,
)
from viewer_renderer import render_viewer
from viewer_metadata import load_dataset_configuration, validate_dataset_configuration
from viewer_presentation import presentation_token_asset, resolve_viewer_presentation
from viewer_provenance import (
    APPLICATION_NAME,
    EXPORT_PROVENANCE_FILENAME,
    SNAPSHOT_PROVENANCE_FILENAME,
    build_export_provenance,
    build_snapshot_provenance,
    portable_metadata,
    read_snapshot_provenance,
    snapshot_software_metadata,
    source_revision,
    validate_snapshot_payload,
)
from viewer_publication import (
    OWNER_MARKER,
    file_identity,
    inventory_files,
    publish_directory,
    temporary_directory,
    validate_distinct_output_paths,
    validate_output_path,
    verify_inventory,
    verify_owner_marker,
    write_owner_marker,
)

if TYPE_CHECKING:
    from iwfm_build import AdapterBuild

# International acre; element areas in square metres are divided by this value.
SQUARE_METRES_PER_ACRE = 4046.8564224
# Latitude limit of the Web Mercator (EPSG:3857) map projection.
WEB_MERCATOR_MAX_LATITUDE_DEGREES = 85.05112878
# The browser data APIs (STATIC_API below and the standalone exporter's API)
# repeat these two values; keep them consistent until LU-11.
MAX_SELECTED_ELEMENTS = 500
ELEMENT_HISTORY_SHARD_SIZE = 128

SOURCES = {
    "nonponded": (
        "NonPondedCrop_Area",
        [
            "GR",
            "CO",
            "SB",
            "CN",
            "DB",
            "SA",
            "FL",
            "AL",
            "PA",
            "TP",
            "TF",
            "CU",
            "OG",
            "PO",
            "TR",
            "AP",
            "OR",
            "CS",
            "VI",
            "ID",
        ],
    ),
    "ponded": ("PondedCrop_Area", ["RI_FL", "RI_NFL", "RI_NDC", "RF_SL", "RF_PR"]),
    "native": ("NativeVeg_Area", ["NV", "RV"]),
    "urban": ("Urban_Area", ["U"]),
}
LABELS = {
    "GR": "Grain",
    "CO": "Cotton",
    "SB": "Sugar beets",
    "CN": "Corn",
    "DB": "Dry beans",
    "SA": "Safflower",
    "FL": "Other field",
    "AL": "Alfalfa",
    "PA": "Pasture",
    "TP": "Processing tomatoes",
    "TF": "Fresh tomatoes",
    "CU": "Cucurbits",
    "OG": "Onions and garlic",
    "PO": "Potatoes",
    "TR": "Other truck",
    "AP": "Almonds and pistachios",
    "OR": "Other deciduous",
    "CS": "Citrus and subtropical",
    "VI": "Vineyards",
    "ID": "Idle",
    "RI_FL": "Rice: flooded decomposition",
    "RI_NFL": "Rice: nonflooded decomposition",
    "RI_NDC": "Rice: no decomposition",
    "RF_SL": "Seasonal refuge",
    "RF_PR": "Permanent refuge",
    "NV": "Native vegetation",
    "RV": "Riparian vegetation",
    "U": "Urban",
}


def period_end_for_day(dates: list[str], day: str) -> str | None:
    """Return the stored endpoint of the input interval that contains ``day``.

    ``dates`` are one source's normalized midnight endpoints in ascending order
    and ``day`` is an ISO date. IWFM labels each interval by its ending
    timestamp; ``09/30/2019_24:00`` ends September 30 and is stored as
    ``2019-10-01``. September 30 therefore belongs to that interval and
    October 1 to the following one. Returns None after the final endpoint; the
    coverage start is not checked here. The viewer queries the July 1 map date
    of each display year. The historical SQLite column name ``effective`` is
    retained for compatibility.
    """
    return next((endpoint for endpoint in dates if endpoint > day), None)


def reconcile_dates(manifest: dict) -> dict:
    """Set the common map display coverage of a new or previously built snapshot.

    ``manifest["dates"]`` holds each source's normalized midnight endpoints, its
    independent source coverage, which is not changed. The common map display
    coverage ends at the earliest final endpoint of any source
    (``coverage_end``). ``last_year`` becomes the last display year whose July 1
    map query date is covered by every source; no values are extended past a
    source's final interval. Also sets ``date_convention`` and ``date_note`` and
    applies C2VSimFG legacy zone names to older snapshots. Modifies and returns
    ``manifest``; raises ValueError if July 1 of ``start_year`` is not covered.
    It does not validate the independent beginning-coverage boundary; ingestion
    obtains that boundary from the simulation BDT or explicit configuration.
    """
    # July 1 queries sources independently; maps stop at common coverage, not the longest chart.
    final_endpoints = [max(source_dates) for source_dates in manifest["dates"].values()]
    common_end = min(final_endpoints)
    last_day = date.fromisoformat(common_end) - timedelta(days=1)
    manifest["last_year"] = last_day.year - (last_day < date(last_day.year, 7, 1))
    if manifest["last_year"] < manifest["start_year"]:
        raise ValueError("Inputs do not cover July 1 of the selected start year")
    manifest["date_convention"] = "interval_end"
    manifest["coverage_end"] = common_end
    manifest["date_note"] = (
        "Display year Y is July 1 of Y. Each ITLN timestamp ends its block: "
        "values apply after the preceding timestamp through this timestamp. "
        "24:00 closes the stated day. No values are extended past the final block."
    )
    apply_legacy_zone_names(manifest)
    return manifest


def input_periods(manifest: dict, active: dict[str, str]) -> dict[str, dict]:
    """Describe the input interval each source supplies for a map query date.

    ``active`` maps each source to its selected normalized endpoint. For each
    source, returns that endpoint (``effective``), the preceding stored
    endpoint that opens the interval (``start``, or None for the first stored
    endpoint), and the IWFM interval-ending timestamp as ``YYYY-MM-DD 24:00``
    (``raw``).
    """
    periods = {}
    for source, end in active.items():
        dates = manifest["dates"][source]
        position = dates.index(end)
        periods[source] = {
            "effective": end,
            "start": dates[position - 1] if position else None,
            "raw": (date.fromisoformat(end) - timedelta(days=1)).isoformat() + " 24:00",
        }
    return periods


@contextmanager
def lines(path):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            members = [n for n in z.namelist() if n.lower().endswith(".dat")]
            if len(members) != 1:
                raise ValueError(f"Expected one DAT in {path}")
            with z.open(members[0]) as f:
                yield (b.decode("utf-8", "replace") for b in f)
    else:
        with path.open(encoding="utf-8", errors="replace") as f:
            yield f


def numbered_input_rows(stream):
    for lineno, line in enumerate(stream, 1):
        row = line.strip()
        if row and not re.match(r"^[Cc](?:\s|[*-]|$)", row) and not row.startswith(("#", "*")):
            yield lineno, row


def noncomments(stream):
    return (row for _, row in numbered_input_rows(stream))


def geometry(
    nodes_path: Path, elements_path: Path
) -> list[tuple[int, int, float, list[tuple[float, float]]]]:
    """Read model element polygons from the preprocessor node and element files.

    Returns ``(element_id, subregion_id, area_m2, vertices)`` for each element
    in file order. Vertices are node coordinates in the model's native units,
    which the viewer assumes are UTM metres. As in the existing viewer, the
    node-file FACT conversion factor is skipped, not applied. ``area_m2`` is
    the absolute shoelace area of the element's nonzero nodes in input order.
    Raises ValueError for nonfinite coordinates, elements with fewer than three
    nodes, nonpositive areas, or inconsistent element counts or IDs.
    """
    # Native metre coordinates place the mesh; node FACT is for model units, not the basemap.
    with lines(nodes_path) as stream:
        rows = iter(noncomments(stream))
        node_count = int(next(rows).split("/")[0])
        next(rows)  # ND and FACT; coordinates remain in native units.
        nodes = {}
        for _ in range(node_count):
            fields = next(rows).split()
            node_id = int(fields[0])
            x, y = float(fields[1]), float(fields[2])
            if not math.isfinite(x) or not math.isfinite(y):
                raise ValueError(f"{nodes_path.name}: node {node_id} has nonfinite coordinates")
            nodes[node_id] = (x, y)
    with lines(elements_path) as stream:
        rows = iter(noncomments(stream))
        element_count = int(next(rows).split("/")[0])
        next(rows)  # NE, NREGN
        # Subregion names carry /RNAME; element records have 6 integer fields.
        elements = []
        for row in rows:
            fields = row.split()
            if len(fields) != 6 or not all(value.lstrip("-").isdigit() for value in fields):
                continue
            element_id, *rest = map(int, fields)
            node_ids, subregion_id = rest[:4], rest[4]
            vertices = [nodes[node_id] for node_id in node_ids if node_id]
            if len(vertices) < 3:
                raise ValueError(f"Element {element_id} has fewer than 3 nodes")
            area_m2 = (
                abs(
                    sum(
                        vertices[i][0] * vertices[(i + 1) % len(vertices)][1]
                        - vertices[(i + 1) % len(vertices)][0] * vertices[i][1]
                        for i in range(len(vertices))
                    )
                )
                / 2
            )
            if not math.isfinite(area_m2) or area_m2 <= 0:
                raise ValueError(
                    f"{elements_path.name}: element {element_id} must have finite, positive area; "
                    f"computed {area_m2} square metres"
                )
            elements.append((element_id, subregion_id, area_m2, vertices))
    if len(elements) != element_count or len({element[0] for element in elements}) != element_count:
        raise ValueError("Element count or IDs inconsistent")
    return elements


def subbasins(
    path: str | Path, valid_ids: set[int]
) -> tuple[dict[int, str | None], dict[int, int]]:
    """Read a horizontal ZoneBudget zone definition (ZEXTENT=1).

    Returns ``(zone_names, zone_by_element)``. ``zone_names`` maps each
    declared or assigned zone ID to its label in the file (None if unlabeled)
    and always includes the reserved unassigned zone -99. ``zone_by_element``
    maps every ID in ``valid_ids`` to its zone, using -99 for elements without
    an assignment. Raises ValueError for layer-based or malformed definitions,
    unknown or repeatedly assigned elements, undeclared zones, or a declared
    zone -99. The name reflects the existing subbasin API and snapshot schema.
    """
    path = Path(path)
    declarations = {}
    assignments = {}
    assignment_rows = {}
    declared_zones = set()
    reading_assignments = False
    extent_seen = False
    with lines(path) as stream:
        for row_number, raw in enumerate(stream, 1):
            line = raw.strip()
            if not line or re.match(r"^[Cc](?:\s|[*-]|$)", line) or line.startswith(("#", "*")):
                continue
            fields = line.split("/", 1)[0].split()
            if not fields:
                continue
            if not extent_seen:
                if len(fields) != 1 or not re.fullmatch(r"-?\d+", fields[0]):
                    raise ValueError(f"{path.name}: row {row_number}: expected the ZEXTENT integer")
                extent_seen = True
                extent = int(fields[0])
                if extent == 0:
                    raise ValueError(
                        f"{path.name}: row {row_number}: ZEXTENT=0 assigns zones by model layer; "
                        "land use is assigned to whole model elements, so the viewer needs a separate horizontal definition with ZEXTENT=1"
                    )
                if extent != 1:
                    raise ValueError(
                        f"{path.name}: row {row_number}: unsupported ZEXTENT={extent}; expected horizontal ZEXTENT=1"
                    )
                continue

            first_is_integer = re.fullmatch(r"-?\d+", fields[0]) is not None
            second_is_integer = len(fields) > 1 and re.fullmatch(r"-?\d+", fields[1]) is not None
            if (
                not reading_assignments
                and first_is_integer
                and (len(fields) == 1 or not second_is_integer)
            ):
                zone_id = int(fields[0])
                if zone_id == UNASSIGNED_ZONE_ID:
                    raise ValueError(
                        f"{path.name}: row {row_number}: zone ID -99 is reserved for unassigned elements"
                    )
                if zone_id in declared_zones:
                    raise ValueError(
                        f"{path.name}: row {row_number}: duplicate declared zone {zone_id}"
                    )
                declared_zones.add(zone_id)
                label = " ".join(fields[1:]).strip().strip('"') or None
                declarations[zone_id] = label
                continue

            reading_assignments = True
            if len(fields) != 2 or any(re.fullmatch(r"-?\d+", value) is None for value in fields):
                raise ValueError(
                    f"{path.name}: row {row_number}: malformed horizontal assignment; expected IE ZONE (two integers). "
                    "Layer-specific assignments need a separate horizontal definition"
                )
            element_id, zone_id = map(int, fields)
            if element_id not in valid_ids:
                raise ValueError(
                    f"{path.name}: row {row_number}: unknown model element {element_id}"
                )
            if element_id in assignments:
                raise ValueError(
                    f"{path.name}: row {row_number}: element {element_id} is assigned more than once "
                    f"(first assignment at row {assignment_rows[element_id]})"
                )
            if zone_id != UNASSIGNED_ZONE_ID and declared_zones and zone_id not in declared_zones:
                raise ValueError(
                    f"{path.name}: row {row_number}: zone {zone_id} is not declared in the ZID table"
                )
            if zone_id != UNASSIGNED_ZONE_ID:
                declarations.setdefault(zone_id, None)
            assignments[element_id] = zone_id
            assignment_rows[element_id] = row_number

    if not extent_seen:
        raise ValueError(f"{path.name}: missing ZEXTENT row")
    zone_ids = set(declarations) | {
        zone for zone in assignments.values() if zone != UNASSIGNED_ZONE_ID
    }
    if not assignments or not zone_ids:
        raise ValueError(f"{path.name}: no numbered zones or element assignments")
    names = {zone_id: declarations.get(zone_id) for zone_id in zone_ids}
    names[UNASSIGNED_ZONE_ID] = UNASSIGNED_ZONE_LABEL
    return names, {
        element_id: assignments.get(element_id, UNASSIGNED_ZONE_ID) for element_id in valid_ids
    }


def zone_display_name(manifest: dict, zone_id: int | str) -> str:
    """Return the display name of a ZoneBudget zone for API responses.

    Uses, in order: configured zone names (``model_configuration.zones``, or
    ``zone_display`` from reconcile_dates for older C2VSimFG snapshots), the
    label in the zone definition file, and finally ``"<singular> <zone_id>"``.
    The reserved unassigned zone falls back to its fixed label.
    """
    key = str(zone_id)
    file_label = (manifest.get("subbasins") or {}).get(key)
    model_configuration = manifest.get("model_configuration") or {}
    configured = model_configuration.get("zones")
    display = configured or manifest.get("zone_display") or {}
    if key == UNASSIGNED_ZONE_KEY:
        return (display.get("names") or {}).get(key) or file_label or UNASSIGNED_ZONE_LABEL
    return (
        (display.get("names") or {}).get(key)
        or file_label
        or f"{display.get('singular', 'Zone')} {key}"
    )


def hashfile(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def utm_to_web_mercator(easting: float, northing: float, zone: int = 10) -> list[float]:
    """Convert NAD83 UTM north coordinates in metres to Web Mercator (EPSG:3857).

    Inverts the transverse Mercator projection on the GRS80 ellipsoid with the
    standard series expansion, then applies the spherical Web Mercator
    projection for imagery overlay. NAD83 latitudes and longitudes are used
    without a datum transformation. The caller supplies the UTM zone (default
    10, as for C2VSimFG); the input CRS is assumed, not verified. Raises
    ValueError beyond the Web Mercator latitude limit, which usually indicates
    incorrect coordinate settings.
    """
    a = 6378137.0
    f = 1 / 298.257222101
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    k0 = 0.9996
    m = northing / k0
    mu = m / (a * (1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    phi = (
        mu
        + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu)
        + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
        + 151 * e1**3 / 96 * math.sin(6 * mu)
        + 1097 * e1**4 / 512 * math.sin(8 * mu)
    )
    sinphi = math.sin(phi)
    cosphi = math.cos(phi)
    tanphi = math.tan(phi)
    n = a / math.sqrt(1 - e2 * sinphi**2)
    r = a * (1 - e2) / (1 - e2 * sinphi**2) ** 1.5
    t = tanphi**2
    c = ep2 * cosphi**2
    d = (easting - 500000) / (n * k0)
    lat = phi - (n * tanphi / r) * (
        d * d / 2
        - (5 + 3 * t + 10 * c - 4 * c * c - 9 * ep2) * d**4 / 24
        + (61 + 90 * t + 298 * c + 45 * t * t - 252 * ep2 - 3 * c * c) * d**6 / 720
    )
    lon = (
        math.radians(zone * 6 - 183)
        + (
            d
            - (1 + 2 * t + c) * d**3 / 6
            + (5 - 2 * c + 28 * t - 3 * c * c + 8 * ep2 + 24 * t * t) * d**5 / 120
        )
        / cosphi
    )
    latitude_limit = math.radians(WEB_MERCATOR_MAX_LATITUDE_DEGREES)
    if not -latitude_limit < lat < latitude_limit:
        raise ValueError("Node outside Web Mercator extent; check input CRS")
    return [a * lon, a * math.log(math.tan(math.pi / 4 + lat / 2))]


def aggregate_groups(
    conn: sqlite3.Connection, group: str, source_codes: dict[str, list[str]] | None = None
) -> None:
    """Store subregion or zone acreage totals for every source and endpoint.

    ``group`` is ``"region"`` (IWFM subregion, stored in ``region_areas``) or
    ``"subbasin"`` (ZoneBudget zone, stored in ``subbasin_areas``). For each
    source, normalized endpoint, and group, the members' float32 element
    vectors are summed as Python floats and stored as one little-endian float64
    vector in the category order of ``source_codes`` (default: the C2VSimFG
    codes). Commits after each source; prints progress.
    """
    table = "region_areas" if group == "region" else "subbasin_areas"
    conn.execute(
        f"CREATE TABLE {table}(source TEXT, effective TEXT, {group} INTEGER, vals BLOB, PRIMARY KEY(source,effective,{group})) WITHOUT ROWID"
    )
    for source, codes in (source_codes or {s: c for s, (_, c) in SOURCES.items()}).items():
        category_count = len(codes)
        element_vector_format = "<" + "f" * category_count
        for (effective,) in conn.execute(
            "SELECT DISTINCT effective FROM areas WHERE source=? ORDER BY effective",
            (source,),
        ):
            totals = {}
            for group_id, blob in conn.execute(
                f"SELECT e.{group},a.vals FROM areas a JOIN elements e ON e.id=a.element WHERE a.source=? AND a.effective=?",
                (source, effective),
            ):
                summed = totals.setdefault(group_id, [0.0] * category_count)
                for i, acres in enumerate(struct.unpack(element_vector_format, blob)):
                    summed[i] += acres
            conn.executemany(
                f"INSERT INTO {table} VALUES (?,?,?,?)",
                [
                    (
                        source,
                        effective,
                        group_id,
                        struct.pack("<" + "d" * category_count, *group_totals),
                    )
                    for group_id, group_totals in totals.items()
                ],
            )
        conn.commit()
    print(f"Aggregated {group} time series", flush=True)


def find_zone_definition(input_directory: Path) -> Path | None:
    """Find the optional horizontal ZoneBudget definition in an input directory."""
    zone_files = [
        path
        for path in input_directory.iterdir()
        if path.suffix.lower() in (".dat", ".zip")
        and ("zbudget" in path.stem.lower() or "zonedef" in path.stem.lower())
    ]
    if len(zone_files) > 1:
        raise ValueError(
            f"Expected at most one ZoneBudget zone definition; found "
            f"{[path.name for path in zone_files]}"
        )
    return zone_files[0] if zone_files else None


def initialize_snapshot_database(connection: sqlite3.Connection) -> None:
    """Create the snapshot's element and acreage tables with existing PRAGMA settings."""
    connection.executescript(
        "PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; CREATE TABLE areas(source TEXT, effective TEXT, element INTEGER, vals BLOB, PRIMARY KEY(source,effective,element)) WITHOUT ROWID; CREATE TABLE elements(id INTEGER PRIMARY KEY, region INTEGER, subbasin INTEGER, acres REAL, xy TEXT);"
    )


def write_element_records(
    connection: sqlite3.Connection,
    elements: list[tuple[int, int, float, list[tuple[float, float]]]],
    zone_by_element: dict[int, int],
    utm_zone: int,
) -> None:
    """Insert mesh elements with acres and Web Mercator vertices into the snapshot."""
    connection.executemany(
        "INSERT INTO elements VALUES (?,?,?,?,?)",
        [
            (
                element_id,
                subregion_id,
                zone_by_element.get(element_id),
                area_m2 / SQUARE_METRES_PER_ACRE,
                json.dumps(
                    [utm_to_web_mercator(x, y, utm_zone) for x, y in vertices],
                    separators=(",", ":"),
                ),
            )
            for element_id, subregion_id, area_m2, vertices in elements
        ],
    )


def store_land_use_sources(
    connection: sqlite3.Connection,
    adapter_build: AdapterBuild,
    element_ids: set[int],
    start_year: int,
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Store complete source intervals from January before the first map year onward."""
    min_date = f"{start_year - 1}-01-01"
    source_dates = {}
    configured = adapter_build.config is not None
    sources = adapter_build.adapter.sources if configured else SOURCES
    for source in sources:
        source_dates[source] = adapter_build.parse_area(
            connection, source, min_date, element_ids, SOURCES[source][1]
        )
        retained_dates = [
            interval_end for interval_end in source_dates[source] if interval_end >= min_date
        ]
        for interval_end in retained_dates:
            count = connection.execute(
                "SELECT COUNT(*) FROM areas WHERE source=? AND effective=?",
                (source, interval_end),
            ).fetchone()[0]
            if count != len(element_ids):
                raise ValueError(
                    f"{source} {interval_end}: {count} rows, expected {len(element_ids)}"
                )
        connection.commit()
    codes = (
        adapter_build.codes
        if configured
        else {source: values for source, (_, values) in SOURCES.items()}
    )
    return source_dates, codes


def build_manifest(
    args: argparse.Namespace,
    source_paths: dict[str, Path],
    element_count: int,
    zone_names: dict[int, str | None],
    zone_definition: Path | None,
    source_dates: dict[str, list[str]],
    codes: dict[str, list[str]],
    adapter_build: AdapterBuild,
    viewer_metadata: dict,
) -> dict:
    """Assemble and reconcile the snapshot manifest without changing key order."""
    min_date = f"{args.start_year - 1}-01-01"
    zone_ids = set(zone_names) - {UNASSIGNED_ZONE_ID} if zone_definition else None
    zone_labels = (
        {zone_id: label for zone_id, label in zone_names.items() if zone_id != UNASSIGNED_ZONE_ID}
        if zone_definition
        else None
    )
    manifest = {
        "start_year": args.start_year,
        "last_year": 0,  # Set by reconcile_dates from the final interval endpoints.
        "count": element_count,
        "utm_zone": args.utm_zone,
        "map_crs": "EPSG:3857",
        "sources": {
            name: {"file": path.name, "sha256": hashfile(path)}
            for name, path in source_paths.items()
        },
        "subbasins": zone_names,
        "dates": {
            source: [endpoint for endpoint in endpoints if endpoint >= min_date]
            for source, endpoints in source_dates.items()
        },
        "codes": {source: values for source, (_, values) in SOURCES.items()},
        "labels": LABELS,
        "date_note": "",
    }
    reconcile_dates(manifest)
    manifest["input_reader"] = adapter_build.metadata
    configured = adapter_build.config is not None
    if configured:
        presentation = adapter_build.presentation(
            zone_ids=zone_ids,
            zone_labels=zone_labels,
            zone_definition=zone_definition,
        )
        manifest["codes"] = codes
        manifest["labels"] = presentation["labels"]
        manifest["model_configuration"] = presentation
    elif zone_definition:
        from model_configuration import resolve_zone_configuration

        if "zone_display" not in manifest:
            manifest["zone_display"] = resolve_zone_configuration(
                {}, zone_ids=zone_ids, zone_labels=zone_labels
            )
    manifest.update(viewer_metadata)
    return manifest


def apply_viewer_metadata(manifest: dict, args: argparse.Namespace) -> dict:
    """Apply optional dataset and token overrides without changing snapshot data."""
    dataset_config = getattr(args, "dataset_config", None)
    if dataset_config is not None:
        manifest["dataset"] = load_dataset_configuration(Path(dataset_config))
    else:
        dataset = manifest.get("dataset")
        if dataset is not None:
            manifest["dataset"] = validate_dataset_configuration(dataset)

    design_tokens_path = getattr(args, "design_tokens", None)
    tokens, presentation = resolve_viewer_presentation(
        manifest,
        Path(design_tokens_path) if design_tokens_path is not None else None,
    )
    manifest["viewer_presentation"] = presentation

    project_schema_version = getattr(args, "project_schema_version", None)
    if project_schema_version is not None:
        if type(project_schema_version) is not int or project_schema_version not in (1, 2):
            raise ValueError("project schema version must be 1 or 2")
        manifest["project_schema_version"] = project_schema_version
    return tokens


def _validate_snapshot_directory(directory: Path, *, require_provenance: bool = True) -> dict:
    """Validate a complete snapshot before it is published or accepted for replacement."""
    required = {"landuse.sqlite", "manifest.json", "index.html"}
    allowed = required | {SNAPSHOT_PROVENANCE_FILENAME}
    if not directory.is_dir() or directory.is_symlink():
        raise ValueError(f"snapshot directory is unavailable or linked: {directory}")
    names = {path.name for path in directory.iterdir()}
    if not required.issubset(names) or names - allowed:
        raise ValueError(
            f"snapshot directory must contain only {sorted(required | {SNAPSHOT_PROVENANCE_FILENAME})}; "
            f"found {sorted(names)}"
        )
    if require_provenance and SNAPSHOT_PROVENANCE_FILENAME not in names:
        raise ValueError(f"snapshot provenance is missing from staged build: {directory}")
    for name in names:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"snapshot artifact must be a regular file: {path}")

    manifest_path = directory / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"snapshot manifest is unreadable: {error}") from error
    reconcile_dates(manifest)
    if not isinstance(manifest.get("count"), int) or manifest["count"] <= 0:
        raise ValueError("snapshot manifest has no valid element count")
    connection = sqlite3.connect(
        f"file:{(directory / 'landuse.sqlite').resolve()}?mode=ro", uri=True
    )
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        if integrity != ("ok",):
            raise ValueError(f"snapshot database integrity check failed: {integrity}")
        element_count = connection.execute("SELECT COUNT(*) FROM elements").fetchone()[0]
        if element_count != manifest["count"]:
            raise ValueError(
                f"snapshot geometry has {element_count} elements; manifest records {manifest['count']}"
            )
        database_sources = {
            source: [
                row[0]
                for row in connection.execute(
                    "SELECT DISTINCT effective FROM areas WHERE source=? ORDER BY effective",
                    (source,),
                )
            ]
            for source in manifest["dates"]
        }
        if database_sources != manifest["dates"]:
            raise ValueError("snapshot manifest and database source endpoints disagree")
        for source, endpoints in database_sources.items():
            for endpoint in endpoints:
                count = connection.execute(
                    "SELECT COUNT(*) FROM areas WHERE source=? AND effective=?",
                    (source, endpoint),
                ).fetchone()[0]
                if count != element_count:
                    raise ValueError(
                        f"snapshot {source} {endpoint} has {count} elements; expected {element_count}"
                    )
        for (encoded,) in connection.execute("SELECT xy FROM elements"):
            vertices = json.loads(encoded)
            if not isinstance(vertices, list) or not vertices:
                raise ValueError("snapshot geometry contains an empty vertex list")
    finally:
        connection.close()

    if SNAPSHOT_PROVENANCE_FILENAME in names:
        read_snapshot_provenance(directory)
    return manifest


def _snapshot_configuration_paths(args) -> dict[str, Path | None]:
    from viewer_presentation import DEFAULT_DESIGN_TOKENS_PATH

    return {
        "project_configuration": (
            Path(args.project_config) if getattr(args, "project_config", None) else None
        ),
        "model_presentation": (
            Path(args.model_config) if getattr(args, "model_config", None) else None
        ),
        "dataset_declaration": (
            Path(args.dataset_config) if getattr(args, "dataset_config", None) else None
        ),
        "design_tokens": Path(args.design_tokens)
        if getattr(args, "design_tokens", None)
        else DEFAULT_DESIGN_TOKENS_PATH.resolve(),
    }


def build(args: argparse.Namespace, *, imagery: str) -> None:
    """Build a viewer snapshot: landuse.sqlite, manifest.json, and index.html.

    Reads mesh geometry with the viewer's geometry reader and land-use inputs
    through the iwfm-io adapter. When ``args.input`` contains one DAT or ZIP
    file whose name includes "zbudget" or "zonedef", it reads a horizontal
    ZoneBudget zone definition. Writes to
    ``args.output``:

    - ``elements``: element ID, subregion, zone (null without a zone
      definition), area in acres (square-metre area divided by
      SQUARE_METRES_PER_ACRE), and Web Mercator vertices;
    - ``areas``: one float32 acreage vector per source, normalized endpoint,
      and element (see store_source);
    - ``region_areas`` and ``subbasin_areas``: float64 group totals
      (aggregate_groups).

    Each source keeps its own endpoints from January 1 of the year before
    ``start_year`` onward, so the first charted interval has a stored start.
    The manifest records this independent source coverage and the common map
    display coverage from reconcile_dates. The complete snapshot is staged on
    the destination volume and published only after validation.
    """
    from iwfm_build import AdapterBuild, validate_build_options

    validate_build_options(args)
    input_directory = Path(args.input).resolve()
    output_directory = Path(os.path.abspath(args.output))
    repository = Path(__file__).resolve().parent
    if not input_directory.is_dir():
        raise ValueError(f"--input: directory does not exist: {input_directory}")
    if getattr(args, "keep_backup", False) and not getattr(args, "overwrite", False):
        raise ValueError("--keep-backup requires --overwrite")

    viewer_metadata = {}
    design_tokens = apply_viewer_metadata(viewer_metadata, args)
    adapter_build = AdapterBuild(args)
    if "nonponded" in adapter_build.adapter.sources:
        adapter_build.adapter.validate_nonponded_codes()
    paths = adapter_build.discover_input_paths()
    if getattr(args, "model_directory", None):
        model_root = Path(args.model_directory).resolve()
    else:
        model_root = Path(args.rootzone_main).resolve().parent.parent
    zone_definition = find_zone_definition(input_directory)
    zone_definition_source = (
        Path(args.zone_definition_source).resolve()
        if getattr(args, "zone_definition_source", None)
        else None
    )
    if zone_definition_source is not None:
        if zone_definition is None:
            raise ValueError(
                "--zone-definition-source was supplied but no consumed zone definition was found"
            )
        if file_identity(zone_definition_source) != file_identity(zone_definition):
            raise ValueError(
                "Configured zone definition and consumed build copy have different identities"
            )
    if zone_definition is not None:
        paths["subbasins"] = zone_definition
    configuration_paths = _snapshot_configuration_paths(args)

    def protected_input_paths():
        return [
            repository,
            input_directory,
            *paths.values(),
            zone_definition_source,
            *configuration_paths.values(),
        ]

    protected_paths = protected_input_paths()
    output_directory = validate_output_path(
        output_directory,
        protected_paths,
        setting="--output",
        allow_existing=bool(getattr(args, "overwrite", False)),
        allow_empty_directory=True,
        expected_kind="directory",
    )
    if output_directory.exists() and any(output_directory.iterdir()):
        if not getattr(args, "overwrite", False):
            raise ValueError(
                f"--output: populated snapshot already exists: {output_directory}; "
                "use --overwrite only to replace a verified snapshot"
            )
        _validate_snapshot_directory(output_directory, require_provenance=False)

    output_directory.parent.mkdir(parents=True, exist_ok=True)
    stage = temporary_directory(output_directory.parent, ".iwfm-snapshot-stage-")
    failure = None
    try:
        html = render_viewer(imagery=imagery, design_tokens=design_tokens)
        print("Reading geometry...", flush=True)
        elements = geometry(paths["nodes"], paths["elements"])
        element_ids = {element[0] for element in elements}
        zone_names, zone_by_element = (
            subbasins(zone_definition, element_ids) if zone_definition else ({}, {})
        )
        database_path = stage / "landuse.sqlite"
        with closing(sqlite3.connect(database_path)) as connection:
            initialize_snapshot_database(connection)
            write_element_records(connection, elements, zone_by_element, args.utm_zone)
            source_dates, codes = store_land_use_sources(
                connection, adapter_build, element_ids, args.start_year
            )
            aggregate_groups(connection, "region", codes)
            if zone_definition:
                aggregate_groups(connection, "subbasin", codes)
            manifest = build_manifest(
                args,
                paths,
                len(elements),
                zone_names,
                zone_definition,
                source_dates,
                codes,
                adapter_build,
                viewer_metadata,
            )
            revision = source_revision(repository)
            manifest["viewer_software"] = snapshot_software_metadata(
                {
                    "verified": {
                        "software": {"name": APPLICATION_NAME, "version": None},
                        "source_revision": revision,
                    }
                }
            )
            revision_record = {"verified": {"source_revision": revision}}
            manifest["portable_provenance"] = portable_metadata(build_record=revision_record)
            (stage / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            (stage / "index.html").write_text(html, encoding="utf-8")
            connection.execute("ANALYZE")
            connection.commit()
        _validate_snapshot_directory(stage, require_provenance=False)
        provenance = build_snapshot_provenance(
            manifest=manifest,
            args=args,
            source_paths=paths,
            model_root=model_root,
            configuration_paths=configuration_paths,
            repository=repository,
            artifact_directory=stage,
            design_tokens_path=configuration_paths["design_tokens"],
            imagery=imagery,
            source_revision_record=revision,
            zone_definition_source=zone_definition_source,
        )
        (stage / SNAPSHOT_PROVENANCE_FILENAME).write_text(
            json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        _validate_snapshot_directory(stage)
        backup_paths = publish_directory(
            stage,
            output_directory,
            overwrite=bool(getattr(args, "overwrite", False)),
            protected_paths=protected_input_paths(),
            setting="--output",
            verify_existing=lambda directory: _validate_snapshot_directory(
                directory, require_provenance=False
            ),
            verify_published=_validate_snapshot_directory,
            keep_backup=bool(getattr(args, "keep_backup", False)),
        )
    except Exception as error:
        failure = error
        raise
    finally:
        if stage.exists():
            try:
                shutil.rmtree(stage)
            except OSError as cleanup_error:
                detail = f"snapshot staging cleanup failed at {stage}: {cleanup_error}"
                if failure is not None:
                    detail = f"{failure}; {detail}"
                raise RuntimeError(detail) from cleanup_error
    print(
        f"Built {output_directory}: {len(elements):,} elements; "
        f"display years {args.start_year}–{manifest['last_year']}",
        flush=True,
    )
    for backup in backup_paths:
        print(f"Previous snapshot retained at: {backup}", flush=True)


def active_periods_for_year(manifest: dict, year: int) -> dict[str, str]:
    """Choose each source's endpoint for the July 1 map date within common coverage."""
    map_query_date = f"{year}-07-01"
    active_periods = {}
    for source, endpoints in manifest["dates"].items():
        interval_end = period_end_for_day(endpoints, map_query_date)
        if not interval_end or not manifest["start_year"] <= year <= manifest["last_year"]:
            raise ValueError(f"No {source} input coverage for {map_query_date}")
        active_periods[source] = interval_end
    return active_periods


def geometry_response(connection: sqlite3.Connection) -> list[dict]:
    """Return element IDs, geographic assignments, stored areas, and vertices for the map."""
    return [
        {
            "id": element_id,
            "region": region_id,
            "subbasin": zone_id,
            "acres": acres,
            "xy": json.loads(vertices),
        }
        for element_id, region_id, zone_id, acres, vertices in connection.execute(
            "SELECT id,region,subbasin,acres,xy FROM elements"
        )
    ]


def map_response(
    connection: sqlite3.Connection,
    manifest: dict,
    active_periods: dict[str, str],
    codes: list[str],
    mode: str,
    percent: bool,
) -> dict:
    """Calculate element, subregion, or zone maps from stored acreage vectors."""
    if mode not in ("element", "region", "subbasin"):
        raise ValueError("Unknown mode")
    if mode == "subbasin" and not manifest["subbasins"]:
        raise ValueError("No subbasin zone file in snapshot")
    if not codes or any(
        code not in [code for source_codes in manifest["codes"].values() for code in source_codes]
        for code in codes
    ):
        raise ValueError("Unknown map category")
    values_by_group = {}
    group_field = {"element": "id", "region": "region", "subbasin": "subbasin"}[mode]
    acres_by_group = (
        dict(
            connection.execute(
                f"SELECT {group_field},SUM(acres) FROM elements GROUP BY {group_field}"
            )
        )
        if percent
        else {}
    )
    for source, interval_end in active_periods.items():
        category_indices = [
            manifest["codes"][source].index(code)
            for code in codes
            if code in manifest["codes"][source]
        ]
        if not category_indices:
            continue
        category_count = len(manifest["codes"][source])
        vector_format = "<" + ("f" if mode == "element" else "d") * category_count
        table, field = {
            "element": ("areas", "element"),
            "region": ("region_areas", "region"),
            "subbasin": ("subbasin_areas", "subbasin"),
        }[mode]
        for group_id, blob in connection.execute(
            f"SELECT {field},vals FROM {table} WHERE source=? AND effective=?",
            (source, interval_end),
        ):
            vector = struct.unpack(vector_format, blob)
            values_by_group[group_id] = values_by_group.get(group_id, 0) + sum(
                vector[index] for index in category_indices
            )
    if percent:
        values_by_group = {
            group_id: 100 * value / acres_by_group[group_id] if acres_by_group[group_id] else 0
            for group_id, value in values_by_group.items()
        }
    return {"values": values_by_group, "effective": active_periods}


def selected_element_ids(raw_ids: str) -> list[int]:
    """Parse, deduplicate, and sort element IDs, enforcing the 500-element limit."""
    element_ids = sorted(set(int(value) for value in raw_ids.split(",")))
    if not element_ids or len(element_ids) > MAX_SELECTED_ELEMENTS:
        raise ValueError(f"Select between 1 and {MAX_SELECTED_ELEMENTS} elements")
    return element_ids


def selection_response(
    connection: sqlite3.Connection,
    manifest: dict,
    active_periods: dict[str, str],
    element_ids: list[int],
) -> dict:
    """Return selected-element acreage totals, independent source histories, and periods."""
    placeholders = ",".join("?" for _ in element_ids)
    count, acres = connection.execute(
        f"SELECT COUNT(*),SUM(acres) FROM elements WHERE id IN ({placeholders})",
        element_ids,
    ).fetchone()
    if count != len(element_ids):
        raise ValueError("Unknown element in selection")
    series = {}
    for source, codes in manifest["codes"].items():
        category_count = len(codes)
        vector_format = "<" + "f" * category_count
        totals = {}
        for interval_end, blob in connection.execute(
            f"SELECT effective,vals FROM areas WHERE source=? AND element IN ({placeholders}) ORDER BY effective",
            (source, *element_ids),
        ):
            values = totals.setdefault(interval_end, [0.0] * category_count)
            for index, value in enumerate(struct.unpack(vector_format, blob)):
                values[index] += value
        series[source] = [
            {"effective": interval_end, "values": values}
            for interval_end, values in sorted(totals.items())
        ]
    return {
        "ids": element_ids,
        "acres": acres,
        "count": count,
        "series": series,
        "periods": input_periods(manifest, active_periods),
    }


def group_history_response(
    connection: sqlite3.Connection,
    manifest: dict,
    active_periods: dict[str, str],
    kind: str,
    group_id: int,
) -> dict:
    """Return one element, subregion, or zone history with its map-year periods."""
    is_region = kind == "region"
    is_subbasin = kind == "subbasin"
    field = "subbasin" if is_subbasin else "region" if is_region else "id"
    row = connection.execute(
        f"SELECT MIN(region),SUM(acres),COUNT(*) FROM elements WHERE {field}=?",
        (group_id,),
    ).fetchone()
    if not row or not row[2]:
        raise ValueError("Unknown selection")
    series = {}
    for source in manifest["codes"]:
        category_count = len(manifest["codes"][source])
        vector_format = "<" + ("f" if not (is_region or is_subbasin) else "d") * category_count
        table, key = (
            ("subbasin_areas", "subbasin")
            if is_subbasin
            else ("region_areas", "region")
            if is_region
            else ("areas", "element")
        )
        series[source] = [
            {"effective": interval_end, "values": struct.unpack(vector_format, blob)}
            for interval_end, blob in connection.execute(
                f"SELECT effective,vals FROM {table} WHERE source=? AND {key}=? ORDER BY effective",
                (source, group_id),
            )
        ]
    return {
        "id": group_id,
        "region": f"Subregion {row[0]}",
        "name": zone_display_name(manifest, group_id) if is_subbasin else None,
        "acres": row[1],
        "count": row[2],
        "series": series,
        "periods": input_periods(manifest, active_periods),
    }


def serve(args: argparse.Namespace, *, imagery: str) -> None:
    """Serve an existing snapshot to a browser at ``http://127.0.0.1:<port>/``.

    Reads ``manifest.json`` once and opens ``landuse.sqlite`` read-only for
    each geometry or acreage API request; the adapter dependencies are not
    needed. For display year Y, each
    source independently uses the interval containing its July 1 map query
    date, within the common map display coverage. Element values are summed
    from stored float32 vectors and subregion and zone values from float64
    vectors. Invalid query values receive HTTP 400 and unknown paths HTTP 404.
    Runs until interrupted.
    """
    out = Path(args.output)
    manifest = reconcile_dates(json.loads((out / "manifest.json").read_text()))
    from viewer_coverage import prepare_export_manifest

    manifest = prepare_export_manifest(manifest, None, None)
    _, build_record = read_snapshot_provenance(out)
    repository = Path(__file__).resolve().parent
    serving_revision = source_revision(repository)
    manifest["viewer_software"] = snapshot_software_metadata(build_record)
    manifest["portable_provenance"] = portable_metadata(
        build_record=build_record, serving_revision=serving_revision
    )
    design_tokens = apply_viewer_metadata(manifest, args)
    db = out / "landuse.sqlite"
    html = render_viewer(imagery=imagery, design_tokens=design_tokens)

    @lru_cache(maxsize=100)
    def chosen(year: int) -> dict[str, str]:
        return active_periods_for_year(manifest, year)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            try:
                if u.path == "/":
                    return self.send_html(html)
                if u.path == "/api/manifest":
                    return self.send_json(manifest)
                conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
                try:
                    if u.path == "/api/geometry":
                        return self.send_json(geometry_response(conn))
                    if u.path == "/api/map":
                        year = int(q["year"][0])
                        active = chosen(year)
                        codes = q["codes"][0].split(",")
                        pct = q.get("percent", ["0"])[0] == "1"
                        mode = q.get("mode", ["element"])[0]
                        return self.send_json(
                            map_response(conn, manifest, active, codes, mode, pct)
                        )
                    if u.path == "/api/elements":
                        ids = selected_element_ids(q["ids"][0])
                        year = int(q["year"][0])
                        active = chosen(year)
                        return self.send_json(selection_response(conn, manifest, active, ids))
                    if u.path.startswith(("/api/element/", "/api/region/", "/api/subbasin/")):
                        group_id = int(u.path.rsplit("/", 1)[1])
                        year = int(q["year"][0])
                        active = chosen(year)
                        kind = (
                            "subbasin"
                            if u.path.startswith("/api/subbasin/")
                            else "region"
                            if u.path.startswith("/api/region/")
                            else "element"
                        )
                        return self.send_json(
                            group_history_response(conn, manifest, active, kind, group_id)
                        )
                    self.send_error(404)
                finally:
                    conn.close()
            except (ValueError, KeyError, IndexError) as e:
                self.send_error(400, str(e))

        def send_json(self, obj):
            b = json.dumps(obj, separators=(",", ":")).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def send_html(self, html):
            b = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    url = f"http://127.0.0.1:{args.port}/"
    print("Open " + url + " (Ctrl+C to stop)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


STATIC_API = r"""
const staticCache=new Map();let staticGeometry=null,staticIndex=null,staticAreas=null;
async function staticFetch(path,kind='json'){
  if(!staticCache.has(path))staticCache.set(path,(async()=>{
    let response=await fetch(path);if(!response.ok)throw Error(`${path}: HTTP ${response.status}`);
    if(kind==='binary')return new Float32Array(await new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
    if(kind==='gzip')return new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).json();
    return response.json();
  })());
  return staticCache.get(path);
}
function staticPeriods(year){let t=`${year}-07-01`,result={};for(const [source,dates] of Object.entries(manifest.dates)){
  let effective=dates.find(d=>d>t);if(!effective)throw Error(`No ${source} input coverage for ${t}`);let i=dates.indexOf(effective),raw=new Date(Date.parse(effective+'T00:00:00Z')-86400000).toISOString().slice(0,10)+' 24:00';
  result[source]={effective,raw,start:i?dates[i-1]:null};
}return result}
function staticSeries(raw){return Object.fromEntries(Object.entries(raw).map(([source,records])=>[source,records.map(([effective,values])=>({effective,values}))]))}
function staticGroupArea(mode,id){let g=staticAreas[mode].get(id);if(!g)throw Error('Unknown selection');return g}
async function api(path){
  let u=new URL(path,location.href),route=u.pathname;
  if(route==='/api/manifest')return staticFetch('./manifest.json');
  if(route==='/api/geometry'){
    staticGeometry=await staticFetch('./geometry.json');
    staticIndex=new Map(staticGeometry.map((g,i)=>[g.id,i]));
    staticAreas={element:new Map(),region:new Map(),subbasin:new Map()};
    for(const g of staticGeometry)for(const [mode,id] of [['element',g.id],['region',g.region],['subbasin',g.subbasin]]){
      let a=staticAreas[mode].get(id)||{acres:0,count:0,region:g.region};a.acres+=g.acres;a.count++;staticAreas[mode].set(id,a);
    }
    return staticGeometry;
  }
  if(route==='/api/map'){
    let year=u.searchParams.get('year'),mode=u.searchParams.get('mode'),codes=u.searchParams.get('codes').split(','),pct=u.searchParams.get('percent')==='1';
    let data=await staticFetch(`./years/${year}.bin.gz`,'binary'),offsets=new Map(),position=0;
    for(const sourceCodes of Object.values(manifest.codes))for(const code of sourceCodes)offsets.set(code,position++);
    let columns=codes.map(c=>offsets.get(c));if(columns.some(c=>c===undefined))throw Error('Unknown category');
    let values={};for(let i=0;i<staticGeometry.length;i++){
      let g=staticGeometry[i],id=mode==='element'?g.id:mode==='region'?g.region:g.subbasin,sum=0;
      for(const col of columns)sum+=data[i*position+col];values[id]=(values[id]||0)+sum;
    }
    if(pct)for(const id of Object.keys(values))values[id]=100*values[id]/staticGroupArea(mode,+id).acres;
    return {values};
  }
  if(route==='/api/elements'){
    let ids=[...new Set(u.searchParams.get('ids').split(',').map(Number))].sort((a,b)=>a-b),year=u.searchParams.get('year');
    if(!ids.length||ids.length>500||ids.some(id=>!staticIndex.has(id)))throw Error('Unknown or oversized element selection');
    let shards=[...new Set(ids.map(id=>Math.floor(staticIndex.get(id)/128).toString().padStart(4,'0')))];
    let loaded=await Promise.all(shards.map(async shard=>[shard,await staticFetch(`./history/elements/${shard}.json.gz`,'gzip')]));
    let byShard=new Map(loaded),totals=Object.fromEntries(Object.keys(manifest.codes).map(s=>[s,new Map()]));
    for(const id of ids){
      let shard=Math.floor(staticIndex.get(id)/128).toString().padStart(4,'0'),raw=byShard.get(shard)[id];
      if(!raw)throw Error('No history for element '+id);
      for(const [source,records] of Object.entries(raw))for(const [effective,values] of records){
        let sum=totals[source].get(effective);
        if(!sum){sum=new Array(values.length).fill(0);totals[source].set(effective,sum)}
        values.forEach((value,i)=>sum[i]+=value);
      }
    }
    let series=Object.fromEntries(Object.entries(totals).map(([source,dates])=>[source,[...dates].sort(([a],[b])=>a.localeCompare(b)).map(([effective,values])=>({effective,values}))]));
    return {ids,acres:ids.reduce((sum,id)=>sum+staticGroupArea('element',id).acres,0),count:ids.length,series,periods:staticPeriods(year)};
  }
  let match=route.match(/^\/api\/(element|region|subbasin)\/(-?\d+)$/);
  if(match){
    let mode=match[1],id=+match[2],year=u.searchParams.get('year'),info=staticGroupArea(mode,id),raw;
    if(mode==='element'){
      let shard=Math.floor(staticIndex.get(id)/128).toString().padStart(4,'0');raw=(await staticFetch(`./history/elements/${shard}.json.gz`,'gzip'))[id];
    }else raw=(await staticFetch(`./history/${mode}.json.gz`,'gzip'))[id];
    if(!raw)throw Error('No history for '+mode+' '+id);
    return {id,region:`Subregion ${info.region}`,name:mode==='subbasin'?zoneName(id):null,acres:info.acres,count:info.count,series:staticSeries(raw),periods:staticPeriods(year)};
  }
  throw Error('Unknown data path: '+path);
}
"""


def write_static_export_data(
    connection: sqlite3.Connection, output_directory: Path, manifest: dict
) -> None:
    """Write geometry, annual maps, and source histories from a snapshot database."""
    elements = list(
        connection.execute("SELECT id,region,subbasin,acres,xy FROM elements ORDER BY id")
    )
    element_positions = {element_id: i for i, (element_id, *_) in enumerate(elements)}
    element_records = [
        {"id": element_id, "region": region, "subbasin": zone, "acres": acres, "xy": json.loads(xy)}
        for element_id, region, zone, acres, xy in elements
    ]
    (output_directory / "geometry.json").write_text(
        json.dumps(element_records, separators=(",", ":")), encoding="utf-8"
    )
    (output_directory / "manifest.json").write_text(
        json.dumps(manifest, separators=(",", ":")), encoding="utf-8"
    )
    sources = list(manifest["codes"])
    width = sum(len(manifest["codes"][source]) for source in sources)
    column_offsets = {}
    offset = 0
    for source in sources:
        column_offsets[source] = offset
        offset += len(manifest["codes"][source])
    for year in range(manifest["start_year"], manifest["last_year"] + 1):
        map_query_date = f"{year}-07-01"
        data = bytearray(len(elements) * width * 4)
        for source in sources:
            effective = period_end_for_day(manifest["dates"][source], map_query_date)
            count = 0
            for element_id, blob in connection.execute(
                "SELECT element,vals FROM areas WHERE source=? AND effective=?",
                (source, effective),
            ):
                position = element_positions[element_id]
                start = (position * width + column_offsets[source]) * 4
                data[start : start + len(blob)] = blob
                count += 1
            if count != len(elements):
                raise ValueError(f"{source} {effective}: {count} elements")
        with gzip.open(output_directory / "years" / f"{year}.bin.gz", "wb", compresslevel=6) as f:
            f.write(data)
    print(
        f"Exported {manifest['start_year']}–{manifest['last_year']} annual maps",
        flush=True,
    )
    for table, mode, key in [
        ("region_areas", "region", "region"),
        ("subbasin_areas", "subbasin", "subbasin"),
    ]:
        if mode == "subbasin" and not manifest.get("subbasins"):
            continue
        histories = {}
        for source, effective, group_id, blob in connection.execute(
            f"SELECT source,effective,{key},vals FROM {table} ORDER BY {key},source,effective"
        ):
            acreage_vector = struct.unpack("<" + "d" * len(manifest["codes"][source]), blob)
            histories.setdefault(group_id, {}).setdefault(source, []).append(
                [effective, acreage_vector]
            )
        with gzip.open(
            output_directory / "history" / f"{mode}.json.gz",
            "wt",
            encoding="utf-8",
            compresslevel=6,
        ) as f:
            json.dump(histories, f, separators=(",", ":"))
    shard = {}
    current = None

    def flush(shard_id):
        if shard_id is None:
            return
        with gzip.open(
            output_directory / "history" / "elements" / f"{shard_id:04d}.json.gz",
            "wt",
            encoding="utf-8",
            compresslevel=6,
        ) as f:
            json.dump(shard, f, separators=(",", ":"))

    for element_id, source, effective, blob in connection.execute(
        "SELECT element,source,effective,vals FROM areas ORDER BY element,source,effective"
    ):
        shard_id = element_positions[element_id] // ELEMENT_HISTORY_SHARD_SIZE
        if current != shard_id:
            flush(current)
            shard = {}
            current = shard_id
        acreage_vector = struct.unpack("<" + "f" * len(manifest["codes"][source]), blob)
        shard.setdefault(element_id, {}).setdefault(source, []).append([effective, acreage_vector])
    flush(current)


def export_web(args: argparse.Namespace, *, imagery: str) -> None:
    """Export an existing snapshot as a static site; viewers need a web server, not Python.

    Writes the complete site, a deterministic inventory sidecar, and an
    ownership marker to a same-volume staging directory. A populated existing
    destination is replaceable only when ``--overwrite`` is explicit and its
    ownership record verifies every existing file.
    """
    snapshot_directory = Path(args.output).resolve()
    out = Path(os.path.abspath(args.web_output))
    repository = Path(__file__).resolve().parent
    if getattr(args, "keep_backup", False) and not getattr(args, "overwrite", False):
        raise ValueError("--keep-backup requires --overwrite")
    protected = [
        repository,
        snapshot_directory,
        snapshot_directory / "landuse.sqlite",
        snapshot_directory / "manifest.json",
        snapshot_directory / SNAPSHOT_PROVENANCE_FILENAME,
    ]
    for role, configured in (
        ("dataset_config", getattr(args, "dataset_config", None)),
        ("design_tokens", getattr(args, "design_tokens", None)),
    ):
        if configured:
            protected.append(Path(configured).resolve())
    out = validate_output_path(
        out,
        protected,
        setting="--web-output",
        allow_existing=bool(getattr(args, "overwrite", False)),
        allow_empty_directory=True,
        expected_kind="directory",
    )
    manifest_path = snapshot_directory / "manifest.json"
    try:
        manifest = reconcile_dates(json.loads(manifest_path.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        raise ValueError(f"snapshot manifest cannot be read: {error}") from error
    validate_snapshot_payload(snapshot_directory, manifest)
    provenance_status, build_record = read_snapshot_provenance(snapshot_directory)
    from viewer_coverage import prepare_export_manifest

    manifest = prepare_export_manifest(manifest, None, None)
    export_revision = source_revision(repository)
    manifest["viewer_software"] = snapshot_software_metadata(build_record)
    manifest["portable_provenance"] = portable_metadata(
        build_record=build_record, export_revision=export_revision
    )
    token_override = getattr(args, "design_tokens", None)
    design_tokens_origin, design_tokens_asset = presentation_token_asset(
        manifest,
        Path(token_override).resolve() if token_override is not None else None,
    )
    design_tokens = apply_viewer_metadata(manifest, args)
    html = render_viewer(imagery=imagery, design_tokens=design_tokens)

    out.parent.mkdir(parents=True, exist_ok=True)
    stage = temporary_directory(out.parent, f".{out.name}.stage-")
    failure = None
    try:
        (stage / "years").mkdir()
        (stage / "history" / "elements").mkdir(parents=True)
        db = snapshot_directory / "landuse.sqlite"
        with closing(sqlite3.connect(f"file:{db.resolve()}?mode=ro", uri=True)) as connection:
            write_static_export_data(connection, stage, manifest)
        old = (
            "async function api(path){let r=await fetch(path);"
            "if(!r.ok)throw Error(await r.text());return r.json()}"
        )
        if html.count(old) != 1:
            raise ValueError("Static API insertion point changed")
        (stage / "index.html").write_text(html.replace(old, STATIC_API), encoding="utf-8")
        (stage / "README.txt").write_text(
            "IWFM land use explorer. Upload this directory to an HTTPS static web host, preserving every "
            "relative path. Serve index.html at its root. The site contains model input areas; restrict "
            "access to authorized viewers. To test locally, open a terminal in the exported website "
            "directory and run `python -m http.server 8000`, then open `http://localhost:8000/`.\n",
            encoding="utf-8",
        )
        inventory = inventory_files(stage)
        provenance = build_export_provenance(
            manifest=manifest,
            snapshot_directory=snapshot_directory,
            snapshot_provenance_status=provenance_status,
            snapshot_provenance=build_record,
            repository=repository,
            design_tokens_path=design_tokens_asset,
            design_tokens_origin=design_tokens_origin,
            configuration_paths={
                "dataset_declaration": Path(args.dataset_config).resolve()
                if getattr(args, "dataset_config", None)
                else None,
            },
            imagery=imagery,
            static_inventory=inventory,
            viewer_revision=export_revision,
        )
        (stage / EXPORT_PROVENANCE_FILENAME).write_text(
            json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        write_owner_marker(stage)
        _validate_static_export(stage, inventory)
        backup_paths = publish_directory(
            stage,
            out,
            overwrite=bool(getattr(args, "overwrite", False)),
            protected_paths=protected,
            setting="--web-output",
            verify_existing=verify_owner_marker,
            verify_published=verify_owner_marker,
            keep_backup=bool(getattr(args, "keep_backup", False)),
        )
    except Exception as error:
        failure = error
        raise
    finally:
        if stage.exists():
            try:
                shutil.rmtree(stage)
            except OSError as cleanup_error:
                detail = f"static staging cleanup failed at {stage}: {cleanup_error}"
                if failure is not None:
                    detail = f"{failure}; {detail}"
                raise RuntimeError(detail) from cleanup_error
    print(f"Static browser app written to {out}", flush=True)
    for backup in backup_paths:
        print(f"Previous static site retained at: {backup}", flush=True)


def _validate_static_export(directory: Path, expected_inventory: list[dict]) -> None:
    """Validate generated static artifacts and their ownership inventory."""
    required = {
        "index.html",
        "manifest.json",
        "geometry.json",
        "README.txt",
        EXPORT_PROVENANCE_FILENAME,
        OWNER_MARKER,
    }
    names = {path.name for path in directory.iterdir()}
    if not required.issubset(names) or "years" not in names or "history" not in names:
        raise ValueError("staged static export is missing required viewer artifacts")
    verify_inventory(
        directory,
        expected_inventory,
        excluded={EXPORT_PROVENANCE_FILENAME, OWNER_MARKER},
    )
    verify_owner_marker(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    for year in range(manifest["start_year"], manifest["last_year"] + 1):
        if not (directory / "years" / f"{year}.bin.gz").is_file():
            raise ValueError(f"staged static export is missing map year {year}")


def main(*, imagery):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    b = sub.add_parser("build")
    b.add_argument("--input", required=True)
    b.add_argument("--output", required=True)
    b.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace an existing verified snapshot; default refuses populated destinations",
    )
    b.add_argument(
        "--keep-backup",
        action="store_true",
        help="Retain the previous snapshot after an authorized overwrite",
    )
    b.add_argument("--zone-definition-source", type=Path, help=argparse.SUPPRESS)
    b.add_argument("--project-config", type=Path, help=argparse.SUPPRESS)
    b.add_argument("--model-directory", type=Path, help=argparse.SUPPRESS)
    b.add_argument("--start-year", type=int, default=2000)
    b.add_argument("--dataset-config", type=Path, help="Versioned dataset declaration JSON")
    b.add_argument("--design-tokens", type=Path, help="Complete versioned design-token JSON")
    b.add_argument("--project-schema-version", type=int, choices=(1, 2))
    b.add_argument(
        "--utm-zone",
        type=int,
        default=10,
        help="Input node UTM zone (default 10N for C2VSimFG)",
    )
    from iwfm_build import add_build_options

    add_build_options(b)
    s = sub.add_parser("serve")
    s.add_argument("--output", required=True)
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--dataset-config", type=Path, help="Override the declared dataset identity")
    s.add_argument("--design-tokens", type=Path, help="Override the complete design-token asset")
    e = sub.add_parser("export-web")
    e.add_argument("--output", required=True, help="Built explorer snapshot")
    e.add_argument("--web-output", required=True, help="Destination static site directory")
    e.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace a verified viewer-owned site; mixed-purpose directories are never replaced",
    )
    e.add_argument(
        "--keep-backup",
        action="store_true",
        help="Retain the previous site after an authorized overwrite",
    )
    e.add_argument("--dataset-config", type=Path, help="Override the declared dataset identity")
    e.add_argument("--design-tokens", type=Path, help="Override the complete design-token asset")
    args = parser.parse_args()
    if args.action == "build":
        from iwfm_build import validate_build_options

        try:
            validate_build_options(args)
        except ValueError as error:
            parser.error(str(error))
    action = {
        "build": lambda value: build(value, imagery=imagery),
        "serve": lambda value: serve(value, imagery=imagery),
        "export-web": lambda value: export_web(value, imagery=imagery),
    }[args.action]
    try:
        action(args)
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")
