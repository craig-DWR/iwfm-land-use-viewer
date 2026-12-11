import copy
import json
import sqlite3
import struct
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest

from iwfm_input_adapter import Category
from model_configuration import resolve_configuration
from synthetic_inputs import create_adapter_inputs, create_two_element_mesh


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.categories = [
            Category("nonponded:OR", "nonponded", 1, "OR", "Nonponded crop 1", "CCODE", "OR"),
            Category("nonponded:GR", "nonponded", 2, "GR", "Nonponded crop 2", "CCODE", "GR"),
        ]
        self.config = {
            "version": 1,
            "categories": {},
            "groups": [
                {
                    "id": "group:ag",
                    "label": "Agriculture",
                    "members": ["nonponded:GR"],
                    "color": "#123456",
                }
            ],
            "initial_map_category": "group:ag",
        }

    def test_order_and_identity_are_not_configured(self):
        self.config["categories"] = {
            "nonponded:GR": {"label": "Shared"},
            "nonponded:OR": {"label": "Shared"},
        }
        result = resolve_configuration(self.config, self.categories)
        self.assertEqual(result["codes"]["nonponded"], ["nonponded:OR", "nonponded:GR"])
        self.assertEqual(result["category_identity"]["nonponded:GR"]["acreage_column"], 2)
        self.assertEqual(result["labels"]["nonponded:OR"], result["labels"]["nonponded:GR"])
        self.assertEqual(result["groups"][0]["members"], ["nonponded:GR"])

    def test_unknown_category_is_actionable(self):
        self.config["categories"]["nonponded:UNKNOWN"] = {"label": "Unknown"}
        with self.assertRaisesRegex(ValueError, "Unknown category IDs"):
            resolve_configuration(self.config, self.categories)

    def test_input_columns_and_duplicate_group_ids_cannot_be_configured(self):
        self.config["categories"]["nonponded:OR"] = {"acreage_column": 2}
        with self.assertRaisesRegex(ValueError, "input order is authoritative"):
            resolve_configuration(self.config, self.categories)
        self.config["categories"] = {}
        self.config["groups"].append(copy.deepcopy(self.config["groups"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate group ID"):
            resolve_configuration(self.config, self.categories)

    def test_invalid_groups_are_rejected(self):
        for members in [[], ["nonponded:OR", "nonponded:OR"], ["nonponded:UNKNOWN"]]:
            config = copy.deepcopy(self.config)
            config["groups"][0]["members"] = members
            with (
                self.subTest(members=members),
                self.assertRaisesRegex(ValueError, "members|category IDs"),
            ):
                resolve_configuration(config, self.categories)

    def test_invalid_initial_and_color_are_rejected(self):
        self.config["initial_map_category"] = "not-a-category"
        with self.assertRaisesRegex(ValueError, "initial_map_category"):
            resolve_configuration(self.config, self.categories)
        self.config["initial_map_category"] = "group:ag"
        self.config["groups"][0]["color"] = "red"
        with self.assertRaisesRegex(ValueError, "hex color"):
            resolve_configuration(self.config, self.categories)

    def test_invalid_grouping_threshold_is_rejected(self):
        self.config["groups"][0]["minimum_members"] = 2
        with self.assertRaisesRegex(ValueError, "minimum_members"):
            resolve_configuration(self.config, self.categories)

    def test_fallback_labels_and_colors_are_identity_based(self):
        first = resolve_configuration(self.config, self.categories)
        second = resolve_configuration(self.config, list(reversed(self.categories)))
        self.assertEqual(first["labels"]["nonponded:OR"], "Nonponded crop 1")
        self.assertEqual(first["category_colors"], second["category_colors"])

    def test_optional_branding_and_default_compatibility(self):
        default = resolve_configuration(self.config, self.categories)
        self.assertNotIn("model_title", default)
        self.assertNotIn("export_filename_prefix", default)
        self.config.update(
            model_title="SVSim <land use> & inputs",
            export_filename_prefix="SVSim_landuse",
        )
        result = resolve_configuration(self.config, self.categories)
        self.assertEqual(result["model_title"], "SVSim <land use> & inputs")
        self.assertEqual(result["export_filename_prefix"], "SVSim_landuse")
        self.assertEqual(result["codes"], default["codes"])

    def test_invalid_filename_prefixes_are_rejected(self):
        for prefix in [
            "",
            "../SVSim",
            "folder/SVSim",
            "folder\\SVSim",
            "SVSim.csv",
            "CON",
            "LPT1",
            "bad name",
            "x" * 81,
            None,
        ]:
            with self.subTest(prefix=prefix):
                self.config["export_filename_prefix"] = prefix
                with self.assertRaisesRegex(ValueError, "export_filename_prefix"):
                    resolve_configuration(self.config, self.categories)

    def test_both_templates_use_safe_title_and_mapping_hooks(self):
        import c2vsim_landuse_explorer_expanded as expanded
        import c2vsim_landuse_explorer_naip as naip

        for module in [expanded, naip]:
            self.assertIn("document.querySelector('header h1').textContent=title", module.HTML)
            self.assertIn("document.title=title", module.HTML)
            self.assertIn("chartFigureMetadata(info,state)", module.HTML)
            self.assertIn(
                "subtitle:`${modelName} · ${version} · "
                "${figurePeriodText(state.rows[0].date,state.rows.at(-1).date)}`",
                module.HTML,
            )
            self.assertIn("'landuse'", module.HTML)
            self.assertIn("return `${parts.join('_')}.${extension}`", module.HTML)
            self.assertIn("installCsvControls();", module.HTML)
            self.assertIn("hasSubbasins()?basins.map(zoneName):[]", module.HTML)
            self.assertIn("zoneConfiguration().plural", module.HTML)
            self.assertIn("htmlText(selectionLabel())", module.HTML)

    def test_small_deck_builds_with_config_and_labels_do_not_change_values(self):
        import c2vsim_landuse_explorer_expanded as viewer
        import export_landuse_standalone as exporter

        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        input_directory = directory / "inputs"
        root = create_adapter_inputs(input_directory)
        _, _, pp = create_two_element_mesh(input_directory)
        config_path = directory / "config.json"
        output_directory = directory / "outputs"
        output_directory.mkdir()
        config = {
            "version": 1,
            "categories": {},
            "groups": [
                {
                    "id": "group:ag",
                    "label": "Agriculture",
                    "members": ["nonponded:OR", "nonponded:GR"],
                    "color": "#123456",
                }
            ],
            "initial_map_category": "nonponded:OR",
        }
        baseline = None
        for name, labels in [
            ("neutral", {}),
            (
                "renamed",
                {
                    "nonponded:OR": {"label": "Shared"},
                    "nonponded:GR": {"label": "Shared"},
                },
            ),
        ]:
            config["categories"] = labels
            config_path.write_text(json.dumps(config), encoding="utf-8")
            output = output_directory / name
            viewer.build(
                SimpleNamespace(
                    input=str(input_directory),
                    output=str(output),
                    start_year=2019,
                    utm_zone=10,
                    reader="iwfm-io",
                    rootzone_main=str(root),
                    preprocessor_main=str(pp),
                    simulation_main=None,
                    coverage_start="2018-10-01",
                    model_config=str(config_path),
                )
            )
            manifest = json.loads((output / "manifest.json").read_text())
            self.assertEqual(
                manifest["codes"]["nonponded"],
                ["nonponded:OR", "nonponded:GR", "nonponded:AL"],
            )
            self.assertEqual(manifest["codes"]["urban"], ["urban:urban"])
            with sqlite3.connect(output / "landuse.sqlite") as connection:
                self.addCleanup(connection.close)
                rows = connection.execute(
                    "SELECT * FROM areas ORDER BY source,effective,element"
                ).fetchall()
                blob = connection.execute(
                    "SELECT vals FROM areas WHERE source='nonponded' AND effective='2019-10-01' AND element=1"
                ).fetchone()[0]
                values = struct.unpack("<fff", blob)
                self.assertEqual(values, (11, 22, 33))
                self.assertEqual(sum(values[:2]), 33)
                if baseline is not None:
                    self.assertEqual(rows, baseline)
                baseline = rows
            exporter.export(output, Path(viewer.__file__), output_directory / (name + ".html"))
        self.assertEqual(manifest["labels"]["nonponded:OR"], "Shared")
        self.assertEqual(manifest["labels"]["nonponded:GR"], "Shared")


if __name__ == "__main__":
    unittest.main()
