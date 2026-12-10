import sqlite3
import struct
import unittest

from landuse_viewer_backend import (
    active_periods_for_year,
    geometry_response,
    group_history_response,
    map_response,
    selected_element_ids,
    selection_response,
)


class BackendApiResponseTests(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.addCleanup(self.connection.close)
        self.connection.executescript(
            """
            CREATE TABLE elements(
                id INTEGER PRIMARY KEY, region INTEGER, subbasin INTEGER, acres REAL, xy TEXT
            );
            CREATE TABLE areas(
                source TEXT, effective TEXT, element INTEGER, vals BLOB,
                PRIMARY KEY(source,effective,element)
            );
            CREATE TABLE region_areas(
                source TEXT, effective TEXT, region INTEGER, vals BLOB,
                PRIMARY KEY(source,effective,region)
            );
            CREATE TABLE subbasin_areas(
                source TEXT, effective TEXT, subbasin INTEGER, vals BLOB,
                PRIMARY KEY(source,effective,subbasin)
            );
            """
        )
        self.connection.executemany(
            "INSERT INTO elements VALUES (?,?,?,?,?)",
            [
                (1, 10, 7, 2.0, "[[0,0],[1,0],[0,1]]"),
                (2, 10, -99, 3.0, "[[1,0],[2,0],[1,1]]"),
            ],
        )
        element_vectors = {
            "nonponded": {
                "1979-10-01": {1: (1.0, 1.0), 2: (2.0, 2.0)},
                "1980-10-01": {1: (0.0, 2.0), 2: (4.0, 6.0)},
            },
            "urban": {
                "1980-04-01": {1: (0.0,), 2: (5.0,)},
                "1981-04-01": {1: (0.0,), 2: (10.0,)},
            },
        }
        for source, endpoint_values in element_vectors.items():
            for interval_end, elements in endpoint_values.items():
                for element_id, values in elements.items():
                    self.connection.execute(
                        "INSERT INTO areas VALUES (?,?,?,?)",
                        (
                            source,
                            interval_end,
                            element_id,
                            struct.pack("<" + "f" * len(values), *values),
                        ),
                    )
        group_vectors = {
            "region_areas": {
                "nonponded": {
                    "1979-10-01": {10: (3.0, 3.0)},
                    "1980-10-01": {10: (4.0, 8.0)},
                },
                "urban": {
                    "1980-04-01": {10: (5.0,)},
                    "1981-04-01": {10: (10.0,)},
                },
            },
            "subbasin_areas": {
                "nonponded": {
                    "1979-10-01": {7: (1.0, 1.0), -99: (2.0, 2.0)},
                    "1980-10-01": {7: (0.0, 2.0), -99: (4.0, 6.0)},
                },
                "urban": {
                    "1980-04-01": {7: (0.0,), -99: (5.0,)},
                    "1981-04-01": {7: (0.0,), -99: (10.0,)},
                },
            },
        }
        for table, sources in group_vectors.items():
            for source, endpoint_values in sources.items():
                for interval_end, groups in endpoint_values.items():
                    for group_id, values in groups.items():
                        self.connection.execute(
                            f"INSERT INTO {table} VALUES (?,?,?,?)",
                            (
                                source,
                                interval_end,
                                group_id,
                                struct.pack("<" + "d" * len(values), *values),
                            ),
                        )
        self.manifest = {
            "start_year": 1980,
            "last_year": 1980,
            "dates": {
                "nonponded": ["1979-10-01", "1980-10-01"],
                "urban": ["1980-04-01", "1981-04-01"],
            },
            "codes": {"nonponded": ["A", "B"], "urban": ["U"]},
            "subbasins": {"7": "Zone seven", "-99": "Unassigned zone"},
        }
        self.active_periods = active_periods_for_year(self.manifest, 1980)

    def test_active_periods_select_independent_endpoints_and_reject_uncovered_years(self):
        self.assertEqual(
            self.active_periods,
            {"nonponded": "1980-10-01", "urban": "1981-04-01"},
        )
        with self.assertRaisesRegex(ValueError, "No nonponded input coverage for 1981-07-01"):
            active_periods_for_year(self.manifest, 1981)

    def test_geometry_response_preserves_ids_stored_areas_and_coordinate_order(self):
        self.assertEqual(
            geometry_response(self.connection),
            [
                {
                    "id": 1,
                    "region": 10,
                    "subbasin": 7,
                    "acres": 2.0,
                    "xy": [[0, 0], [1, 0], [0, 1]],
                },
                {
                    "id": 2,
                    "region": 10,
                    "subbasin": -99,
                    "acres": 3.0,
                    "xy": [[1, 0], [2, 0], [1, 1]],
                },
            ],
        )

    def test_element_map_sums_categories_and_preserves_covered_zero(self):
        response = map_response(
            self.connection, self.manifest, self.active_periods, ["A", "U"], "element", False
        )
        self.assertEqual(
            response,
            {
                "values": {1: 0.0, 2: 14.0},
                "effective": {"nonponded": "1980-10-01", "urban": "1981-04-01"},
            },
        )
        urban_only = map_response(
            self.connection, self.manifest, self.active_periods, ["U"], "element", False
        )
        self.assertEqual(urban_only["values"], {1: 0.0, 2: 10.0})

    def test_group_maps_use_aggregate_vectors_and_acreage_percentages(self):
        region = map_response(
            self.connection,
            self.manifest,
            self.active_periods,
            ["A", "B", "U"],
            "region",
            False,
        )
        self.assertEqual(region["values"], {10: 22.0})
        region_percent = map_response(
            self.connection,
            self.manifest,
            self.active_periods,
            ["A", "B", "U"],
            "region",
            True,
        )
        self.assertEqual(region_percent["values"], {10: 440.0})
        zone_percent = map_response(
            self.connection,
            self.manifest,
            self.active_periods,
            ["A", "U"],
            "subbasin",
            True,
        )
        self.assertEqual(zone_percent["values"][7], 0)
        self.assertAlmostEqual(zone_percent["values"][-99], 466.6666666666667)

    def test_map_validation_preserves_mode_category_and_zone_error_precedence(self):
        with self.assertRaisesRegex(ValueError, "Unknown mode"):
            map_response(
                self.connection,
                self.manifest,
                self.active_periods,
                ["invalid"],
                "invalid",
                False,
            )
        without_zones = {**self.manifest, "subbasins": {}}
        with self.assertRaisesRegex(ValueError, "No subbasin zone file in snapshot"):
            map_response(
                self.connection,
                without_zones,
                self.active_periods,
                ["invalid"],
                "subbasin",
                False,
            )
        with self.assertRaisesRegex(ValueError, "Unknown map category"):
            map_response(
                self.connection,
                self.manifest,
                self.active_periods,
                ["invalid"],
                "element",
                False,
            )

    def test_selection_response_returns_sorted_totals_and_independent_histories(self):
        element_ids = selected_element_ids("2,1,1")
        self.assertEqual(element_ids, [1, 2])
        response = selection_response(
            self.connection, self.manifest, self.active_periods, element_ids
        )
        self.assertEqual(response["ids"], [1, 2])
        self.assertEqual(response["acres"], 5.0)
        self.assertEqual(response["count"], 2)
        self.assertEqual(
            response["series"],
            {
                "nonponded": [
                    {"effective": "1979-10-01", "values": [3.0, 3.0]},
                    {"effective": "1980-10-01", "values": [4.0, 8.0]},
                ],
                "urban": [
                    {"effective": "1980-04-01", "values": [5.0]},
                    {"effective": "1981-04-01", "values": [10.0]},
                ],
            },
        )
        self.assertEqual(
            response["periods"],
            {
                "nonponded": {
                    "effective": "1980-10-01",
                    "start": "1979-10-01",
                    "raw": "1980-09-30 24:00",
                },
                "urban": {
                    "effective": "1981-04-01",
                    "start": "1980-04-01",
                    "raw": "1981-03-31 24:00",
                },
            },
        )
        with self.assertRaisesRegex(ValueError, "Unknown element in selection"):
            selection_response(self.connection, self.manifest, self.active_periods, [1, 999])

    def test_selection_id_parser_deduplicates_and_enforces_exact_limit(self):
        maximum_ids = selected_element_ids(",".join(str(value) for value in range(1, 501)))
        self.assertEqual(len(maximum_ids), 500)
        self.assertEqual((maximum_ids[0], maximum_ids[-1]), (1, 500))
        with self.assertRaisesRegex(ValueError, "Select between 1 and 500 elements"):
            selected_element_ids(",".join(str(value) for value in range(1, 502)))

    def test_element_region_and_zone_histories_keep_expected_values_and_names(self):
        element = group_history_response(
            self.connection, self.manifest, self.active_periods, "element", 1
        )
        self.assertEqual(
            (element["id"], element["region"], element["name"], element["acres"], element["count"]),
            (1, "Subregion 10", None, 2.0, 1),
        )
        self.assertEqual(
            element["series"],
            {
                "nonponded": [
                    {"effective": "1979-10-01", "values": (1.0, 1.0)},
                    {"effective": "1980-10-01", "values": (0.0, 2.0)},
                ],
                "urban": [
                    {"effective": "1980-04-01", "values": (0.0,)},
                    {"effective": "1981-04-01", "values": (0.0,)},
                ],
            },
        )
        region = group_history_response(
            self.connection, self.manifest, self.active_periods, "region", 10
        )
        self.assertEqual(region["series"]["nonponded"][1]["values"], (4.0, 8.0))
        self.assertEqual(region["series"]["urban"][1]["values"], (10.0,))
        zone = group_history_response(
            self.connection, self.manifest, self.active_periods, "subbasin", 7
        )
        self.assertEqual((zone["id"], zone["name"], zone["acres"]), (7, "Zone seven", 2.0))
        unassigned = group_history_response(
            self.connection, self.manifest, self.active_periods, "subbasin", -99
        )
        self.assertEqual(unassigned["name"], "Unassigned zone")
        with self.assertRaisesRegex(ValueError, "Unknown selection"):
            group_history_response(
                self.connection, self.manifest, self.active_periods, "region", 999
            )


if __name__ == "__main__":
    unittest.main()
