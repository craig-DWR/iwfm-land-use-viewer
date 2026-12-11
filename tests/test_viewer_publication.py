import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import viewer_publication
from viewer_publication import (
    OWNER_MARKER,
    inventory_files,
    publish_directory,
    publish_file_pair,
    temporary_directory,
    validate_output_path,
    verify_owner_marker,
    write_owner_marker,
)


class FilePublicationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def staged_pair(self):
        stage = self.root / "stage"
        stage.mkdir()
        first = stage / "viewer.html"
        second = stage / "viewer.html.provenance.json"
        first.write_text("new viewer", encoding="utf-8")
        second.write_text('{"record_type":"viewer-export"}', encoding="utf-8")
        return stage, first, second

    def test_existing_outputs_require_explicit_replacement(self):
        stage, first, second = self.staged_pair()
        output = self.root / "viewer.html"
        sidecar = self.root / "viewer.html.provenance.json"
        output.write_text("old viewer", encoding="utf-8")
        sidecar.write_text("old provenance", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "already exists"):
            publish_file_pair((first, second), (output, sidecar), overwrite=False)

        self.assertEqual(output.read_text(encoding="utf-8"), "old viewer")
        self.assertEqual(sidecar.read_text(encoding="utf-8"), "old provenance")
        publish_file_pair((first, second), (output, sidecar), overwrite=True)
        self.assertEqual(output.read_text(encoding="utf-8"), "new viewer")
        self.assertIn("viewer-export", sidecar.read_text(encoding="utf-8"))
        self.assertFalse(list(self.root.glob("*.backup-*")))

    def test_sidecar_publication_failure_restores_both_previous_files(self):
        stage, first, second = self.staged_pair()
        output = self.root / "viewer.html"
        sidecar = self.root / "viewer.html.provenance.json"
        output.write_text("old viewer", encoding="utf-8")
        sidecar.write_text("old provenance", encoding="utf-8")
        real_replace = viewer_publication.os.replace
        calls = 0

        def fail_second_publication(source, destination):
            nonlocal calls
            calls += 1
            if calls == 4:
                raise OSError("injected sidecar promotion failure")
            return real_replace(source, destination)

        with patch("viewer_publication.os.replace", side_effect=fail_second_publication):
            with self.assertRaisesRegex(RuntimeError, "injected sidecar promotion failure"):
                publish_file_pair((first, second), (output, sidecar), overwrite=True)

        self.assertEqual(output.read_text(encoding="utf-8"), "old viewer")
        self.assertEqual(sidecar.read_text(encoding="utf-8"), "old provenance")
        self.assertFalse(list(self.root.glob("*.backup-*")))

    def test_failed_rollback_keeps_the_recoverable_previous_backup(self):
        stage, first, second = self.staged_pair()
        output = self.root / "viewer.html"
        sidecar = self.root / "viewer.html.provenance.json"
        output.write_text("old viewer", encoding="utf-8")
        sidecar.write_text("old provenance", encoding="utf-8")
        real_replace = viewer_publication.os.replace
        calls = 0

        def fail_publication_and_first_restore(source, destination):
            nonlocal calls
            calls += 1
            if calls in (4, 5):
                raise OSError(f"injected replace failure {calls}")
            return real_replace(source, destination)

        with patch(
            "viewer_publication.os.replace",
            side_effect=fail_publication_and_first_restore,
        ):
            with self.assertRaisesRegex(RuntimeError, "recoverable backups"):
                publish_file_pair((first, second), (output, sidecar), overwrite=True)

        backups = list(self.root.glob("*.backup-*"))
        self.assertTrue(backups)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), "old viewer")
        self.assertEqual(sidecar.read_text(encoding="utf-8"), "old provenance")

    def test_backup_cleanup_failure_is_reported_after_verified_publication(self):
        stage, first, second = self.staged_pair()
        output = self.root / "viewer.html"
        sidecar = self.root / "viewer.html.provenance.json"
        output.write_text("old viewer", encoding="utf-8")
        sidecar.write_text("old provenance", encoding="utf-8")
        real_unlink = Path.unlink

        def fail_backup_cleanup(path, *args, **kwargs):
            if ".backup-" in path.name:
                raise OSError("injected cleanup failure")
            return real_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_backup_cleanup):
            with self.assertRaisesRegex(RuntimeError, "backup cleanup failed"):
                publish_file_pair((first, second), (output, sidecar), overwrite=True)
        self.assertEqual(output.read_text(encoding="utf-8"), "new viewer")
        self.assertEqual(sidecar.read_text(encoding="utf-8"), '{"record_type":"viewer-export"}')
        self.assertTrue(list(self.root.glob("*.backup-*")))

    def test_file_pair_backup_retention_preserves_both_previous_artifacts(self):
        stage, first, second = self.staged_pair()
        output = self.root / "viewer.html"
        sidecar = self.root / "viewer.html.provenance.json"
        output.write_text("old viewer", encoding="utf-8")
        sidecar.write_text("old provenance", encoding="utf-8")

        backups = publish_file_pair(
            (first, second),
            (output, sidecar),
            overwrite=True,
            keep_backup=True,
        )

        self.assertEqual(len(backups), 2)
        self.assertEqual(
            {path.read_text(encoding="utf-8") for path in backups}, {"old viewer", "old provenance"}
        )
        self.assertEqual(output.read_text(encoding="utf-8"), "new viewer")
        self.assertIn("viewer-export", sidecar.read_text(encoding="utf-8"))

    def test_backup_retention_requires_overwrite_authorization(self):
        stage, first, second = self.staged_pair()
        with self.assertRaisesRegex(ValueError, "requires explicit overwrite authorization"):
            publish_file_pair(
                (first, second),
                (self.root / "viewer.html", self.root / "viewer.html.provenance.json"),
                overwrite=False,
                keep_backup=True,
            )

    def test_no_overwrite_race_preserves_other_process_file(self):
        stage, first, second = self.staged_pair()
        output = self.root / "viewer.html"
        sidecar = self.root / "viewer.html.provenance.json"
        real_link = viewer_publication.os.link
        calls = 0

        def create_racing_sidecar(source, destination):
            nonlocal calls
            calls += 1
            if calls == 2:
                sidecar.write_text("other process", encoding="utf-8")
            return real_link(source, destination)

        with patch("viewer_publication.os.link", side_effect=create_racing_sidecar):
            with self.assertRaisesRegex(RuntimeError, "no-overwrite publication failed"):
                publish_file_pair((first, second), (output, sidecar), overwrite=False)

        self.assertFalse(output.exists())
        self.assertEqual(sidecar.read_text(encoding="utf-8"), "other process")

    def test_hard_link_alias_to_protected_input_is_rejected(self):
        protected = self.root / "input.dat"
        protected.write_text("input", encoding="utf-8")
        alias = self.root / "output.dat"
        try:
            alias.hardlink_to(protected)
        except OSError as error:
            self.skipTest(f"hard links are unavailable on this filesystem: {error}")
        with self.assertRaisesRegex(ValueError, "aliases or overlaps protected path"):
            validate_output_path(
                alias,
                [protected],
                allow_existing=True,
                expected_kind="file",
            )

    def test_output_directory_ancestor_or_descendant_of_input_is_rejected(self):
        output = self.root / "combined"
        protected = output / "model-input.dat"
        with self.assertRaisesRegex(ValueError, "aliases or overlaps protected path"):
            validate_output_path(
                output,
                [protected],
                expected_kind="directory",
            )

    def test_final_destinations_cannot_alias_or_nest(self):
        from viewer_publication import validate_distinct_output_paths

        with self.assertRaisesRegex(ValueError, "conflict or overlap"):
            validate_distinct_output_paths((self.root / "viewer.html", self.root / "viewer.html"))
        with self.assertRaisesRegex(ValueError, "conflict or overlap"):
            validate_distinct_output_paths(
                (self.root / "snapshot", self.root / "snapshot" / "viewer.html")
            )
        protected_directory = self.root / "model-inputs"
        protected_directory.mkdir()
        nested_output = protected_directory / "generated"
        with self.assertRaisesRegex(ValueError, "aliases or overlaps protected path"):
            validate_output_path(
                nested_output,
                [protected_directory],
                expected_kind="directory",
            )

    def test_output_symbolic_link_is_not_followed(self):
        protected = self.root / "protected.dat"
        protected.write_text("preserve", encoding="utf-8")
        link = self.root / "output.dat"
        try:
            link.symlink_to(protected)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"symbolic links are unavailable on this system: {error}")
        with self.assertRaisesRegex(ValueError, "links and reparse points"):
            validate_output_path(link, [protected], allow_existing=True, expected_kind="file")
        self.assertEqual(protected.read_text(encoding="utf-8"), "preserve")


class DirectoryPublicationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def make_site(self, path: Path, label: str):
        path.mkdir(exist_ok=True)
        (path / "index.html").write_text(f"<h1>{label}</h1>", encoding="utf-8")
        (path / "years").mkdir()
        (path / "years" / "2000.bin.gz").write_bytes(label.encode())
        (path / "export-provenance.json").write_text(json.dumps({"label": label}), encoding="utf-8")
        write_owner_marker(path)

    def test_only_exact_viewer_owned_site_can_be_replaced(self):
        destination = self.root / "site"
        self.make_site(destination, "old")
        (destination / "owner-notes.txt").write_text("keep", encoding="utf-8")
        stage = temporary_directory(self.root, ".site-stage-")
        self.make_site(stage, "new")

        with self.assertRaisesRegex(RuntimeError, "viewer-owned destination"):
            publish_directory(
                stage,
                destination,
                overwrite=True,
                verify_existing=verify_owner_marker,
                verify_published=verify_owner_marker,
            )
        self.assertEqual((destination / "owner-notes.txt").read_text(), "keep")
        self.assertTrue(stage.is_dir())

        (destination / "owner-notes.txt").unlink()
        publish_directory(
            stage,
            destination,
            overwrite=True,
            verify_existing=verify_owner_marker,
            verify_published=verify_owner_marker,
        )
        self.assertIn("new", (destination / "index.html").read_text(encoding="utf-8"))
        self.assertFalse(list(self.root.glob(".site.backup-*")))

    def test_unmarked_legacy_static_site_is_never_replaced(self):
        destination = self.root / "legacy-site"
        destination.mkdir()
        (destination / "index.html").write_text("legacy", encoding="utf-8")
        stage = temporary_directory(self.root, ".legacy-stage-")
        self.make_site(stage, "new")
        with self.assertRaisesRegex(RuntimeError, "not a verified viewer-owned destination"):
            publish_directory(
                stage,
                destination,
                overwrite=True,
                verify_existing=verify_owner_marker,
            )
        self.assertEqual((destination / "index.html").read_text(), "legacy")

    def test_directory_promotion_failure_restores_prior_site(self):
        destination = self.root / "site"
        self.make_site(destination, "old")
        stage = temporary_directory(self.root, ".site-stage-")
        self.make_site(stage, "new")

        with patch(
            "viewer_publication.os.rename",
            side_effect=OSError("injected directory promotion failure"),
        ):
            with self.assertRaisesRegex(RuntimeError, "directory promotion failure"):
                publish_directory(
                    stage,
                    destination,
                    overwrite=True,
                    verify_existing=verify_owner_marker,
                    verify_published=verify_owner_marker,
                )
        self.assertIn("old", (destination / "index.html").read_text(encoding="utf-8"))
        self.assertFalse(list(self.root.glob(".site.backup-*")))

    def test_directory_backup_retention_keeps_the_verified_previous_site(self):
        destination = self.root / "site"
        self.make_site(destination, "old")
        stage = temporary_directory(self.root, ".site-stage-")
        self.make_site(stage, "new")

        backups = publish_directory(
            stage,
            destination,
            overwrite=True,
            verify_existing=verify_owner_marker,
            verify_published=verify_owner_marker,
            keep_backup=True,
        )

        self.assertEqual(len(backups), 1)
        self.assertIn("old", (backups[0] / "index.html").read_text(encoding="utf-8"))
        self.assertIn("new", (destination / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
