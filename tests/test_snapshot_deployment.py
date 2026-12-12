import base64
import gzip
import hashlib
import json
import re
import socket
import sqlite3
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing, contextmanager
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from types import SimpleNamespace
from unittest.mock import patch
from viewer_provenance import SNAPSHOT_PROVENANCE_FILENAME, source_revision
from viewer_presentation import DEFAULT_DESIGN_TOKENS_PATH, resolve_viewer_presentation


ROOT = Path(__file__).resolve().parents[1]
ENTRY_POINTS = (
    "c2vsim_landuse_explorer_expanded.py",
    "c2vsim_landuse_explorer_naip.py",
)


def make_snapshot(directory):
    directory.mkdir()
    dates = [f"{year}-10-01" for year in range(1989, 1994)]
    manifest = {
        "start_year": 1990,
        "last_year": 1993,
        "count": 2,
        "utm_zone": 10,
        "map_crs": "EPSG:3857",
        "sources": {
            "subbasins": {
                "file": "C2VSimFG_ZBudget_GWSubbasins.DAT",
                "sha256": "synthetic",
            }
        },
        "subbasins": {"37": "5-021.64"},
        "dates": {"urban": dates},
        "codes": {"urban": ["U"]},
        "labels": {"U": "Urban"},
    }
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with closing(sqlite3.connect(directory / "landuse.sqlite")) as connection:
        connection.executescript(
            "CREATE TABLE elements(id INTEGER PRIMARY KEY, region INTEGER, subbasin INTEGER, acres REAL, xy TEXT);"
            "CREATE TABLE areas(source TEXT, effective TEXT, element INTEGER, vals BLOB, PRIMARY KEY(source,effective,element));"
            "CREATE TABLE region_areas(source TEXT, effective TEXT, region INTEGER, vals BLOB, PRIMARY KEY(source,effective,region));"
            "CREATE TABLE subbasin_areas(source TEXT, effective TEXT, subbasin INTEGER, vals BLOB, PRIMARY KEY(source,effective,subbasin));"
        )
        connection.executemany(
            "INSERT INTO elements VALUES (?,?,?,?,?)",
            [
                (1, 1, 37, 10.0, "[[0,0],[1,0],[0,1]]"),
                (2, 1, 37, 20.0, "[[1,0],[2,0],[1,1]]"),
            ],
        )
        for index, effective in enumerate(dates):
            values = (10.0 + index, 20.0 + index)
            for element, value in enumerate(values, 1):
                connection.execute(
                    "INSERT INTO areas VALUES (?,?,?,?)",
                    ("urban", effective, element, struct.pack("<f", value)),
                )
            total = struct.pack("<d", sum(values))
            connection.execute(
                "INSERT INTO region_areas VALUES (?,?,?,?)", ("urban", effective, 1, total)
            )
            connection.execute(
                "INSERT INTO subbasin_areas VALUES (?,?,?,?)", ("urban", effective, 37, total)
            )
        connection.commit()
    return manifest


def make_independent_period_snapshot(directory):
    """Write four source schedules with distinct interval boundaries and values."""
    directory.mkdir()
    dates = {
        "ponded": [
            "1989-10-01",
            "1990-10-01",
            "1991-10-01",
            "1992-10-01",
            "1993-10-01",
            "1994-10-01",
        ],
        "nonponded": [
            "1989-10-01",
            "1990-04-01",
            "1991-09-01",
            "1992-06-30",
            "1992-12-15",
            "1993-06-01",
            "1994-06-01",
        ],
        "native": [
            "1989-10-01",
            "1990-01-01",
            "1991-12-01",
            "1992-05-01",
            "1993-01-01",
            "1994-01-01",
        ],
        "urban": [
            "1989-10-01",
            "1990-07-01",
            "1991-11-01",
            "1992-02-01",
            "1993-02-01",
            "1994-02-01",
        ],
    }
    codes = {
        "ponded": ["P"],
        "nonponded": ["N"],
        "native": ["V"],
        "urban": ["U"],
    }
    manifest = {
        "start_year": 1990,
        "last_year": 1993,
        "coverage_end": "1994-01-01",
        "count": 2,
        "utm_zone": 10,
        "map_crs": "EPSG:3857",
        "subbasins": {"7": "Synthetic zone"},
        "input_reader": {"coverage_start": "1989-10-01T00:00:00"},
        "dates": dates,
        "codes": codes,
        "labels": {"P": "Ponded", "N": "Nonponded", "V": "Native", "U": "Urban"},
    }
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with closing(sqlite3.connect(directory / "landuse.sqlite")) as connection:
        connection.executescript(
            "CREATE TABLE elements(id INTEGER PRIMARY KEY, region INTEGER, subbasin INTEGER, acres REAL, xy TEXT);"
            "CREATE TABLE areas(source TEXT, effective TEXT, element INTEGER, vals BLOB, PRIMARY KEY(source,effective,element)) WITHOUT ROWID;"
        )
        connection.executemany(
            "INSERT INTO elements VALUES (?,?,?,?,?)",
            [
                (1, 1, 7, 10.0, "[[0,0],[1,0],[0,1]]"),
                (2, 1, 7, 20.0, "[[1,0],[2,0],[1,1]]"),
            ],
        )
        for source_index, (source, endpoints) in enumerate(dates.items()):
            for endpoint_index, effective in enumerate(endpoints):
                for element_id in (1, 2):
                    value = float(source_index * 100 + endpoint_index * 10 + element_id - 1)
                    connection.execute(
                        "INSERT INTO areas VALUES (?,?,?,?)",
                        (source, effective, element_id, struct.pack("<f", value)),
                    )
        connection.commit()
    return manifest


def unpack_json_gzip(path):
    return json.loads(gzip.decompress(path.read_bytes()))


@contextmanager
def running_viewer(script, snapshot, extra_args=()):
    script_path = Path(script)
    if not script_path.is_absolute():
        script_path = ROOT / script_path
    source_root = script_path.parent
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen(
        [
            sys.executable,
            "-S",
            "-B",
            str(script_path),
            "serve",
            "--output",
            str(snapshot),
            "--port",
            str(port),
            *map(str, extra_args),
        ],
        cwd=source_root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AssertionError(f"Viewer server exited: {process.stderr.read()}")
            try:
                with urlopen(base + "/", timeout=0.25) as response:
                    response.read()
                break
            except (OSError, URLError):
                time.sleep(0.05)
        else:
            raise AssertionError("Viewer server did not start before the timeout")
        yield base
    finally:
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        if process.stderr:
            process.stderr.close()


class SnapshotDeploymentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.snapshot = self.directory / "snapshot"
        self.manifest = make_snapshot(self.snapshot)

    def run_standard_library(self, *arguments):
        return subprocess.run(
            [sys.executable, "-S", "-B", *map(str, arguments)],
            cwd=self.directory,
            capture_output=True,
            text=True,
        )

    def assert_revision_record(self, actual, expected, *, compact=False):
        self.assertEqual(actual["status"], expected["status"])
        revision = expected.get("revision")
        if compact and isinstance(revision, str):
            revision = revision[:12]
        self.assertEqual(actual["revision"], revision)
        self.assertEqual(actual["dirty"], expected.get("dirty"))

    def copy_source_distribution(self, destination):
        destination.mkdir(parents=True)
        for source in ROOT.glob("*.py"):
            shutil.copy2(source, destination / source.name)
        shutil.copy2(ROOT / "subbasin_names.json", destination / "subbasin_names.json")
        shutil.copytree(ROOT / "viewer_assets", destination / "viewer_assets")

    def test_existing_snapshot_serves_api_without_adapter_or_input_files(self):
        self.assertEqual(
            {path.name for path in self.snapshot.iterdir()},
            {"manifest.json", "landuse.sqlite"},
        )
        for script, imagery in (
            (ENTRY_POINTS[0], "current"),
            (ENTRY_POINTS[1], "historical-naip"),
        ):
            with self.subTest(imagery=imagery), running_viewer(script, self.snapshot) as base:
                with urlopen(base + "/", timeout=2) as response:
                    html = response.read().decode("utf-8")
                self.assertIn('id="about-panel"', html)
                if imagery == "current":
                    self.assertNotIn('id="imageryyear"', html)
                else:
                    self.assertIn('id="imageryyear"', html)
                with urlopen(base + "/api/manifest", timeout=2) as response:
                    manifest = json.load(response)
                self.assertEqual(manifest["start_year"], 1990)
                self.assertEqual(manifest["viewer_presentation"]["design_token_schema_version"], 1)
                self.assertNotIn("model_configuration", manifest)
                self.assertEqual(
                    manifest["zone_display"]["names"]["37"], "North American (5-021.64)"
                )
                self.assertEqual(
                    manifest["portable_provenance"]["snapshot_build_provenance"],
                    "unavailable",
                )
                self.assert_revision_record(
                    manifest["portable_provenance"]["serving_revision"],
                    source_revision(ROOT),
                    compact=True,
                )
                self.assertEqual(
                    manifest["export_coverage"]["restricted"],
                    False,
                )
                with urlopen(
                    base + "/api/map?year=1990&mode=element&codes=U&percent=0", timeout=2
                ) as response:
                    mapped = json.load(response)
                self.assertEqual(mapped["values"], {"1": 11.0, "2": 21.0})
                self.assertEqual(mapped["effective"]["urban"], "1990-10-01")
                with urlopen(base + "/api/elements?ids=1&year=1990", timeout=2) as response:
                    detail = json.load(response)
                self.assertEqual(
                    [record["effective"] for record in detail["series"]["urban"]],
                    self.manifest["dates"]["urban"],
                )
                self.assertEqual(detail["series"]["urban"][1]["values"], [11.0])

    def test_local_serving_refuses_invalid_snapshot_provenance(self):
        import landuse_viewer_backend

        (self.snapshot / SNAPSHOT_PROVENANCE_FILENAME).write_text(
            json.dumps({"schema_version": 99}), encoding="utf-8"
        )
        args = SimpleNamespace(
            output=str(self.snapshot),
            port=0,
            dataset_config=None,
            design_tokens=None,
        )
        with (
            patch("landuse_viewer_backend.ThreadingHTTPServer") as server,
            self.assertRaisesRegex(ValueError, "schema is unsupported"),
        ):
            landuse_viewer_backend.serve(args, imagery="current")
        server.assert_not_called()

    def test_standalone_and_static_exports_work_under_python_s_for_both_modes(self):
        for script, imagery in (
            (ENTRY_POINTS[0], "current"),
            (ENTRY_POINTS[1], "historical-naip"),
        ):
            with self.subTest(imagery=imagery):
                standalone = self.directory / f"{imagery}.html"
                result = self.run_standard_library(
                    ROOT / "export_landuse_standalone.py",
                    "--data",
                    self.snapshot,
                    "--viewer",
                    ROOT / script,
                    "--html",
                    standalone,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                html = standalone.read_text(encoding="utf-8")
                if imagery == "current":
                    self.assertNotIn('id="imageryyear"', html)
                else:
                    self.assertIn('id="imageryyear"', html)
                embedded_manifest = json.loads(
                    re.search(
                        r'<script id="data-manifest" type="application/json">(.*?)</script>',
                        html,
                        re.S,
                    ).group(1)
                )
                self.assertEqual(embedded_manifest["start_year"], 1990)
                self.assertEqual(
                    embedded_manifest["viewer_presentation"]["design_token_schema_version"],
                    1,
                )
                self.assertNotIn("model_configuration", embedded_manifest)
                self.assertEqual(
                    embedded_manifest["zone_display"]["names"]["37"],
                    "North American (5-021.64)",
                )
                portable = embedded_manifest["portable_provenance"]
                self.assertEqual(portable["snapshot_build_provenance"], "unavailable")
                self.assert_revision_record(
                    portable["export_revision"], source_revision(ROOT), compact=True
                )
                self.assertEqual(portable["serving_revision"]["status"], "unavailable")
                self.assertIsNone(embedded_manifest["viewer_software"]["build_revision"])
                export_record = json.loads(
                    Path(str(standalone) + ".provenance.json").read_text(encoding="utf-8")
                )
                verified_export = export_record["verified"]
                self.assertIn("declared", export_record)
                self.assertEqual(
                    export_record["declared"]["dataset_declaration"],
                    embedded_manifest.get("dataset"),
                )
                self.assertNotIn("dataset_declaration", verified_export)
                self.assertEqual(
                    verified_export["snapshot_build_provenance"]["status"], "unavailable"
                )
                self.assertIn("not reverified", verified_export["warnings"][0])
                self.assertEqual(
                    verified_export["exported_artifacts"]["standalone_html"]["sha256"],
                    hashlib.sha256(standalone.read_bytes()).hexdigest(),
                )
                payload = re.search(
                    r'<script id="data-urban-values" type="application/octet-stream">'
                    r"(.*?)</script>",
                    html,
                    re.S,
                ).group(1)
                values = gzip.decompress(base64.b64decode(payload))
                self.assertEqual(
                    struct.unpack("<" + "f" * (len(values) // 4), values),
                    (
                        10.0,
                        20.0,
                        11.0,
                        21.0,
                        12.0,
                        22.0,
                        13.0,
                        23.0,
                        14.0,
                        24.0,
                    ),
                )

                static = self.directory / f"static-{imagery}"
                result = self.run_standard_library(
                    ROOT / script,
                    "export-web",
                    "--output",
                    self.snapshot,
                    "--web-output",
                    static,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue((static / "index.html").is_file())
                site_readme = (static / "README.txt").read_text(encoding="utf-8")
                self.assertIn("IWFM land use explorer", site_readme)
                self.assertNotIn("C2VSimFG", site_readme)
                self.assertTrue((static / "geometry.json").is_file())
                self.assertTrue((static / "years" / "1990.bin.gz").is_file())
                self.assertTrue((static / "history" / "elements" / "0000.json.gz").is_file())
                self.assertTrue((static / "history" / "region.json.gz").is_file())
                self.assertTrue((static / "history" / "subbasin.json.gz").is_file())
                static_manifest = json.loads((static / "manifest.json").read_text(encoding="utf-8"))
                static_provenance = json.loads(
                    (static / "export-provenance.json").read_text(encoding="utf-8")
                )
                self.assertEqual(static_manifest["start_year"], 1990)
                self.assertEqual(
                    static_manifest["snapshot_coverage"]["source_endpoints"],
                    self.manifest["dates"],
                )
                self.assertEqual(static_manifest["export_coverage"]["restricted"], False)
                self.assertIsNone(static_manifest["viewer_software"]["build_revision"])
                self.assertEqual(
                    static_manifest["export_coverage"]["effective"]["map_display_years"],
                    {
                        "start_year": self.manifest["start_year"],
                        "end_year": self.manifest["last_year"],
                    },
                )
                self.assertEqual(
                    static_manifest["viewer_presentation"]["design_token_schema_version"], 1
                )
                self.assertNotIn("model_configuration", static_manifest)
                self.assertEqual(
                    struct.unpack(
                        "<ff", gzip.decompress((static / "years" / "1990.bin.gz").read_bytes())
                    ),
                    (11.0, 21.0),
                )
                element_history = unpack_json_gzip(static / "history" / "elements" / "0000.json.gz")
                self.assertEqual(
                    [record[0] for record in element_history["1"]["urban"]],
                    self.manifest["dates"]["urban"],
                )
                inventory = static_provenance["verified"]["exported_artifacts"]["static_files"]
                self.assertTrue(inventory)
                self.assertNotIn("export-provenance.json", [record["path"] for record in inventory])
                for record in inventory:
                    artifact = static / Path(record["path"])
                    self.assertEqual(
                        hashlib.sha256(artifact.read_bytes()).hexdigest(), record["sha256"]
                    )

    def test_standalone_overwrite_requires_authorization_for_html_and_sidecar(self):
        output = self.directory / "protected.html"
        sidecar = Path(str(output) + ".provenance.json")
        output.write_bytes(b"accepted HTML")
        sidecar.write_bytes(b"accepted provenance")

        result = self.run_standard_library(
            ROOT / "export_landuse_standalone.py",
            "--data",
            self.snapshot,
            "--viewer",
            ROOT / ENTRY_POINTS[0],
            "--html",
            output,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("destination already exists", result.stderr)
        self.assertEqual(output.read_bytes(), b"accepted HTML")
        self.assertEqual(sidecar.read_bytes(), b"accepted provenance")

        result = self.run_standard_library(
            ROOT / "export_landuse_standalone.py",
            "--data",
            self.snapshot,
            "--viewer",
            ROOT / ENTRY_POINTS[0],
            "--html",
            output,
            "--overwrite",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        record = json.loads(sidecar.read_text(encoding="utf-8"))
        self.assertEqual(
            record["verified"]["exported_artifacts"]["standalone_html"]["sha256"],
            hashlib.sha256(output.read_bytes()).hexdigest(),
        )

    def test_static_overwrite_refuses_mixed_directory_and_allows_verified_site(self):
        static = self.directory / "owned-static"
        command = [
            ROOT / ENTRY_POINTS[0],
            "export-web",
            "--output",
            self.snapshot,
            "--web-output",
            static,
        ]
        result = self.run_standard_library(*command)
        self.assertEqual(result.returncode, 0, result.stderr)
        original_html = (static / "index.html").read_bytes()
        sentinel = static / "owner-notes.txt"
        sentinel.write_text("unrelated file", encoding="utf-8")

        result = self.run_standard_library(*command, "--overwrite")
        self.assertEqual(result.returncode, 2)
        self.assertIn("verified viewer-owned destination", result.stderr)
        self.assertEqual((static / "index.html").read_bytes(), original_html)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "unrelated file")

        sentinel.unlink()
        result = self.run_standard_library(*command, "--overwrite")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((static / "export-provenance.json").is_file())
        self.assertTrue((static / ".iwfm-viewer-owner.json").is_file())

    def test_static_shard_failure_preserves_previous_verified_site(self):
        import landuse_viewer_backend

        static = self.directory / "failure-safe-site"
        result = self.run_standard_library(
            ROOT / ENTRY_POINTS[0],
            "export-web",
            "--output",
            self.snapshot,
            "--web-output",
            static,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        old_html = (static / "index.html").read_bytes()
        old_provenance = (static / "export-provenance.json").read_bytes()
        original_gzip_open = landuse_viewer_backend.gzip.open

        def fail_first_map_shard(path, *args, **kwargs):
            if Path(path).parent.name == "years":
                raise OSError("injected annual map shard failure")
            return original_gzip_open(path, *args, **kwargs)

        with patch("landuse_viewer_backend.gzip.open", side_effect=fail_first_map_shard):
            with self.assertRaisesRegex(OSError, "annual map shard failure"):
                landuse_viewer_backend.export_web(
                    SimpleNamespace(
                        output=self.snapshot,
                        web_output=static,
                        dataset_config=None,
                        design_tokens=None,
                        overwrite=True,
                    ),
                    imagery="current",
                )
        self.assertEqual((static / "index.html").read_bytes(), old_html)
        self.assertEqual((static / "export-provenance.json").read_bytes(), old_provenance)
        self.assertFalse(list(self.directory.glob(".failure-safe-site.stage-*")))

    def test_metadata_and_token_overrides_reach_each_deployment_without_snapshot_changes(self):
        dataset = {
            "version": 1,
            "model": "Synthetic IWFM <img src=x onerror=alert(1)>",
            "dataset_id": "fixture",
            "version_label": "test",
            "status": "development",
            "status_note": "Owner-declared & not independently verified.",
        }
        dataset_path = self.directory / "dataset.json"
        dataset_path.write_text(json.dumps(dataset), encoding="utf-8")
        tokens = json.loads(
            (ROOT / "viewer_assets" / "design_tokens.json").read_text(encoding="utf-8")
        )
        tokens["colors"]["header_background"] = "#102030"
        token_path = self.directory / "design-tokens.json"
        token_path.write_text(json.dumps(tokens), encoding="utf-8")
        extra_args = ("--dataset-config", dataset_path, "--design-tokens", token_path)
        original_database = (self.snapshot / "landuse.sqlite").read_bytes()
        original_manifest = (self.snapshot / "manifest.json").read_bytes()

        for script, imagery in (
            (ENTRY_POINTS[0], "current"),
            (ENTRY_POINTS[1], "historical-naip"),
        ):
            with self.subTest(imagery=imagery):
                with running_viewer(script, self.snapshot, extra_args) as base:
                    with urlopen(base + "/api/manifest", timeout=2) as response:
                        local_manifest = json.load(response)
                    with urlopen(base + "/", timeout=2) as response:
                        local_html = response.read().decode("utf-8")
                self.assertEqual(local_manifest["dataset"], dataset)
                source_identity = source_revision(ROOT)
                self.assert_revision_record(
                    local_manifest["portable_provenance"]["serving_revision"],
                    source_identity,
                    compact=True,
                )
                self.assertEqual(
                    local_manifest["portable_provenance"]["export_revision"]["status"],
                    "unavailable",
                )
                self.assertEqual(
                    local_manifest["viewer_presentation"]["source"], "explicit override"
                )
                self.assertIn("--colors-header-background:#102030", local_html)

                static = self.directory / f"static-override-{imagery}"
                result = self.run_standard_library(
                    ROOT / script,
                    "export-web",
                    "--output",
                    self.snapshot,
                    "--web-output",
                    static,
                    *extra_args,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                static_manifest = json.loads((static / "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(static_manifest["dataset"], dataset)
                static_provenance = json.loads(
                    (static / "export-provenance.json").read_text(encoding="utf-8")
                )
                self.assertEqual(static_provenance["declared"]["dataset_declaration"], dataset)
                self.assertNotIn("dataset_declaration", static_provenance["verified"])
                export_identity = static_provenance["verified"]["software"]["source_revision"]
                self.assert_revision_record(
                    export_identity,
                    source_identity,
                    compact=False,
                )
                self.assert_revision_record(
                    static_manifest["portable_provenance"]["export_revision"],
                    export_identity,
                    compact=True,
                )
                self.assertEqual(
                    static_manifest["viewer_presentation"]["design_tokens"]["colors"][
                        "header_background"
                    ],
                    "#102030",
                )

                standalone = self.directory / f"standalone-override-{imagery}.html"
                result = self.run_standard_library(
                    ROOT / "export_landuse_standalone.py",
                    "--data",
                    self.snapshot,
                    "--viewer",
                    ROOT / script,
                    "--html",
                    standalone,
                    *extra_args,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                standalone_html = standalone.read_text(encoding="utf-8")
                match = re.search(
                    r'<script id="data-manifest" type="application/json">(.*?)</script>',
                    standalone_html,
                    re.S,
                )
                self.assertIsNotNone(match)
                standalone_manifest = json.loads(match.group(1))
                self.assertEqual(standalone_manifest["dataset"], dataset)
                standalone_record = json.loads(
                    Path(str(standalone) + ".provenance.json").read_text(encoding="utf-8")
                )
                self.assertEqual(standalone_record["declared"]["dataset_declaration"], dataset)
                self.assertNotIn("dataset_declaration", standalone_record["verified"])
                export_identity = standalone_record["verified"]["software"]["source_revision"]
                self.assert_revision_record(export_identity, source_identity, compact=False)
                self.assert_revision_record(
                    standalone_manifest["portable_provenance"]["export_revision"],
                    export_identity,
                    compact=True,
                )
                self.assertIn("--colors-header-background:#102030", standalone_html)
                self.assertEqual((self.snapshot / "landuse.sqlite").read_bytes(), original_database)
                self.assertEqual((self.snapshot / "manifest.json").read_bytes(), original_manifest)

    def test_export_provenance_identifies_each_design_token_origin(self):
        defaults = json.loads(DEFAULT_DESIGN_TOKENS_PATH.read_text(encoding="utf-8"))
        effective_tokens = json.loads(json.dumps(defaults))
        effective_tokens["colors"]["header_background"] = "#102030"
        legacy_tokens = json.loads(json.dumps(effective_tokens))
        del legacy_tokens["colors"]["map_domain_boundary"]
        del legacy_tokens["map"]["domain_boundary_width_px"]
        del legacy_tokens["map"]["domain_boundary_halo_width_px"]
        original_token_file = self.directory / "original-custom-tokens.json"
        original_token_file.write_text(json.dumps(legacy_tokens), encoding="utf-8")
        inherited_tokens, inherited_presentation = resolve_viewer_presentation(
            {}, original_token_file
        )
        inherited_presentation["design_tokens"] = legacy_tokens
        inherited_token_sha256 = hashlib.sha256(original_token_file.read_bytes()).hexdigest()
        token_override = self.directory / "explicit-custom-tokens.json"
        token_override.write_text(json.dumps(effective_tokens), encoding="utf-8")
        override_sha256 = hashlib.sha256(token_override.read_bytes()).hexdigest()
        snapshot_manifest_path = self.snapshot / "manifest.json"
        original_manifest = json.loads(snapshot_manifest_path.read_text(encoding="utf-8"))
        default_sha256 = hashlib.sha256(DEFAULT_DESIGN_TOKENS_PATH.read_bytes()).hexdigest()

        cases = (
            ("repository_default", None, None, defaults, default_sha256),
            ("explicit_override", token_override, None, effective_tokens, override_sha256),
            (
                "snapshot_manifest",
                None,
                inherited_presentation,
                inherited_tokens,
                inherited_token_sha256,
            ),
        )
        for origin, override_path, presentation, expected_tokens, expected_sha256 in cases:
            with self.subTest(origin=origin):
                manifest = json.loads(json.dumps(original_manifest))
                if presentation is None:
                    manifest.pop("viewer_presentation", None)
                else:
                    manifest["viewer_presentation"] = presentation
                snapshot_manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                if origin == "snapshot_manifest":
                    original_token_file.unlink()

                token_args = ("--design-tokens", override_path) if override_path is not None else ()
                for deployment in ("static", "standalone"):
                    with self.subTest(deployment=deployment):
                        if deployment == "static":
                            output = self.directory / f"static-{origin}"
                            result = self.run_standard_library(
                                ROOT / ENTRY_POINTS[0],
                                "export-web",
                                "--output",
                                self.snapshot,
                                "--web-output",
                                output,
                                *token_args,
                            )
                            self.assertEqual(result.returncode, 0, result.stderr)
                            html = (output / "index.html").read_text(encoding="utf-8")
                            exported_manifest = json.loads(
                                (output / "manifest.json").read_text(encoding="utf-8")
                            )
                            provenance_path = output / "export-provenance.json"
                        else:
                            output = self.directory / f"standalone-{origin}.html"
                            result = self.run_standard_library(
                                ROOT / "export_landuse_standalone.py",
                                "--data",
                                self.snapshot,
                                "--viewer",
                                ROOT / ENTRY_POINTS[0],
                                "--html",
                                output,
                                *token_args,
                            )
                            self.assertEqual(result.returncode, 0, result.stderr)
                            html = output.read_text(encoding="utf-8")
                            manifest_match = re.search(
                                r'<script id="data-manifest" type="application/json">(.*?)</script>',
                                html,
                                re.S,
                            )
                            self.assertIsNotNone(manifest_match)
                            exported_manifest = json.loads(manifest_match.group(1))
                            provenance_path = Path(str(output) + ".provenance.json")

                        self.assertIn(
                            f"--colors-header-background:"
                            f"{expected_tokens['colors']['header_background']}",
                            html,
                        )
                        if presentation is not None:
                            expected_presentation = {
                                **presentation,
                                "design_tokens": expected_tokens,
                            }
                            self.assertEqual(
                                exported_manifest["viewer_presentation"], expected_presentation
                            )
                        else:
                            self.assertEqual(
                                exported_manifest["viewer_presentation"]["source"],
                                "explicit override" if origin == "explicit_override" else "default",
                            )
                            self.assertEqual(
                                exported_manifest["viewer_presentation"]["design_tokens"],
                                expected_tokens,
                            )
                        self.assertEqual(
                            exported_manifest["viewer_presentation"]["design_tokens_sha256"],
                            expected_sha256,
                        )
                        provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
                        verified = provenance["verified"]
                        self.assertEqual(
                            verified["presentation"]["design_tokens"]["colors"][
                                "header_background"
                            ],
                            expected_tokens["colors"]["header_background"],
                        )
                        token_origin = verified["presentation_token_origin"]
                        self.assertEqual(token_origin["source"], origin)
                        template_tokens = [
                            asset
                            for asset in verified["template_assets"]
                            if asset["role"] == "design_tokens"
                        ]
                        if origin == "snapshot_manifest":
                            self.assertEqual(token_origin["status"], "inherited")
                            self.assertEqual(token_origin["design_tokens_sha256"], expected_sha256)
                            self.assertFalse(token_origin["original_asset_reverified"])
                            self.assertEqual(
                                token_origin["effective_values"],
                                "verified.presentation.design_tokens",
                            )
                            self.assertEqual(template_tokens, [])
                        else:
                            self.assertEqual(token_origin["status"], "verified")
                            self.assertEqual(token_origin["sha256"], expected_sha256)
                            self.assertEqual(len(template_tokens), 1)
                            self.assertEqual(template_tokens[0]["sha256"], expected_sha256)

    @unittest.skipUnless(shutil.which("git"), "git is required to create an unrelated parent repo")
    def test_source_distributions_without_their_own_git_keep_deployments_portable(self):
        unavailable = {"status": "unavailable", "revision": None, "dirty": None}
        for enclosing_repository in (False, True):
            with self.subTest(enclosing_repository=enclosing_repository):
                if enclosing_repository:
                    parent = self.directory / "unrelated-repository"
                    parent.mkdir()
                    subprocess.run(["git", "init", "-q"], cwd=parent, check=True)
                    subprocess.run(
                        ["git", "config", "user.name", "Deployment Test"],
                        cwd=parent,
                        check=True,
                    )
                    subprocess.run(
                        ["git", "config", "user.email", "deployment@example.invalid"],
                        cwd=parent,
                        check=True,
                    )
                    (parent / "unrelated.txt").write_text("unrelated", encoding="utf-8")
                    subprocess.run(["git", "add", "unrelated.txt"], cwd=parent, check=True)
                    subprocess.run(
                        ["git", "commit", "-m", "Unrelated enclosing repository"],
                        cwd=parent,
                        check=True,
                        capture_output=True,
                        text=True,
                    )
                    source_root = parent / "viewer-source"
                else:
                    source_root = self.directory / "viewer-source-without-git"
                self.copy_source_distribution(source_root)
                self.assertEqual(source_revision(source_root), unavailable)
                script = source_root / ENTRY_POINTS[0]

                with running_viewer(script, self.snapshot) as base:
                    with urlopen(base + "/api/manifest", timeout=2) as response:
                        served_manifest = json.load(response)
                self.assert_revision_record(
                    served_manifest["portable_provenance"]["serving_revision"],
                    unavailable,
                    compact=True,
                )

                static = self.directory / (
                    "static-with-parent-repository"
                    if enclosing_repository
                    else "static-without-repository"
                )
                result = self.run_standard_library(
                    script,
                    "export-web",
                    "--output",
                    self.snapshot,
                    "--web-output",
                    static,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                static_manifest = json.loads((static / "manifest.json").read_text(encoding="utf-8"))
                static_provenance = json.loads(
                    (static / "export-provenance.json").read_text(encoding="utf-8")
                )
                self.assert_revision_record(
                    static_provenance["verified"]["software"]["source_revision"],
                    unavailable,
                )
                self.assert_revision_record(
                    static_manifest["portable_provenance"]["export_revision"],
                    unavailable,
                    compact=True,
                )

                standalone = self.directory / (
                    "standalone-with-parent-repository.html"
                    if enclosing_repository
                    else "standalone-without-repository.html"
                )
                result = self.run_standard_library(
                    source_root / "export_landuse_standalone.py",
                    "--data",
                    self.snapshot,
                    "--viewer",
                    script,
                    "--html",
                    standalone,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                standalone_html = standalone.read_text(encoding="utf-8")
                manifest_match = re.search(
                    r'<script id="data-manifest" type="application/json">(.*?)</script>',
                    standalone_html,
                    re.S,
                )
                self.assertIsNotNone(manifest_match)
                standalone_manifest = json.loads(manifest_match.group(1))
                standalone_provenance = json.loads(
                    Path(str(standalone) + ".provenance.json").read_text(encoding="utf-8")
                )
                self.assert_revision_record(
                    standalone_provenance["verified"]["software"]["source_revision"],
                    unavailable,
                )
                self.assert_revision_record(
                    standalone_manifest["portable_provenance"]["export_revision"],
                    unavailable,
                    compact=True,
                )

    def test_restricted_standalone_export_preserves_original_intervals_and_float32_payloads(self):
        snapshot = self.directory / "comprehensive-snapshot"
        source_manifest = make_independent_period_snapshot(snapshot)
        database_path = snapshot / "landuse.sqlite"
        manifest_path = snapshot / "manifest.json"
        original_database = database_path.read_bytes()
        original_manifest = manifest_path.read_bytes()
        output = self.directory / "bounded.html"

        result = self.run_standard_library(
            ROOT / "export_landuse_standalone.py",
            "--data",
            snapshot,
            "--viewer",
            ROOT / ENTRY_POINTS[0],
            "--html",
            output,
            "--export-start-year",
            "1991",
            "--export-end-year",
            "1992",
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        html = output.read_text(encoding="utf-8")
        embedded_manifest = json.loads(
            re.search(
                r'<script id="data-manifest" type="application/json">(.*?)</script>',
                html,
                re.S,
            ).group(1)
        )
        self.assertEqual(
            embedded_manifest["snapshot_coverage"]["source_endpoints"],
            source_manifest["dates"],
        )
        self.assertEqual(
            embedded_manifest["export_coverage"]["effective"]["chart_end_exclusive"],
            "1993-01-01",
        )
        self.assertEqual(
            (embedded_manifest["start_year"], embedded_manifest["last_year"]), (1991, 1992)
        )
        self.assertEqual(
            embedded_manifest["dates"]["ponded"],
            ["1991-10-01", "1992-10-01", "1993-10-01"],
        )
        self.assertEqual(
            embedded_manifest["dates"]["nonponded"],
            ["1991-09-01", "1992-06-30", "1992-12-15", "1993-06-01"],
        )

        with closing(sqlite3.connect(database_path)) as connection:
            for source, selected_dates in embedded_manifest["dates"].items():
                values_block = re.search(
                    rf'<script id="data-{source}-values" type="application/octet-stream">'
                    r"(.*?)</script>",
                    html,
                    re.S,
                ).group(1)
                indices_block = re.search(
                    rf'<script id="data-{source}-indices" type="application/octet-stream">'
                    r"(.*?)</script>",
                    html,
                    re.S,
                ).group(1)
                dictionary_bytes = gzip.decompress(base64.b64decode(values_block))
                vector_dictionary = struct.unpack(
                    "<" + "f" * (len(dictionary_bytes) // 4), dictionary_bytes
                )
                index_bytes = gzip.decompress(base64.b64decode(indices_block))
                indices = struct.unpack("<" + "I" * (len(index_bytes) // 4), index_bytes)
                decoded = [vector_dictionary[index] for index in indices]
                expected = []
                for endpoint in selected_dates:
                    expected.extend(
                        struct.unpack("<f", row[0])[0]
                        for row in connection.execute(
                            "SELECT vals FROM areas WHERE source=? AND effective=? ORDER BY element",
                            (source, endpoint),
                        )
                    )
                with self.subTest(source=source):
                    self.assertEqual(decoded, expected)
                    self.assertEqual(
                        len(indices),
                        len(selected_dates) * source_manifest["count"],
                    )

        self.assertEqual(database_path.read_bytes(), original_database)
        self.assertEqual(manifest_path.read_bytes(), original_manifest)

    def test_restricted_export_rejects_reversed_period_before_creating_output(self):
        output = self.directory / "invalid-period.html"

        result = self.run_standard_library(
            ROOT / "export_landuse_standalone.py",
            "--data",
            self.snapshot,
            "--viewer",
            ROOT / ENTRY_POINTS[0],
            "--html",
            output,
            "--export-start-year",
            "1992",
            "--export-end-year",
            "1991",
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn("Export start year 1992 is after end year 1991", result.stderr)
        self.assertFalse(output.exists())

    def test_keep_backup_cli_retains_verified_standalone_and_static_outputs(self):
        guarded_html = self.directory / "guarded.html"
        result = self.run_standard_library(
            ROOT / "export_landuse_standalone.py",
            "--data",
            self.snapshot,
            "--viewer",
            ROOT / ENTRY_POINTS[0],
            "--html",
            guarded_html,
            "--keep-backup",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--keep-backup requires --overwrite", result.stderr)
        self.assertFalse(guarded_html.exists())

        standalone = self.directory / "retained-viewer.html"
        sidecar = Path(str(standalone) + ".provenance.json")
        standalone.write_text("prior viewer", encoding="utf-8")
        sidecar.write_text("prior sidecar", encoding="utf-8")
        result = self.run_standard_library(
            ROOT / "export_landuse_standalone.py",
            "--data",
            self.snapshot,
            "--viewer",
            ROOT / ENTRY_POINTS[0],
            "--html",
            standalone,
            "--overwrite",
            "--keep-backup",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        retained_files = [
            Path(line.removeprefix("Previous viewer artifact retained at: "))
            for line in result.stdout.splitlines()
            if line.startswith("Previous viewer artifact retained at: ")
        ]
        self.assertEqual(len(retained_files), 2)
        self.assertEqual(
            {path.read_text(encoding="utf-8") for path in retained_files},
            {"prior viewer", "prior sidecar"},
        )

        static = self.directory / "retained-static"
        guarded_static = self.directory / "guarded-static"
        result = self.run_standard_library(
            ROOT / ENTRY_POINTS[0],
            "export-web",
            "--output",
            self.snapshot,
            "--web-output",
            guarded_static,
            "--keep-backup",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--keep-backup requires --overwrite", result.stderr)
        self.assertFalse(guarded_static.exists())

        result = self.run_standard_library(
            ROOT / ENTRY_POINTS[0],
            "export-web",
            "--output",
            self.snapshot,
            "--web-output",
            static,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        old_index = (static / "index.html").read_bytes()
        result = self.run_standard_library(
            ROOT / ENTRY_POINTS[0],
            "export-web",
            "--output",
            self.snapshot,
            "--web-output",
            static,
            "--overwrite",
            "--keep-backup",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        retained_sites = [
            Path(line.removeprefix("Previous static site retained at: "))
            for line in result.stdout.splitlines()
            if line.startswith("Previous static site retained at: ")
        ]
        self.assertEqual(len(retained_sites), 1)
        self.assertEqual((retained_sites[0] / "index.html").read_bytes(), old_index)

    def test_static_export_readme_uses_portable_server_instructions(self):
        for script, imagery in (
            (ENTRY_POINTS[0], "current"),
            (ENTRY_POINTS[1], "historical-naip"),
        ):
            with self.subTest(imagery=imagery):
                static = self.directory / f"static-readme-{imagery}"
                result = self.run_standard_library(
                    ROOT / script,
                    "export-web",
                    "--output",
                    self.snapshot,
                    "--web-output",
                    static,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                site_readme = (static / "README.txt").read_text(encoding="utf-8")
                self.assertNotIn(str(static.resolve()), site_readme)
                self.assertIn("in the exported website directory", site_readme)
                self.assertIn("python -m http.server 8000", site_readme)
                self.assertIn("http://localhost:8000/", site_readme)


if __name__ == "__main__":
    unittest.main()
