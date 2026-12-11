import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import export_landuse_standalone
import landuse_viewer_backend
from synthetic_inputs import create_adapter_inputs, create_two_element_mesh


class TrackingConnection(sqlite3.Connection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.closed_by_test = False

    def close(self):
        self.closed_by_test = True
        super().close()


class BackendResourceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def tracked_connect(self):
        connections = []
        original_connect = sqlite3.connect

        def connect(*args, **kwargs):
            connection = original_connect(*args, factory=TrackingConnection, **kwargs)
            connections.append(connection)
            return connection

        return connect, connections

    def create_empty_snapshot(self):
        snapshot = self.directory / "snapshot"
        snapshot.mkdir()
        (snapshot / "manifest.json").write_text(
            json.dumps(
                {
                    "start_year": 2019,
                    "dates": {"nonponded": ["2019-10-01"]},
                }
            ),
            encoding="utf-8",
        )
        connection = sqlite3.connect(snapshot / "landuse.sqlite")
        connection.close()
        return snapshot

    def assert_closed(self, connections):
        self.assertEqual(len(connections), 1)
        self.assertTrue(connections[0].closed_by_test)

    def test_build_closes_database_when_source_storage_fails(self):
        input_directory = self.directory / "inputs"
        root = create_adapter_inputs(input_directory)
        _, _, preprocessor = create_two_element_mesh(input_directory)
        config = self.directory / "presentation.json"
        config.write_text(
            json.dumps(
                {
                    "version": 1,
                    "categories": {},
                    "groups": [],
                    "initial_map_category": "nonponded:OR",
                }
            ),
            encoding="utf-8",
        )
        args = SimpleNamespace(
            input=str(input_directory),
            output=str(self.directory / "snapshot"),
            start_year=2019,
            utm_zone=10,
            rootzone_main=str(root),
            preprocessor_main=str(preprocessor),
            simulation_main=None,
            coverage_start="2018-10-01",
            model_config=str(config),
        )
        connect, connections = self.tracked_connect()
        with (
            patch("landuse_viewer_backend.sqlite3.connect", side_effect=connect),
            patch(
                "iwfm_build.AdapterBuild.parse_area",
                side_effect=RuntimeError("injected source failure"),
            ),
            self.assertRaisesRegex(RuntimeError, "injected source failure"),
        ):
            landuse_viewer_backend.build(args, imagery="current")
        self.assert_closed(connections)

    def test_static_export_closes_read_only_database_on_query_failure(self):
        snapshot = self.create_empty_snapshot()
        connect, connections = self.tracked_connect()
        args = SimpleNamespace(
            output=str(snapshot),
            web_output=str(self.directory / "static"),
        )
        with (
            patch("landuse_viewer_backend.sqlite3.connect", side_effect=connect),
            self.assertRaisesRegex(ValueError, "snapshot database validation failed"),
        ):
            landuse_viewer_backend.export_web(args, imagery="current")
        self.assert_closed(connections)

    def test_standalone_export_closes_read_only_database_on_query_failure(self):
        snapshot = self.create_empty_snapshot()
        viewer = Path(landuse_viewer_backend.__file__).with_name(
            "c2vsim_landuse_explorer_expanded.py"
        )
        connect, connections = self.tracked_connect()
        with (
            patch("export_landuse_standalone.sqlite3.connect", side_effect=connect),
            self.assertRaisesRegex(ValueError, "snapshot database validation failed"),
        ):
            export_landuse_standalone.export(snapshot, viewer, self.directory / "viewer.html")
        self.assert_closed(connections)
