import json
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from viewer_provenance import (
    SNAPSHOT_PROVENANCE_FILENAME,
    input_identity,
    portable_metadata,
    read_snapshot_provenance,
    snapshot_software_metadata,
    source_revision,
    validate_snapshot_payload,
)
from viewer_publication import file_identity


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def snapshot(self):
        directory = self.root / "snapshot"
        directory.mkdir()
        manifest = {
            "count": 1,
            "dates": {"urban": ["2000-10-01", "2001-10-01"]},
        }
        manifest_path = directory / "manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        (directory / "index.html").write_text("<html></html>", encoding="utf-8")
        connection = sqlite3.connect(directory / "landuse.sqlite")
        with connection:
            connection.executescript(
                "CREATE TABLE elements(id INTEGER PRIMARY KEY);"
                "CREATE TABLE areas(source TEXT,effective TEXT,element INTEGER,vals BLOB);"
                "INSERT INTO elements VALUES (1);"
                "INSERT INTO areas VALUES ('urban','2000-10-01',1,X'0000803F');"
                "INSERT INTO areas VALUES ('urban','2001-10-01',1,X'00000040');"
            )
        connection.close()
        return directory, manifest

    def add_provenance(self, directory):
        record = {
            "schema_version": 1,
            "record_type": "snapshot-build",
            "verified": {
                "artifacts": {
                    name: file_identity(directory / name)
                    for name in ("landuse.sqlite", "manifest.json", "index.html")
                }
            },
        }
        (directory / SNAPSHOT_PROVENANCE_FILENAME).write_text(json.dumps(record), encoding="utf-8")

    def test_existing_historical_snapshot_without_provenance_remains_exportable(self):
        directory, manifest = self.snapshot()
        validate_snapshot_payload(directory, manifest)
        self.assertEqual(read_snapshot_provenance(directory), ("unavailable", None))

    def test_snapshot_provenance_is_verified_against_actual_files(self):
        directory, manifest = self.snapshot()
        self.add_provenance(directory)
        validate_snapshot_payload(directory, manifest)
        status, record = read_snapshot_provenance(directory)
        self.assertEqual(status, "verified")
        self.assertEqual(record["record_type"], "snapshot-build")

        (directory / "manifest.json").write_text('{"changed":true}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "does not match the consumed manifest.json"):
            read_snapshot_provenance(directory)

    def test_unsupported_snapshot_provenance_schema_fails_closed(self):
        directory, _ = self.snapshot()
        (directory / SNAPSHOT_PROVENANCE_FILENAME).write_text(
            json.dumps({"schema_version": 99}), encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "schema is unsupported"):
            read_snapshot_provenance(directory)

    def test_snapshot_provenance_checks_declared_and_revision_field_types(self):
        directory, _ = self.snapshot()
        self.add_provenance(directory)
        path = directory / SNAPSHOT_PROVENANCE_FILENAME
        record = json.loads(path.read_text(encoding="utf-8"))
        record["declared"] = []
        path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "declared facts must be an object"):
            read_snapshot_provenance(directory)

        record.pop("declared")
        record["verified"]["source_revision"] = {
            "status": "available",
            "revision": "0123456789abcdef",
            "dirty": "yes",
        }
        path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "dirty state must be boolean or null"):
            read_snapshot_provenance(directory)

    def test_snapshot_endpoint_mismatch_is_rejected(self):
        directory, manifest = self.snapshot()
        manifest["dates"]["urban"].append("2002-10-01")
        with self.assertRaisesRegex(ValueError, "dates disagree for urban"):
            validate_snapshot_payload(directory, manifest)

    def test_input_identity_uses_model_relative_paths_only(self):
        model = self.root / "model"
        model.mkdir()
        input_path = model / "Simulation" / "areas.dat"
        input_path.parent.mkdir()
        input_path.write_text("input", encoding="utf-8")
        record = input_identity("urban_area", input_path, model_root=model)
        self.assertEqual(record["model_relative_path"], "Simulation/areas.dat")
        self.assertNotIn(str(model), json.dumps(record))

        private_file = self.root / "private-home" / "outside.dat"
        private_file.parent.mkdir()
        private_file.write_text("outside", encoding="utf-8")
        outside = input_identity("zone_definition", private_file, model_root=model)
        self.assertIsNone(outside["model_relative_path"])
        self.assertNotIn(str(private_file.parent), json.dumps(outside))

    def test_portable_metadata_contains_compact_verified_revision_only(self):
        build = {
            "verified": {
                "source_revision": {
                    "status": "available",
                    "revision": "0123456789abcdef",
                    "dirty": False,
                }
            }
        }
        portable = portable_metadata(build_record=build)
        self.assertEqual(portable["build_revision"]["revision"], "0123456789ab")
        self.assertFalse(portable["build_revision"]["dirty"])
        self.assertEqual(portable["export_revision"]["status"], "unavailable")
        self.assertEqual(portable["serving_revision"]["status"], "unavailable")
        self.assertEqual(snapshot_software_metadata(build)["build_revision"], "0123456789ab")
        self.assertNotIn("sha256", json.dumps(portable))
        self.assertNotIn("C:\\", json.dumps(portable))

    def test_git_identity_is_explicitly_unavailable_outside_a_checkout(self):
        identity = source_revision(self.root)
        self.assertEqual(identity, {"status": "unavailable", "revision": None, "dirty": None})

    @unittest.skipUnless(shutil.which("git"), "git is required to verify checkout identity")
    def test_git_identity_rejects_an_unrelated_parent_repository(self):
        parent = self.root / "parent"
        child = parent / "viewer"
        child.mkdir(parents=True)

        def git(repository, *arguments):
            return subprocess.run(
                ["git", *arguments],
                cwd=repository,
                check=True,
                capture_output=True,
                text=True,
            )

        git(parent, "init", "-q")
        git(parent, "config", "user.name", "Test")
        git(parent, "config", "user.email", "test@example.invalid")
        (parent / "unrelated.txt").write_text("parent", encoding="utf-8")
        git(parent, "add", "unrelated.txt")
        git(parent, "commit", "-m", "parent")
        self.assertEqual(
            source_revision(child),
            {"status": "unavailable", "revision": None, "dirty": None},
        )

        git(child, "init", "-q")
        git(child, "config", "user.name", "Test")
        git(child, "config", "user.email", "test@example.invalid")
        source = child / "source.py"
        source.write_text("value = 1\n", encoding="utf-8")
        git(child, "add", "source.py")
        git(child, "commit", "-m", "viewer")
        clean = source_revision(child)
        self.assertEqual(clean["status"], "available")
        self.assertEqual(len(clean["revision"]), 40)
        self.assertFalse(clean["dirty"])

        source.write_text("value = 2\n", encoding="utf-8")
        self.assertTrue(source_revision(child)["dirty"])


if __name__ == "__main__":
    unittest.main()
