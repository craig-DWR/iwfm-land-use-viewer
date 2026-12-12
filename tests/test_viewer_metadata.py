import json
import tempfile
import unittest
from pathlib import Path

from viewer_metadata import load_dataset_configuration, validate_dataset_configuration


class DatasetMetadataTests(unittest.TestCase):
    def setUp(self):
        self.declaration = {
            "version": 1,
            "model": "SVSim",
            "dataset_id": "SVSim-example",
            "version_label": "Example",
            "status": "unspecified",
        }

    def test_accepts_each_documented_owner_declared_status(self):
        for status in ("development", "release", "historical-reference", "unspecified"):
            with self.subTest(status=status):
                declaration = {**self.declaration, "status": status}
                self.assertEqual(validate_dataset_configuration(declaration)["status"], status)

    def test_rejects_unsupported_versions_fields_and_statuses(self):
        invalid = (
            {**self.declaration, "version": True},
            {**self.declaration, "version": 2},
            {**self.declaration, "unexpected": "value"},
            {**self.declaration, "status": "verified"},
            {key: value for key, value in self.declaration.items() if key != "dataset_id"},
        )
        for declaration in invalid:
            with self.subTest(declaration=declaration):
                with self.assertRaises(ValueError):
                    validate_dataset_configuration(declaration)

    def test_loads_valid_declaration_from_utf8_json(self):
        self.declaration["status_note"] = "Owner declaration; not independently verified."
        self.declaration["figure_note"] = "See the CSV for detailed provenance."
        self.declaration["geographic_qualification"] = {
            "about": "Model-element approximation; not an official boundary.",
            "legend": "Model-element representation of the official boundary.",
            "figure": "Associated acreage may differ from official values.",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dataset.json"
            path.write_text(json.dumps(self.declaration), encoding="utf-8")
            self.assertEqual(load_dataset_configuration(path), self.declaration)

    def test_geographic_qualification_is_optional_and_validated(self):
        baseline = validate_dataset_configuration(self.declaration)
        self.assertNotIn("geographic_qualification", baseline)
        invalid = (
            None,
            {},
            {"about": "About only"},
            {"about": "About", "legend": "Legend", "unexpected": "value"},
            {"about": " ", "legend": "Legend"},
            {"about": "About", "legend": "Legend", "figure": ""},
        )
        for qualification in invalid:
            with self.subTest(qualification=qualification):
                declaration = {
                    **self.declaration,
                    "geographic_qualification": qualification,
                }
                with self.assertRaises(ValueError):
                    validate_dataset_configuration(declaration)

    def test_figure_note_is_optional_and_rejects_invalid_values(self):
        self.assertNotIn("figure_note", validate_dataset_configuration(self.declaration))
        for value in ("", " " * 3, "x" * 501, None):
            with self.subTest(value=value):
                declaration = {**self.declaration, "figure_note": value}
                with self.assertRaisesRegex(ValueError, "figure_note"):
                    validate_dataset_configuration(declaration)

    def test_loader_rejects_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dataset.json"
            path.write_text(
                json.dumps(self.declaration)[:-1] + ', "status": "release"}', encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "duplicate JSON key 'status'"):
                load_dataset_configuration(path)


if __name__ == "__main__":
    unittest.main()
