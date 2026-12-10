import base64
import gzip
import json
import re
import socket
import sqlite3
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
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen(
        [
            sys.executable,
            "-S",
            "-B",
            str(ROOT / script),
            "serve",
            "--output",
            str(snapshot),
            "--port",
            str(port),
            *map(str, extra_args),
        ],
        cwd=ROOT,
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
                self.assertEqual(static_manifest["start_year"], 1990)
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
                self.assertIn("--colors-header-background:#102030", standalone_html)
                self.assertEqual((self.snapshot / "landuse.sqlite").read_bytes(), original_database)
                self.assertEqual((self.snapshot / "manifest.json").read_bytes(), original_manifest)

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
