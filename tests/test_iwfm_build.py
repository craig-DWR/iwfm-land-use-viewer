import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import test_iwfm_input_adapter as fixtures
from iwfm_build import AdapterBuild, store_source
from landuse_viewer_backend import geometry


class GeometryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        self.nodes = directory / "nodes.dat"
        self.elements = directory / "elements.dat"

    def read_triangle(self, coordinates, order="1 2 3"):
        self.nodes.write_text(f"3\n3.2808\n{coordinates}", encoding="utf-8")
        self.elements.write_text(f"1\n1\n7 {order} 0 1\n", encoding="utf-8")
        return geometry(self.nodes, self.elements)

    def test_triangle_area_in_native_square_metres_for_either_winding(self):
        for order in ("1 2 3", "1 3 2"):
            with self.subTest(order=order):
                [(element, region, area, _)] = self.read_triangle("1 0 0\n2 10 0\n3 0 8\n", order)
                self.assertEqual((element, region, area), (7, 1, 40.0))

    def test_rejects_nonfinite_coordinates_with_node_identity(self):
        for x, y in (("NaN", "0"), ("0", "inf"), ("-inf", "8")):
            with self.subTest(x=x, y=y):
                with self.assertRaisesRegex(ValueError, r"nodes\.dat: node 2.*nonfinite"):
                    self.read_triangle(f"1 0 0\n2 {x} {y}\n3 0 8\n")

    def test_rejects_zero_and_overflowed_area_with_element_identity(self):
        for coordinates, area in (
            ("1 0 0\n2 10 0\n3 20 0\n", r"0\.0"),
            ("1 0 0\n2 1e308 0\n3 0 1e308\n", "inf"),
        ):
            with self.subTest(area=area):
                with self.assertRaisesRegex(
                    ValueError, rf"elements\.dat: element 7.*finite, positive.*computed {area}"
                ):
                    self.read_triangle(coordinates)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.AdapterTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.connection = sqlite3.connect(":memory:")
        self.addCleanup(self.connection.close)
        self.connection.execute(
            "CREATE TABLE areas(source TEXT,effective TEXT,element INTEGER,vals BLOB)"
        )

    def test_normalized_values_are_reordered_by_alias_and_stored_float32(self):
        source = self.fixture.adapter().read_source("nonponded")
        dates = store_source(self.connection, source, ["GR", "AL", "OR"], "2019-01-01")
        self.assertEqual(dates, ["2019-10-01", "2020-10-01"])
        blob = self.connection.execute(
            "SELECT vals FROM areas WHERE element=1 AND effective='2019-10-01'"
        ).fetchone()[0]
        self.assertEqual(struct.unpack("<fff", blob), (22, 33, 11))

    def test_retention_keeps_separate_source_dates(self):
        urban = self.fixture.adapter().read_source("urban")
        store_source(self.connection, urban, ["U"], "2020-01-01")
        self.assertEqual(
            self.connection.execute("SELECT DISTINCT effective FROM areas").fetchall(),
            [("2020-04-01",)],
        )

    def test_alias_mismatch_does_not_fall_back(self):
        source = self.fixture.adapter().read_source("nonponded")
        with self.assertRaisesRegex(ValueError, "do not match C2VSimFG aliases"):
            store_source(self.connection, source, ["OR", "GR"], "2019-01-01")
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM areas").fetchone()[0], 0)

    def test_missing_coverage_metadata_is_actionable(self):
        with self.assertRaisesRegex(ValueError, "Supply --simulation-main or --coverage-start"):
            AdapterBuild(
                SimpleNamespace(
                    rootzone_main=str(self.fixture.root),
                    preprocessor_main="fixture.in",
                    coverage_start=None,
                    simulation_main=None,
                )
            )

    def test_both_default_commands_work_without_adapter_dependencies(self):
        root = Path(__file__).resolve().parents[1]
        for script in [
            "c2vsim_landuse_explorer_expanded.py",
            "c2vsim_landuse_explorer_naip.py",
        ]:
            result = subprocess.run(
                [sys.executable, "-S", "-B", str(root / script), "build", "--help"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("--reader", result.stdout)
            self.assertIn("default: iwfm-io", result.stdout)

    def test_legacy_build_commands_are_actionable_without_creating_output(self):
        root = Path(__file__).resolve().parents[1]
        for script in [
            "c2vsim_landuse_explorer_expanded.py",
            "c2vsim_landuse_explorer_naip.py",
        ]:
            with self.subTest(script=script):
                output = self.fixture.directory / f"{script}-legacy-output"
                result = subprocess.run(
                    [
                        sys.executable,
                        "-S",
                        "-B",
                        str(root / script),
                        "build",
                        "--input",
                        str(self.fixture.directory),
                        "--output",
                        str(output),
                        "--reader",
                        "legacy",
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("legacy input reader has been retired", result.stderr)
                self.assertIn("build_viewer.py --config project.json", result.stderr)
                self.assertIn("5181b70cf42110ca129fd9eb235d3f9ba38eb3fa", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(output.exists())

    def test_legacy_style_build_without_main_files_gets_migration_guidance(self):
        root = Path(__file__).resolve().parents[1]
        output = self.fixture.directory / "missing-main-output"
        result = subprocess.run(
            [
                sys.executable,
                "-S",
                "-B",
                str(root / "c2vsim_landuse_explorer_expanded.py"),
                "build",
                "--input",
                str(self.fixture.directory),
                "--output",
                str(output),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--rootzone-main and --preprocessor-main", result.stderr)
        self.assertIn("build_viewer.py --config project.json", result.stderr)
        self.assertIn("5181b70cf42110ca129fd9eb235d3f9ba38eb3fa", result.stderr)
        self.assertFalse(output.exists())

    def test_incomplete_adapter_command_reports_missing_arguments_before_import(self):
        root = Path(__file__).resolve().parents[1]
        cases = [
            ([], "--rootzone-main and --preprocessor-main"),
            (["--rootzone-main", str(self.fixture.root)], "--preprocessor-main"),
            (
                [
                    "--rootzone-main",
                    str(self.fixture.root),
                    "--preprocessor-main",
                    str(self.fixture.directory / "fixture.in"),
                ],
                "--simulation-main or --coverage-start",
            ),
        ]
        for index, (arguments, expected) in enumerate(cases):
            with self.subTest(expected=expected):
                output = self.fixture.directory / f"incomplete-adapter-{index}"
                result = subprocess.run(
                    [
                        sys.executable,
                        "-S",
                        "-B",
                        str(root / "c2vsim_landuse_explorer_expanded.py"),
                        "build",
                        "--reader",
                        "iwfm-io",
                        "--input",
                        str(self.fixture.directory),
                        "--output",
                        str(output),
                        *arguments,
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn(expected, result.stderr)
                self.assertNotIn("No module named", result.stderr)
                self.assertFalse(output.exists())

    def test_adapter_dependency_failure_is_clear_before_output_creation(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [
                sys.executable,
                "-S",
                "-B",
                str(root / "c2vsim_landuse_explorer_expanded.py"),
                "build",
                "--reader",
                "iwfm-io",
                "--input",
                str(self.fixture.directory),
                "--output",
                str(self.fixture.directory / "unavailable"),
                "--rootzone-main",
                str(self.fixture.root),
                "--preprocessor-main",
                str(self.fixture.directory / "fixture.in"),
                "--coverage-start",
                "2018-10-01",
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requirements-adapter.txt", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse((self.fixture.directory / "unavailable").exists())

    def test_staggered_coverage_does_not_extend_annual_maps(self):
        import c2vsim_landuse_explorer_expanded as viewer

        manifest = {
            "start_year": 2000,
            "dates": {
                "ponded": ["2024-10-01", "2025-04-01"],
                "urban": ["2024-10-01"],
                "native": ["2024-10-01"],
                "nonponded": ["2024-10-01"],
            },
        }
        viewer.reconcile_dates(manifest)
        self.assertEqual(manifest["last_year"], 2024)
        self.assertEqual(
            viewer.period_end_for_day(manifest["dates"]["ponded"], "2024-10-01"),
            "2025-04-01",
        )
        for name in ["urban", "native", "nonponded"]:
            self.assertIsNone(viewer.period_end_for_day(manifest["dates"][name], "2024-10-01"))

    def test_verified_bdt_and_explicit_coverage_start(self):
        directory = self.fixture.directory
        self.fixture.root.write_text(
            self.fixture.root.read_text().replace(
                "urban.dat / URBFL",
                "urban.dat / URBFL\nponded.dat / PFL\nnative.dat / NVRVFL",
            ),
            encoding="utf-8",
        )
        (directory / "elements.dat").write_text(
            "2\n1\nRegion / RNAME1\n1 1 2 3 0 1\n2 1 3 4 0 1\n", encoding="utf-8"
        )
        pp = directory / "pp.in"
        pp.write_text(
            "Fixture\n / 1: BINARY\nelements.dat / 2: ELEMENT\nnodes.dat / 3: NODE\n"
            " / 4: STRATA\n / 5: STREAM\n / 6: LAKE\n0\n0\n1\nFEET\n0.000022957\nACRES\n",
            encoding="utf-8",
        )
        simulation = directory / "simulation.in"
        simulation.write_text(
            "Fixture\nroot.dat / 5: ROOTZONE\n09/30/2018_24:00 / BDT\n"
            "09/30/2020_24:00 / EDT\n1MON / UNITT\n0 / KOPTDV\n",
            encoding="utf-8",
        )
        args = SimpleNamespace(
            rootzone_main=str(self.fixture.root),
            preprocessor_main=str(pp),
            simulation_main=str(simulation),
            coverage_start=None,
            start_year=2019,
        )
        prepared = AdapterBuild(args)
        self.assertEqual(prepared.adapter.coverage_start, datetime(2018, 10, 1))
        self.assertIn("BDT=09/30/2018_24:00", prepared.metadata["coverage_start_evidence"])
        args.simulation_main = None
        args.coverage_start = "2018-10-01"
        self.assertEqual(
            AdapterBuild(args).metadata["coverage_start_evidence"],
            "explicit --coverage-start",
        )


if __name__ == "__main__":
    unittest.main()
