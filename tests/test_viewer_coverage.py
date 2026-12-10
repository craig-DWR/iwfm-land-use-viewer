import unittest

from viewer_coverage import prepare_export_manifest


class ExportCoverageTests(unittest.TestCase):
    def setUp(self):
        self.dates = {
            "ponded": [
                "1989-10-01",
                "1990-10-01",
                "1991-01-01",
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
        self.manifest = {
            "start_year": 1990,
            "last_year": 1993,
            "coverage_end": "1993-10-01",
            "input_reader": {"coverage_start": "1989-10-01T00:00:00"},
            "dates": self.dates,
        }

    def test_unrestricted_export_preserves_all_source_intervals(self):
        result = prepare_export_manifest(self.manifest, None, None)

        self.assertEqual(result["dates"], self.dates)
        self.assertEqual((result["start_year"], result["last_year"]), (1990, 1993))
        self.assertEqual(
            result["snapshot_coverage"]["source_endpoints"],
            self.dates,
        )
        self.assertIsNone(result["export_coverage"]["effective"]["chart_end_exclusive"])

    def test_bounded_export_selects_independent_active_intervals_and_clips_only_chart_end(self):
        result = prepare_export_manifest(self.manifest, 1991, 1992)

        self.assertEqual(
            result["dates"],
            {
                "ponded": ["1991-10-01", "1992-10-01", "1993-10-01"],
                "nonponded": [
                    "1991-09-01",
                    "1992-06-30",
                    "1992-12-15",
                    "1993-06-01",
                ],
                "native": ["1991-12-01", "1992-05-01", "1993-01-01"],
                "urban": ["1991-11-01", "1992-02-01", "1993-02-01"],
            },
        )
        self.assertEqual(
            result["export_coverage"]["effective"],
            {
                "chart_start": "1991-01-01",
                "chart_end_exclusive": "1993-01-01",
                "common_end_exclusive": "1993-01-01",
                "map_display_years": {"start_year": 1991, "end_year": 1992},
            },
        )
        self.assertEqual(
            result["export_coverage"]["sources"]["native"]["first_interval_start"],
            "1990-01-01",
        )
        self.assertEqual(
            result["export_coverage"]["sources"]["ponded"]["first_interval_start"],
            "1991-01-01",
        )
        self.assertEqual(
            result["export_coverage"]["sources"]["native"]["last_included_endpoint"],
            "1993-01-01",
        )
        self.assertEqual(self.manifest["dates"], self.dates)
        self.assertEqual(result["coverage_end"], "1993-01-01")
        self.assertEqual(result["snapshot_coverage"]["common_map_end"], "1993-10-01")
        self.assertEqual(self.manifest["coverage_end"], "1993-10-01")

    def test_start_only_retains_independent_source_tails(self):
        result = prepare_export_manifest(self.manifest, 1992, None)

        self.assertEqual(result["dates"]["ponded"], ["1992-10-01", "1993-10-01", "1994-10-01"])
        self.assertEqual(
            result["dates"]["nonponded"], ["1992-06-30", "1992-12-15", "1993-06-01", "1994-06-01"]
        )
        self.assertEqual(
            result["export_coverage"]["requested"], {"start_year": 1992, "end_year": None}
        )
        self.assertIsNone(result["export_coverage"]["effective"]["chart_end_exclusive"])
        self.assertEqual(result["coverage_end"], self.manifest["coverage_end"])

    def test_end_only_inherits_snapshot_chart_start(self):
        result = prepare_export_manifest(self.manifest, None, 1992)

        self.assertEqual(result["start_year"], 1990)
        self.assertEqual(result["last_year"], 1992)
        self.assertEqual(result["dates"]["ponded"][0], "1990-10-01")
        self.assertEqual(result["export_coverage"]["effective"]["chart_start"], "1990-01-01")
        self.assertEqual(
            result["export_coverage"]["effective"]["chart_end_exclusive"],
            "1993-01-01",
        )

    def test_rejects_reversed_unsupported_and_out_of_coverage_periods(self):
        for start_year, end_year, message in (
            (1992, 1991, "after end year"),
            (1989, 1991, "outside snapshot map coverage"),
            (1991, 1994, "outside snapshot map coverage"),
        ):
            with self.subTest(start_year=start_year, end_year=end_year):
                with self.assertRaisesRegex(ValueError, message):
                    prepare_export_manifest(self.manifest, start_year, end_year)

    def test_rejects_an_end_year_with_only_partial_calendar_coverage(self):
        incomplete = dict(self.manifest)
        incomplete["dates"] = {
            **self.dates,
            "ponded": self.dates["ponded"][:-1],
        }

        with self.assertRaisesRegex(ValueError, "full export end year 1993"):
            prepare_export_manifest(incomplete, 1991, 1993)

    def test_rejects_partial_initial_calendar_year(self):
        self.manifest["input_reader"]["coverage_start"] = "1990-10-01T00:00:00"

        with self.assertRaisesRegex(ValueError, "precedes authoritative input coverage"):
            prepare_export_manifest(self.manifest, 1990, None)


if __name__ == "__main__":
    unittest.main()
