import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from viewer_presentation import (
    css_custom_properties,
    load_design_tokens,
    resolve_viewer_presentation,
    validate_design_tokens,
)
from viewer_renderer import render_viewer


class ViewerPresentationTests(unittest.TestCase):
    def test_default_tokens_validate_and_render_as_custom_properties(self):
        tokens = load_design_tokens()
        validate_design_tokens(tokens)

        styles = css_custom_properties(tokens)
        self.assertIn("--colors-map-subbasin:#DA8BE8", styles)
        self.assertIn("--map-subregion-boundary-dash:8px 5px", styles)
        self.assertIn("--spacing-panel-padding:16px", styles)

    def test_token_schema_rejects_missing_unknown_and_unsafe_values(self):
        defaults = load_design_tokens()
        cases = []

        missing_color = copy.deepcopy(defaults)
        del missing_color["colors"]["header_background"]
        cases.append(missing_color)

        unknown_setting = copy.deepcopy(defaults)
        unknown_setting["layout"]["custom_width_px"] = 500
        cases.append(unknown_setting)

        unsafe_font = copy.deepcopy(defaults)
        unsafe_font["typography"]["font_family"] = "Arial; background:url(javascript:1)"
        cases.append(unsafe_font)

        invalid_dash = copy.deepcopy(defaults)
        invalid_dash["map"]["subregion_boundary_dash_px"] = [8, True]
        cases.append(invalid_dash)

        for tokens in cases:
            with self.subTest(tokens=tokens):
                with self.assertRaises(ValueError):
                    validate_design_tokens(tokens)

    def test_token_loader_rejects_duplicate_keys_and_unbounded_integer_values(self):
        tokens = load_design_tokens()
        tokens["typography"]["base_font_px"] = 10**400
        with self.assertRaisesRegex(ValueError, "typography.base_font_px"):
            validate_design_tokens(tokens)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.json"
            path.write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                load_design_tokens(path)

    def test_original_v1_tokens_resolve_boundary_defaults_without_changing_identity(self):
        legacy = copy.deepcopy(load_design_tokens())
        del legacy["colors"]["map_domain_boundary"]
        del legacy["map"]["domain_boundary_width_px"]
        del legacy["map"]["domain_boundary_halo_width_px"]

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy-tokens.json"
            path.write_text(json.dumps(legacy), encoding="utf-8")
            original_bytes = path.read_bytes()
            expected_digest = hashlib.sha256(original_bytes).hexdigest()

            effective = load_design_tokens(path)
            resolved, metadata = resolve_viewer_presentation({}, path)

            self.assertEqual(effective, resolved)
            self.assertEqual(
                effective["colors"]["map_domain_boundary"],
                legacy["colors"]["map_boundary"],
            )
            self.assertEqual(
                effective["map"]["domain_boundary_width_px"],
                legacy["map"]["boundary_width_px"],
            )
            self.assertEqual(
                effective["map"]["domain_boundary_halo_width_px"],
                legacy["map"]["boundary_halo_width_px"],
            )
            self.assertIn("--colors-map-domain-boundary:#14394A", css_custom_properties(legacy))
            self.assertIn("--map-domain-boundary-width:2px", css_custom_properties(legacy))
            self.assertEqual(metadata["design_tokens_sha256"], expected_digest)
            self.assertEqual(path.read_bytes(), original_bytes)
            for imagery in ("current", "historical-naip"):
                with self.subTest(imagery=imagery):
                    html = render_viewer(imagery=imagery, design_tokens=legacy)
                    self.assertIn("--colors-map-domain-boundary:#14394A", html)
                    self.assertIn("--map-domain-boundary-width:2px", html)

            inherited_manifest = {
                "viewer_presentation": {
                    "design_token_schema_version": 1,
                    "design_tokens_sha256": expected_digest,
                    "design_tokens": legacy,
                    "source": "historical snapshot",
                }
            }
            inherited, inherited_metadata = resolve_viewer_presentation(inherited_manifest)

        self.assertEqual(inherited, effective)
        self.assertEqual(inherited_metadata["design_tokens_sha256"], expected_digest)
        self.assertEqual(inherited_metadata["design_tokens"], effective)
        self.assertNotIn(
            "map_domain_boundary",
            inherited_manifest["viewer_presentation"]["design_tokens"]["colors"],
        )

    def test_token_validation_rejects_hybrid_legacy_and_expanded_structures(self):
        legacy = copy.deepcopy(load_design_tokens())
        del legacy["colors"]["map_domain_boundary"]
        del legacy["map"]["domain_boundary_width_px"]
        del legacy["map"]["domain_boundary_halo_width_px"]
        legacy["colors"]["map_domain_boundary"] = "#102030"

        with self.assertRaisesRegex(ValueError, "design-token section 'map'"):
            validate_design_tokens(legacy)

    def test_manifest_records_default_and_explicit_token_sources(self):
        defaults = load_design_tokens()
        tokens, metadata = resolve_viewer_presentation({})
        self.assertEqual(tokens, defaults)
        self.assertEqual(metadata["source"], "default")
        self.assertEqual(metadata["design_token_schema_version"], 1)

        override = copy.deepcopy(defaults)
        override["colors"]["header_background"] = "#102030"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tokens.json"
            path.write_text(json.dumps(override), encoding="utf-8")
            tokens, metadata = resolve_viewer_presentation({}, path)
            expected_digest = hashlib.sha256(path.read_bytes()).hexdigest()

        self.assertEqual(tokens, override)
        self.assertEqual(metadata["source"], "explicit override")
        self.assertEqual(metadata["design_tokens_sha256"], expected_digest)
        self.assertNotEqual(
            metadata["design_tokens_sha256"],
            resolve_viewer_presentation({})[1]["design_tokens_sha256"],
        )

    def test_token_override_reaches_shared_styles_and_canvas_in_both_modes(self):
        tokens = load_design_tokens()
        tokens["colors"]["header_background"] = "#102030"
        tokens["colors"]["map_selection"] = "#204060"
        tokens["map"]["subregion_boundary_dash_px"] = [6, 3]

        for imagery in ("current", "historical-naip"):
            with self.subTest(imagery=imagery):
                html = render_viewer(imagery=imagery, design_tokens=tokens)
                self.assertIn("--colors-header-background:#102030", html)
                self.assertIn("--map-subregion-boundary-dash:6px 3px", html)
                self.assertIn('tokenColor("map-selection")', html)
                self.assertIn('tokenDashPattern("map-subregion-boundary-dash")', html)
                self.assertIn('id="about-panel"', html)
                if imagery == "historical-naip":
                    self.assertIn('id="imageryyear"', html)
                else:
                    self.assertNotIn('id="imageryyear"', html)


if __name__ == "__main__":
    unittest.main()
