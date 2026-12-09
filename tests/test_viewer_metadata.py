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
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dataset.json"
            path.write_text(json.dumps(self.declaration), encoding="utf-8")
            self.assertEqual(load_dataset_configuration(path), self.declaration)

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
