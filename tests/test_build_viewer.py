import hashlib
import json
import tempfile
import unittest
import re
import sqlite3
import struct
import subprocess
import sys
from contextlib import closing
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from build_viewer import ProjectError, load_project
from synthetic_inputs import create_adapter_inputs, create_two_element_mesh
from viewer_publication import inventory_files


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        for name in ["root.dat", "pp.in", "simulation.in", "presentation.json"]:
            (self.directory / name).write_text("{}", encoding="utf-8")
        self.path = self.directory / "project.json"
        self.config = {
            "version": 1,
            "reader": "iwfm-io",
            "inputs": {
                "rootzone_main": "root.dat",
                "preprocessor_main": "pp.in",
                "simulation_main": "simulation.in",
            },
            "presentation_config": "presentation.json",
            "map": {"start_year": 2000},
            "coordinates": {
                "datum": "NAD83",
                "projection": "UTM",
                "hemisphere": "north",
                "zone": 10,
                "units": "metres",
            },
            "units": {"model_area": "square_feet"},
            "imagery": "current",
            "output_html": "output/viewer.html",
        }

    def load(self):
        self.path.write_text(json.dumps(self.config), encoding="utf-8")
        return load_project(self.path)

    def test_relative_paths_are_relative_to_json(self):
        project = self.load()
        self.assertEqual(project.rootzone_main, self.directory / "root.dat")
        self.assertEqual(project.presentation_config, self.directory / "presentation.json")
        self.assertEqual(project.output_html, self.directory / "output/viewer.html")
        self.assertIsNone(project.export_start_year)
        self.assertIsNone(project.export_end_year)

    def test_standalone_export_period_is_optional_in_project_formats_one_and_two(self):
        for schema_version in (1, 2):
            with self.subTest(schema_version=schema_version):
                self.config["version"] = schema_version
                if schema_version == 2:
                    self.config["dataset_config"] = "dataset.json"
                    (self.directory / "dataset.json").write_text(
                        json.dumps(
                            {
                                "version": 1,
                                "model": "Synthetic IWFM",
                                "dataset_id": "fixture",
                                "version_label": "test",
                                "status": "development",
                            }
                        ),
                        encoding="utf-8",
                    )
                self.config["standalone_export_period"] = {
                    "start_year": 2015,
                    "end_year": 2024,
                }
                project = self.load()
                self.assertEqual((project.export_start_year, project.export_end_year), (2015, 2024))

    def test_standalone_export_period_rejects_unknown_invalid_and_map_conflicting_fields(self):
        invalid_periods = (
            (None, "standalone_export_period: expected an object"),
            ({}, "provide start_year"),
            ({"start_year": None, "end_year": 2023}, "start_year: expected an integer"),
            ({"start_year": 2015, "end_year": None}, "end_year: expected an integer"),
            ({"start_year": True}, "start_year: expected an integer"),
            ({"end_year": 2024.0}, "end_year: expected an integer"),
            ({"start_year": 2015, "unexpected": 2024}, "unsupported fields"),
            ({"start_year": 2025, "end_year": 2024}, "must not be after end_year"),
            ({"start_year": 1999}, "must be at least map.start_year"),
            ({"end_year": 1999}, "must include map.start_year"),
        )
        for period, message in invalid_periods:
            with self.subTest(period=period):
                self.config["standalone_export_period"] = period
                with self.assertRaisesRegex(ProjectError, message):
                    self.load()

    def test_snapshot_overwrite_is_an_independent_strict_authorization(self):
        self.config["snapshot_overwrite"] = "true"
        with self.assertRaisesRegex(ProjectError, "snapshot_overwrite: expected true or false"):
            self.load()
        self.config["snapshot_overwrite"] = True
        snapshot = self.directory / "retained"
        snapshot.mkdir()
        (snapshot / "older snapshot").write_text("preserve until staged build", encoding="utf-8")
        self.config["snapshot_directory"] = "retained"
        self.assertTrue(self.load().snapshot_overwrite)

    def test_backup_retention_requires_each_artifact_overwrite_authorization(self):
        self.config["keep_backup"] = True
        with self.assertRaisesRegex(ProjectError, "keep_backup: requires overwrite=true"):
            self.load()
        self.config["overwrite"] = True
        self.config["snapshot_keep_backup"] = True
        with self.assertRaisesRegex(
            ProjectError, "snapshot_keep_backup: requires snapshot_overwrite=true"
        ):
            self.load()
        self.config["snapshot_overwrite"] = True
        with self.assertRaisesRegex(
            ProjectError, "snapshot_keep_backup: requires snapshot_directory"
        ):
            self.load()
        self.config["snapshot_directory"] = "retained"
        project = self.load()
        self.assertTrue(project.keep_backup)
        self.assertTrue(project.snapshot_keep_backup)

    def test_project_format_two_resolves_model_inputs_and_dataset_declaration(self):
        model = self.directory / "model"
        model.mkdir()
        for name in ("root.dat", "pp.in", "simulation.in"):
            (model / name).write_text("{}", encoding="utf-8")
        dataset = {
            "version": 1,
            "model": "Synthetic IWFM",
            "dataset_id": "fixture",
            "version_label": "test",
            "status": "development",
        }
        (self.directory / "dataset.json").write_text(json.dumps(dataset), encoding="utf-8")
        self.config.update(
            {
                "version": 2,
                "inputs": {
                    "model_directory": "model",
                    "rootzone_main": "root.dat",
                    "preprocessor_main": "pp.in",
                    "simulation_main": "simulation.in",
                },
                "dataset_config": "dataset.json",
            }
        )

        project = self.load()

        self.assertEqual(project.schema_version, 2)
        self.assertEqual(project.model_directory, model)
        self.assertEqual(project.rootzone_main, model / "root.dat")
        self.assertEqual(project.preprocessor_main, model / "pp.in")
        self.assertEqual(project.dataset, dataset)

    def test_missing_input_identifies_setting_and_path(self):
        self.config["inputs"]["rootzone_main"] = "missing.dat"
        with self.assertRaisesRegex(ProjectError, r"inputs.rootzone_main.*missing.dat"):
            self.load()

    def test_existing_html_is_not_overwritten(self):
        output = self.directory / "viewer.html"
        output.write_text("keep me", encoding="utf-8")
        self.config["output_html"] = "viewer.html"
        with self.assertRaisesRegex(ProjectError, "already exists.*viewer.html"):
            self.load()
        self.assertEqual(output.read_text(), "keep me")
        self.config["overwrite"] = True
        self.assertTrue(self.load().overwrite)

    def test_project_preflight_protects_indirect_geometry_and_source_inputs(self):
        from build_viewer import preflight

        original_config = json.loads(json.dumps(self.config))
        for role in ("node", "element", "component", "acreage"):
            with self.subTest(role=role), tempfile.TemporaryDirectory() as temporary:
                self.directory = Path(temporary).resolve()
                self.path = self.directory / "project.json"
                self.config = json.loads(json.dumps(original_config))
                self.prepare_deck()
                target = self.directory / "viewer.html"
                if role in ("node", "element"):
                    source = self.directory / f"{role}s.dat"
                    source.replace(target)
                    preprocessor = self.directory / "pp.in"
                    preprocessor.write_text(
                        preprocessor.read_text(encoding="utf-8").replace(source.name, target.name),
                        encoding="utf-8",
                    )
                elif role == "component":
                    source = self.directory / "nonponded.dat"
                    source.replace(target)
                    rootzone = self.directory / "root.dat"
                    rootzone.write_text(
                        rootzone.read_text(encoding="utf-8").replace(source.name, target.name),
                        encoding="utf-8",
                    )
                else:
                    source = self.directory / "nonponded_area.dat"
                    source.replace(target)
                    component = self.directory / "nonponded.dat"
                    component.write_text(
                        component.read_text(encoding="utf-8").replace(source.name, target.name),
                        encoding="utf-8",
                    )
                sentinel = target.read_bytes()
                self.config.update(output_html=target.name, overwrite=True)
                project = self.load()

                with self.assertRaisesRegex(ProjectError, "aliases or overlaps protected path"):
                    preflight(project)

                self.assertEqual(target.read_bytes(), sentinel)

    def test_zone_definition_hardlink_cannot_be_overwritten_as_html(self):
        self.prepare_deck()
        zone = self.directory / "ZoneDef_fixture.dat"
        zone.write_text("1 / ZEXTENT\n1 Fixture zone\n1 1\n2 1\n", encoding="utf-8")
        output = self.directory / "viewer.html"
        try:
            output.hardlink_to(zone)
        except OSError as error:
            self.skipTest(f"hard links are unavailable on this filesystem: {error}")
        sentinel = output.read_bytes()
        self.config["inputs"]["zone_definition"] = zone.name
        self.config.update(output_html=output.name, overwrite=True)

        with self.assertRaisesRegex(ProjectError, "aliases or overlaps protected path"):
            self.load()

        self.assertEqual(zone.read_bytes(), sentinel)
        self.assertEqual(output.read_bytes(), sentinel)

    def test_unsupported_coordinate_settings_are_explicit(self):
        self.config["coordinates"]["units"] = "feet"
        with self.assertRaisesRegex(ProjectError, "coordinates.units.*metres"):
            self.load()

    def test_nonempty_snapshot_directory_is_protected(self):
        self.config["snapshot_directory"] = "."
        with self.assertRaisesRegex(ProjectError, "snapshot_directory.*new or empty"):
            self.load()

    def test_snapshot_index_cannot_be_the_final_html(self):
        self.config["snapshot_directory"] = "retained"
        self.config["output_html"] = "retained/index.html"
        with self.assertRaisesRegex(ProjectError, "conflicts with snapshot_directory"):
            self.load()

    def test_snapshot_cannot_alias_the_html_provenance_sidecar(self):
        self.config["snapshot_directory"] = "output/viewer.html.provenance.json"
        with self.assertRaisesRegex(ProjectError, "conflicts with snapshot_directory"):
            self.load()

    def test_unsupported_reader_does_not_fall_back(self):
        self.config["reader"] = "other"
        with self.assertRaisesRegex(ProjectError, "reader.*iwfm-io"):
            self.load()

    def prepare_deck(self):
        create_adapter_inputs(self.directory)
        create_two_element_mesh(self.directory)
        presentation = {
            "version": 1,
            "model_title": "Fixture land use",
            "categories": {},
            "groups": [],
            "initial_map_category": "nonponded:OR",
        }
        (self.directory / "presentation.json").write_text(
            json.dumps(presentation), encoding="utf-8"
        )
        self.config["inputs"].pop("simulation_main")
        self.config["coverage_start"] = "2018-10-01"
        self.config["map"]["start_year"] = 2019

    def test_both_imagery_builders_share_adapter_snapshot_storage(self):
        self.prepare_deck()
        for name in ("nonponded_area.dat", "urban_area.dat"):
            area_file = self.directory / name
            historical = (
                area_file.read_text(encoding="utf-8")
                .replace("09/30/2019", "09/30/1979")
                .replace("09/30/2020", "09/30/1980")
                .replace("03/31/2019", "09/30/1979")
                .replace("03/31/2020", "09/30/1980")
            )
            area_file.write_text(historical, encoding="utf-8")
        self.config["coverage_start"] = "1978-10-01"
        self.config["map"]["start_year"] = 1980
        project = self.load()
        inputs = self.directory / "zone-inputs"
        inputs.mkdir()
        (inputs / "ZoneDef_fixture.dat").write_text(
            "1 / ZEXTENT\n1 Fixture zone\n1 1\n2 1\n", encoding="utf-8"
        )
        root = Path(__file__).resolve().parents[1]
        snapshots = []
        for script, reader_args in (
            ("c2vsim_landuse_explorer_expanded.py", []),
            ("c2vsim_landuse_explorer_naip.py", ["--reader", "iwfm-io"]),
        ):
            with self.subTest(script=script, reader_args=reader_args):
                output = self.directory / Path(script).stem
                result = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(root / script),
                        "build",
                        *reader_args,
                        "--input",
                        str(inputs),
                        "--output",
                        str(output),
                        "--start-year",
                        str(project.start_year),
                        "--utm-zone",
                        str(project.utm_zone),
                        "--rootzone-main",
                        str(project.rootzone_main),
                        "--preprocessor-main",
                        str(project.preprocessor_main),
                        "--coverage-start",
                        project.coverage_start,
                        "--model-config",
                        str(project.presentation_config),
                    ],
                    cwd=self.directory,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            snapshots.append(output)

        if any(not (output / "manifest.json").is_file() for output in snapshots):
            self.fail("Both direct builds must produce snapshot manifests")
        current, historical = snapshots
        manifest = json.loads((current / "manifest.json").read_text(encoding="utf-8"))
        for snapshot in snapshots:
            provenance = json.loads(
                (snapshot / "snapshot-provenance.json").read_text(encoding="utf-8")
            )
            self.assertEqual(provenance["schema_version"], 1)
            self.assertEqual(provenance["record_type"], "snapshot-build")
            self.assertEqual(
                provenance["verified"]["artifacts"]["landuse.sqlite"]["sha256"],
                hashlib.sha256((snapshot / "landuse.sqlite").read_bytes()).hexdigest(),
            )
            serialized = json.dumps(provenance)
            self.assertNotIn(str(self.directory), serialized)
            self.assertNotIn("C:\\Users\\", serialized)
            self.assertEqual(provenance["verified"]["source_revision"]["status"], "available")
            self.assertEqual(
                json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))[
                    "portable_provenance"
                ]["snapshot_build_provenance"],
                "available",
            )
        self.assertEqual(
            manifest, json.loads((historical / "manifest.json").read_text(encoding="utf-8"))
        )
        self.assertEqual(manifest["input_reader"]["name"], "iwfm-io")
        self.assertEqual(manifest["input_reader"]["version"], version("iwfm-io"))
        self.assertEqual(manifest["start_year"], 1980)
        self.assertEqual(manifest["dates"]["urban"], ["1979-10-01", "1980-10-01"])
        with (
            closing(sqlite3.connect(current / "landuse.sqlite")) as actual,
            closing(sqlite3.connect(historical / "landuse.sqlite")) as other,
        ):
            for table in ("elements", "areas", "region_areas", "subbasin_areas"):
                with self.subTest(table=table):
                    self.assertEqual(
                        actual.execute(f"SELECT * FROM {table} ORDER BY 1, 2, 3").fetchall(),
                        other.execute(f"SELECT * FROM {table} ORDER BY 1, 2, 3").fetchall(),
                    )
            self.assertEqual(
                actual.execute(
                    "SELECT effective, COUNT(*) FROM areas WHERE source='urban' "
                    "GROUP BY effective ORDER BY effective"
                ).fetchall(),
                [("1979-10-01", 2), ("1980-10-01", 2)],
            )
            (element_values,) = actual.execute(
                "SELECT vals FROM areas WHERE source='nonponded' AND effective='1979-10-01' "
                "AND element=1"
            ).fetchone()
            self.assertEqual(struct.unpack("<fff", element_values), (11.0, 22.0, 33.0))
            for table in ("region_areas", "subbasin_areas"):
                with self.subTest(table=table):
                    (totals,) = actual.execute(
                        f"SELECT vals FROM {table} WHERE source='nonponded' AND effective='1979-10-01'"
                    ).fetchone()
                    self.assertEqual(struct.unpack("<ddd", totals), (55.0, 77.0, 99.0))

    def test_snapshot_stage_failures_preserve_previous_complete_snapshot(self):
        import landuse_viewer_backend

        self.prepare_deck()
        project = self.load()
        input_directory = self.directory / "zone-inputs"
        input_directory.mkdir()
        snapshot = self.directory / "retained-snapshot"
        args = SimpleNamespace(
            reader="iwfm-io",
            input=str(input_directory),
            output=str(snapshot),
            start_year=project.start_year,
            utm_zone=project.utm_zone,
            rootzone_main=str(project.rootzone_main),
            preprocessor_main=str(project.preprocessor_main),
            simulation_main=None,
            coverage_start=project.coverage_start,
            model_config=str(project.presentation_config),
            model_directory=None,
            dataset_config=None,
            design_tokens=None,
            project_schema_version=project.schema_version,
            project_config=str(project.config_path),
            overwrite=False,
        )
        landuse_viewer_backend.build(args, imagery=project.imagery)
        expected = inventory_files(snapshot)
        failure_points = (
            ("initialize_snapshot_database", "database construction"),
            ("build_manifest", "manifest generation"),
            ("build_snapshot_provenance", "provenance generation"),
        )
        for operation, description in failure_points:
            with self.subTest(operation=operation):
                args.overwrite = True
                with patch(
                    f"landuse_viewer_backend.{operation}",
                    side_effect=ValueError(f"injected {description} failure"),
                ):
                    with self.assertRaisesRegex(ValueError, f"injected {description} failure"):
                        landuse_viewer_backend.build(args, imagery=project.imagery)
                self.assertEqual(inventory_files(snapshot), expected)
                self.assertFalse(list(self.directory.glob(".iwfm-snapshot-stage-*")))

        original_validate = landuse_viewer_backend._validate_snapshot_directory
        calls = 0

        def fail_final_validation(directory, *, require_provenance=True):
            nonlocal calls
            calls += 1
            if calls == 4:
                raise ValueError("injected final staged validation failure")
            return original_validate(directory, require_provenance=require_provenance)

        with patch(
            "landuse_viewer_backend._validate_snapshot_directory",
            side_effect=fail_final_validation,
        ):
            with self.assertRaisesRegex(RuntimeError, "final staged validation failure"):
                landuse_viewer_backend.build(args, imagery=project.imagery)
        self.assertEqual(inventory_files(snapshot), expected)
        self.assertFalse(list(self.directory.glob(".iwfm-snapshot-stage-*")))

    def test_low_level_snapshot_destination_cannot_overlap_model_inputs(self):
        import landuse_viewer_backend

        self.prepare_deck()
        sentinels = {path: path.read_bytes() for path in self.directory.iterdir() if path.is_file()}
        args = SimpleNamespace(
            reader="iwfm-io",
            input=str(self.directory),
            output=str(self.directory),
            start_year=2019,
            utm_zone=10,
            rootzone_main=str(self.directory / "root.dat"),
            preprocessor_main=str(self.directory / "pp.in"),
            simulation_main=None,
            coverage_start="2018-10-01",
            model_config=str(self.directory / "presentation.json"),
            model_directory=None,
            dataset_config=None,
            design_tokens=None,
            project_schema_version=None,
            project_config=None,
            overwrite=True,
        )

        with self.assertRaisesRegex(ValueError, "aliases or overlaps protected path"):
            landuse_viewer_backend.build(args, imagery="current")

        for path, sentinel in sentinels.items():
            self.assertEqual(path.read_bytes(), sentinel)

    def test_retained_snapshot_remains_valid_when_viewer_export_fails(self):
        from build_viewer import build_project
        import landuse_viewer_backend

        self.prepare_deck()
        self.config["snapshot_directory"] = "retained-snapshot"
        project = self.load()
        actual_run = subprocess.run

        def fail_only_export(command, *args, **kwargs):
            if any("export_landuse_standalone.py" in str(part) for part in command):
                raise subprocess.CalledProcessError(1, command)
            return actual_run(command, *args, **kwargs)

        with patch("build_viewer.subprocess.run", side_effect=fail_only_export):
            with self.assertRaisesRegex(ProjectError, "snapshot remains at"):
                build_project(project)

        snapshot = project.snapshot_directory
        landuse_viewer_backend._validate_snapshot_directory(snapshot)
        self.assertTrue((snapshot / "snapshot-provenance.json").is_file())
        self.assertFalse(project.output_html.exists())
        self.assertFalse(
            project.output_html.with_name(project.output_html.name + ".provenance.json").exists()
        )

    def test_preflight_rejects_names_for_zones_not_in_definition(self):
        from build_viewer import preflight

        self.prepare_deck()
        (self.directory / "ZoneDef_fixture.dat").write_text(
            "1 / ZEXTENT\n1 Colusa County\n1 1\n2 1\n", encoding="utf-8"
        )
        self.config["inputs"]["zone_definition"] = "ZoneDef_fixture.dat"
        presentation_path = self.directory / "presentation.json"
        presentation = json.loads(presentation_path.read_text(encoding="utf-8"))
        presentation["zones"] = {
            "singular": "County",
            "plural": "Counties",
            "names": {"2": "Glenn County"},
        }
        presentation_path.write_text(json.dumps(presentation), encoding="utf-8")
        project = self.load()
        with self.assertRaisesRegex(
            ProjectError, r"presentation_config:.*zones.names contains IDs.*2"
        ):
            preflight(project)
        self.assertFalse(project.output_html.exists())

    def test_one_command_from_another_working_directory(self):
        self.prepare_deck()
        self.config["standalone_export_period"] = {"start_year": 2019, "end_year": 2019}
        project = self.load()
        command = Path(__file__).resolve().parents[1] / "build_viewer.py"
        with tempfile.TemporaryDirectory() as working:
            result = subprocess.run(
                [sys.executable, "-B", str(command), "--config", str(self.path)],
                cwd=working,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(project.output_html), result.stdout)
        self.assertIn("Intermediate snapshot removed", result.stdout)
        html = project.output_html.read_text(encoding="utf-8")
        payload = re.search(
            r'<script id="data-manifest" type="application/json">(.*?)</script>',
            html,
            re.S,
        ).group(1)
        manifest = json.loads(payload)
        self.assertEqual(manifest["model_configuration"]["model_title"], "Fixture land use")
        self.assertEqual(
            manifest["codes"]["nonponded"],
            ["nonponded:OR", "nonponded:GR", "nonponded:AL"],
        )
        self.assertEqual((manifest["start_year"], manifest["last_year"]), (2019, 2019))
        provenance = manifest["portable_provenance"]
        self.assertEqual(
            manifest["viewer_software"]["build_revision"],
            provenance["build_revision"]["revision"],
        )
        self.assertEqual(provenance["build_revision"]["status"], "available")
        self.assertEqual(provenance["export_revision"]["status"], "available")
        self.assertIn(
            provenance["build_revision"]["dirty"],
            (True, False),
        )
        self.assertEqual(
            manifest["export_coverage"]["effective"]["chart_end_exclusive"],
            "2020-01-01",
        )
        self.assertFalse(list(project.output_html.parent.glob(".iwfm-viewer-export-*")))

    def test_version_two_project_builds_with_declared_dataset_and_token_override(self):
        import shutil

        from build_viewer import build_project

        self.prepare_deck()
        model = self.directory / "model"
        model.mkdir()
        for path in self.directory.iterdir():
            if path.is_file() and path.name not in {"project.json", "presentation.json"}:
                shutil.copy2(path, model / path.name)
        dataset = {
            "version": 1,
            "model": "Synthetic IWFM",
            "dataset_id": "fixture",
            "version_label": "test",
            "status": "development",
        }
        (self.directory / "dataset.json").write_text(json.dumps(dataset), encoding="utf-8")
        tokens = json.loads(
            (
                Path(__file__).resolve().parents[1] / "viewer_assets" / "design_tokens.json"
            ).read_text(encoding="utf-8")
        )
        tokens["colors"]["header_background"] = "#102030"
        (self.directory / "tokens.json").write_text(json.dumps(tokens), encoding="utf-8")
        self.config.update(
            {
                "version": 2,
                "inputs": {
                    "model_directory": "model",
                    "rootzone_main": "root.dat",
                    "preprocessor_main": "pp.in",
                },
                "dataset_config": "dataset.json",
                "design_tokens": "tokens.json",
                "snapshot_directory": "retained",
            }
        )
        project = self.load()

        build_project(project)

        manifest = json.loads(
            (project.snapshot_directory / "manifest.json").read_text(encoding="utf-8")
        )
        html = project.output_html.read_text(encoding="utf-8")
        embedded_manifest = json.loads(
            re.search(
                r'<script id="data-manifest" type="application/json">(.*?)</script>',
                html,
                re.S,
            ).group(1)
        )
        self.assertEqual(manifest["project_schema_version"], 2)
        self.assertEqual(manifest["dataset"], dataset)
        self.assertEqual(
            manifest["viewer_presentation"]["design_tokens"]["colors"]["header_background"],
            "#102030",
        )
        self.assertEqual(embedded_manifest["dataset"], dataset)
        self.assertIn("--colors-header-background:#102030", html)

    def test_one_command_preflight_rejects_duplicate_nonponded_crop_code(self):
        self.prepare_deck()
        component = self.directory / "nonponded.dat"
        component.write_text(
            component.read_text(encoding="utf-8").replace("GR / CCODE[2]", "OR / CCODE[2]"),
            encoding="utf-8",
        )
        project = self.load()
        command = Path(__file__).resolve().parents[1] / "build_viewer.py"
        result = subprocess.run(
            [sys.executable, "-B", str(command), "--config", str(self.path)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn(
            f"build_viewer: nonponded crop input: {component}: duplicate category codes 'OR' "
            "at CCODE[1] and CCODE[2]; use unique codes (case-insensitive)",
            result.stderr,
        )
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(project.output_html.exists())

    def test_requested_snapshot_is_retained(self):
        from build_viewer import build_project

        self.prepare_deck()
        self.config["snapshot_directory"] = "retained"
        project = self.load()
        build_project(project)
        self.assertTrue((project.snapshot_directory / "landuse.sqlite").is_file())
        self.assertTrue(project.output_html.is_file())
        manifest = json.loads(
            (project.snapshot_directory / "manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["input_reader"]["name"], "iwfm-io")
        self.assertEqual(manifest["input_reader"]["version"], version("iwfm-io"))

    def test_snapshot_provenance_records_complete_inputs_and_configured_zone_origin(self):
        from build_viewer import build_project

        self.prepare_deck()
        rootzone = self.directory / "root.dat"
        rootzone.write_text(
            rootzone.read_text(encoding="utf-8").replace(
                "urban.dat / URBFL",
                "urban.dat / URBFL\nponded.dat / PFL\nnative.dat / NVRVFL",
            ),
            encoding="utf-8",
        )
        (self.directory / "ponded.dat").write_text(
            "ponded_area.dat / LUFLP\n2\nRICE_NFL\nRICE_FL\n / CLWUBUDFL\n / CRZUBUDFL\n"
            "1\n2 / ROOTRI_FL\n2 / ROOTRI_NFL\n2 / ROOTRI_NDC\n2 / ROOTRF_SL\n"
            "2 / ROOTRF_PR\n0 60 60 60 60 60\n0 1 1 1 1 1\n0 0 0 0 0 0\n"
            "0 1 1 1 1 1\ndepth.dat\nops.dat\n0 1 1 1 1 1\n0 1\n"
            "0 0 0 0 0 0\n0 0 0 0 0 0\n0 0.5 0.2 0.2 0.2 0.2 0.2\n",
            encoding="utf-8",
        )
        (self.directory / "native.dat").write_text(
            "native_area.dat\n1\n2\n2\n0 60 60 1 1 0\n0 0.2 0.2\n",
            encoding="utf-8",
        )
        for source, values in (
            ("ponded", "11 22 33 44 55"),
            ("native", "66 77"),
        ):
            (self.directory / f"{source}_area.dat").write_text(
                f"43560\n1\n0\n / DSSFL\nC data\n09/30/2020_24:00 1 {values}\n2 {values}\n",
                encoding="utf-8",
            )
        zone = self.directory / "ZoneDef_fixture.dat"
        zone.write_text("1 / ZEXTENT\n1 Fixture zone\n1 1\n2 1\n", encoding="utf-8")
        self.config["inputs"]["zone_definition"] = zone.name
        self.config["snapshot_directory"] = "retained"
        project = self.load()

        build_project(project)

        manifest = json.loads(
            (project.snapshot_directory / "manifest.json").read_text(encoding="utf-8")
        )
        provenance = json.loads(
            (project.snapshot_directory / "snapshot-provenance.json").read_text(encoding="utf-8")
        )
        source_records = manifest["sources"]
        expected_paths = {
            "nodes": self.directory / "nodes.dat",
            "elements": self.directory / "elements.dat",
            "rootzone_main": self.directory / "root.dat",
            "preprocessor_main": self.directory / "pp.in",
            "nonponded": self.directory / "nonponded_area.dat",
            "nonponded_main": self.directory / "nonponded.dat",
            "ponded": self.directory / "ponded_area.dat",
            "ponded_main": self.directory / "ponded.dat",
            "native": self.directory / "native_area.dat",
            "native_main": self.directory / "native.dat",
            "urban": self.directory / "urban_area.dat",
            "urban_main": self.directory / "urban.dat",
            "subbasins": zone,
        }
        inputs = provenance["verified"]["inputs"]
        input_by_role = {
            record.get("manifest_source_role", record["role"]): record for record in inputs
        }
        self.assertEqual(set(source_records), set(expected_paths))
        self.assertEqual(set(input_by_role), set(expected_paths))
        for role, path in expected_paths.items():
            with self.subTest(role=role):
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(source_records[role]["sha256"], digest)
                if role != "subbasins":
                    self.assertEqual(input_by_role[role]["sha256"], digest)
        zone_record = input_by_role["subbasins"]
        self.assertEqual(zone_record["role"], "zone_definition")
        self.assertEqual(zone_record["filename"], zone.name)
        self.assertEqual(zone_record["consumed_copy"]["status"], "temporary_copy")
        self.assertEqual(
            zone_record["consumed_copy"]["sha256"], source_records["subbasins"]["sha256"]
        )
        self.assertNotIn(str(self.directory), json.dumps(zone_record))
        coverage = provenance["verified"]["authoritative_coverage"]
        self.assertEqual(coverage["start"], "2018-10-01T00:00:00")
        self.assertEqual(
            coverage["sources"]["nonponded"]["original_endpoints"],
            manifest["input_reader"]["sources"]["nonponded"]["original_endpoints"],
        )

    def test_build_metadata_uses_the_adapter_reported_version(self):
        from iwfm_build import AdapterBuild
        from iwfm_input_adapter import UnitBasis

        self.prepare_deck()
        project = self.load()
        args = SimpleNamespace(
            rootzone_main=project.rootzone_main,
            preprocessor_main=project.preprocessor_main,
            simulation_main=project.simulation_main,
            coverage_start=project.coverage_start,
            start_year=project.start_year,
            model_config=project.presentation_config,
        )
        adapter = SimpleNamespace(
            reader_version="2.99.0",
            unit_basis=UnitBasis("square_feet", "synthetic fixture declared square feet"),
        )
        with patch("iwfm_input_adapter.IWFMInputAdapter", return_value=adapter):
            prepared = AdapterBuild(args)
        self.assertEqual(prepared.metadata["version"], "2.99.0")

    def test_collinear_geometry_cannot_reach_snapshot_or_viewer(self):
        self.prepare_deck()
        (self.directory / "nodes.dat").write_text(
            "4\n3.2808\n1 500000 4400000\n2 500100 4400000\n3 500200 4400000\n4 500000 4400100\n",
            encoding="utf-8",
        )
        self.config["snapshot_directory"] = "retained"
        project = self.load()
        command = Path(__file__).resolve().parents[1] / "build_viewer.py"
        result = subprocess.run(
            [sys.executable, "-B", str(command), "--config", str(self.path)],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, r"elements\.dat: element 1.*finite, positive.*0\.0")
        self.assertFalse((project.snapshot_directory / "landuse.sqlite").exists())
        self.assertFalse(project.output_html.exists())

    def test_unsupported_source_factor_fails_before_snapshot_creation(self):
        from build_viewer import build_project

        self.prepare_deck()
        area = self.directory / "nonponded_area.dat"
        area.write_text(
            area.read_text().replace("43560 / FACTLNNP", "0 / FACTLNNP"),
            encoding="utf-8",
        )
        self.config["snapshot_directory"] = "retained"
        project = self.load()
        with self.assertRaisesRegex(
            ProjectError, "unsupported nonponded area settings.*nonponded_area.dat"
        ):
            build_project(project)
        self.assertFalse(project.snapshot_directory.exists())
        self.assertFalse(project.output_html.exists())

    def test_timezone_coverage_start_is_actionable(self):
        from build_viewer import preflight

        self.prepare_deck()
        self.config["coverage_start"] = "2018-10-01T00:00:00+00:00"
        with self.assertRaisesRegex(ProjectError, "coverage_start.*without a timezone"):
            preflight(self.load())

    def test_missing_dependencies_name_the_install_command(self):
        project = self.load()
        command = Path(__file__).resolve().parents[1] / "build_viewer.py"
        result = subprocess.run(
            [sys.executable, "-S", "-B", str(command), "--config", str(self.path)],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pip install -r requirements-adapter.txt", result.stderr)
        self.assertFalse(project.output_html.exists())

    def fake_build_and_export(self, command, *, check):
        if "build" in command:
            snapshot = Path(command[command.index("--output") + 1])
            snapshot.mkdir(parents=True, exist_ok=True)
            (snapshot / "retained-marker").write_text(
                "user directory must remain", encoding="utf-8"
            )
        else:
            html = Path(command[command.index("--html") + 1])
            html.write_text("complete HTML", encoding="utf-8")
            html.with_name(html.name + ".provenance.json").write_text(
                "complete provenance", encoding="utf-8"
            )

    def test_failed_export_preserves_existing_html_and_user_snapshot_directory(self):
        from build_viewer import build_project

        self.config.update(
            output_html="existing.html", overwrite=True, snapshot_directory="retained"
        )
        output = self.directory / "existing.html"
        output.write_bytes(b"original HTML")
        retained = self.directory / "retained"
        retained.mkdir()
        project = self.load()

        def fail_export(command, *, check):
            self.fake_build_and_export(command, check=check)
            if "--html" in command:
                Path(command[command.index("--html") + 1]).write_text(
                    "partial export", encoding="utf-8"
                )
                raise subprocess.CalledProcessError(1, command)

        with (
            patch("build_viewer.preflight"),
            patch("build_viewer.subprocess.run", side_effect=fail_export),
        ):
            with self.assertRaises(ProjectError):
                build_project(project)
        self.assertEqual(output.read_bytes(), b"original HTML")
        self.assertTrue(retained.is_dir())
        self.assertTrue((retained / "retained-marker").is_file())
        self.assertFalse(list(self.directory.glob(".iwfm-viewer-export-*")))

    def test_failed_export_does_not_create_final_html(self):
        from build_viewer import build_project

        project = self.load()

        def fail_export(command, *, check):
            self.fake_build_and_export(command, check=check)
            if "--html" in command:
                raise subprocess.CalledProcessError(1, command)

        with (
            patch("build_viewer.preflight"),
            patch("build_viewer.subprocess.run", side_effect=fail_export),
        ):
            with self.assertRaises(ProjectError):
                build_project(project)
        self.assertFalse(project.output_html.exists())
        self.assertFalse(list(project.output_html.parent.glob(".iwfm-viewer-export-*")))

    def test_project_keep_backup_retains_previous_html_and_sidecar(self):
        from build_viewer import build_project

        self.prepare_deck()
        output = self.directory / "existing.html"
        sidecar = Path(str(output) + ".provenance.json")
        output.write_text("prior viewer", encoding="utf-8")
        sidecar.write_text("prior provenance", encoding="utf-8")
        self.config.update(
            output_html=output.name,
            overwrite=True,
            keep_backup=True,
            snapshot_directory="retained",
            snapshot_overwrite=True,
            snapshot_keep_backup=True,
        )
        project = self.load()
        commands = []

        def fake_run(command, *, check):
            commands.append(command)
            self.fake_build_and_export(command, check=check)

        with patch("build_viewer.subprocess.run", side_effect=fake_run):
            build_project(project)

        backups = [
            path for path in self.directory.iterdir() if ".backup-" in path.name and path.is_file()
        ]
        self.assertEqual(
            {path.read_text(encoding="utf-8") for path in backups},
            {"prior viewer", "prior provenance"},
        )
        self.assertTrue(project.output_html.is_file())
        self.assertTrue(Path(str(project.output_html) + ".provenance.json").is_file())
        build_command = commands[0]
        self.assertIn("--overwrite", build_command)
        self.assertIn("--keep-backup", build_command)

    def test_publication_failure_cannot_leave_a_partial_final_file(self):
        from build_viewer import build_project

        project = self.load()
        with (
            patch("build_viewer.preflight"),
            patch("build_viewer.subprocess.run", side_effect=self.fake_build_and_export),
            patch("build_viewer.os.link", side_effect=OSError("unsupported filesystem")),
        ):
            with self.assertRaisesRegex(ProjectError, "atomic no-overwrite publication failed"):
                build_project(project)
        self.assertFalse(project.output_html.exists())

    def test_output_created_during_build_is_not_overwritten(self):
        from build_viewer import build_project

        project = self.load()

        def racing_export(command, *, check):
            self.fake_build_and_export(command, check=check)
            if "--html" in command:
                project.output_html.write_text("other process HTML", encoding="utf-8")

        with (
            patch("build_viewer.preflight"),
            patch("build_viewer.subprocess.run", side_effect=racing_export),
        ):
            with self.assertRaisesRegex(ProjectError, "appeared during build"):
                build_project(project)
        self.assertEqual(project.output_html.read_text(), "other process HTML")

    def test_snapshot_conflict_during_preflight_is_rejected_without_cleanup(self):
        from build_viewer import build_project

        self.config["snapshot_directory"] = "retained"
        project = self.load()

        def changed_directory(project):
            project.snapshot_directory.mkdir()
            (project.snapshot_directory / "landuse.sqlite").write_text(
                "do not replace", encoding="utf-8"
            )

        with (
            patch("build_viewer.preflight", side_effect=changed_directory),
            patch("build_viewer.subprocess.run") as run,
        ):
            with self.assertRaisesRegex(ProjectError, "became nonempty"):
                build_project(project)
        run.assert_not_called()
        self.assertEqual(
            (project.snapshot_directory / "landuse.sqlite").read_text(),
            "do not replace",
        )


if __name__ == "__main__":
    unittest.main()
