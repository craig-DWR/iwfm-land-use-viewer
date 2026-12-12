"""Validate shared presentation tokens and render their browser styles."""

import hashlib
import json
import math
import re
from pathlib import Path

DEFAULT_DESIGN_TOKENS_PATH = Path(__file__).with_name("viewer_assets") / "design_tokens.json"
DESIGN_TOKEN_SCHEMA_VERSION = 1
VIEWER_INTERFACE_STANDARD_VERSION = "1.0"

_SECTIONS = {
    "colors": (
        "header_background",
        "header_title",
        "header_secondary_text",
        "primary_text",
        "secondary_text",
        "page_background",
        "panel_background",
        "panel_border",
        "border_subtle",
        "button_background",
        "button_text",
        "button_hover",
        "active_control_background",
        "keyboard_focus",
        "map_background",
        "map_fill_low",
        "map_fill_high",
        "map_zero",
        "map_element_edge",
        "map_selection",
        "map_hover",
        "map_domain_boundary",
        "map_boundary",
        "map_subbasin",
        "map_subbasin_halo",
        "map_overlay_background",
        "chart_background",
        "chart_grid",
        "chart_baseline",
        "chart_labels",
        "chart_cursor",
        "chart_marker_outline",
        "chart_tooltip_background",
        "status_text",
        "status_error",
    ),
    "typography": (
        "font_family",
        "base_font_px",
        "base_line_height",
        "header_title_px",
        "section_heading_px",
        "secondary_text_px",
        "small_text_px",
        "chart_tick_px",
        "export_title_px",
        "export_meta_px",
        "export_note_px",
    ),
    "spacing": (
        "panel_padding_px",
        "control_radius_px",
        "input_padding_px",
        "button_padding_y_px",
        "button_padding_x_px",
        "panel_gap_px",
        "header_padding_x_px",
        "header_padding_y_px",
    ),
    "layout": (
        "explore_min_width_px",
        "explore_width_px",
        "compact_explore_width_px",
        "map_min_width_px",
        "details_min_width_px",
        "details_width_px",
        "wide_breakpoint_px",
        "narrow_breakpoint_px",
        "header_height_px",
        "map_height_vh",
        "map_min_height_px",
    ),
    "map": (
        "element_edge_width_px",
        "selection_width_px",
        "hover_width_px",
        "selection_halo_width_px",
        "domain_boundary_width_px",
        "domain_boundary_halo_width_px",
        "boundary_width_px",
        "boundary_halo_width_px",
        "subregion_boundary_dash_px",
        "subbasin_boundary_width_px",
        "subbasin_boundary_halo_width_px",
        "legend_width_px",
    ),
    "chart": (
        "series_width_px",
        "cursor_width_px",
        "marker_radius_px",
        "grid_width_px",
    ),
}
_LEGACY_SECTIONS = {
    **_SECTIONS,
    "colors": tuple(key for key in _SECTIONS["colors"] if key != "map_domain_boundary"),
    "map": tuple(
        key
        for key in _SECTIONS["map"]
        if key not in ("domain_boundary_width_px", "domain_boundary_halo_width_px")
    ),
}
_HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
_FONT_FAMILY = re.compile(r"[A-Za-z0-9 ,\"'-]+")
_SHA256 = re.compile(r"[0-9a-f]{64}")


def load_design_tokens(path: Path = DEFAULT_DESIGN_TOKENS_PATH) -> dict:
    """Read a complete versioned token file and reject unsafe CSS values."""
    try:
        settings = json.loads(
            path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_json_object
        )
    except UnicodeDecodeError as error:
        raise ValueError(f"{path.name}: design tokens must be UTF-8 text: {error}") from None
    except json.JSONDecodeError as error:
        raise ValueError(
            f"{path.name}: invalid JSON at line {error.lineno}, column {error.colno}: {error.msg}"
        ) from None
    except ValueError as error:
        raise ValueError(f"{path.name}: {error}") from None
    except OSError as error:
        raise ValueError(f"{path.name}: cannot read design tokens: {error}") from None
    return normalize_design_tokens(settings)


def _is_legacy_design_tokens(settings: dict) -> bool:
    colors = settings.get("colors")
    map_settings = settings.get("map")
    return (
        isinstance(colors, dict)
        and isinstance(map_settings, dict)
        and set(colors) == set(_LEGACY_SECTIONS["colors"])
        and set(map_settings) == set(_LEGACY_SECTIONS["map"])
    )


def validate_design_tokens(settings: object) -> None:
    """Reject missing, unknown, unsafe, or out-of-range presentation values."""
    if not isinstance(settings, dict):
        raise ValueError("design tokens must be a JSON object")
    if set(settings) != {"schema_version", *_SECTIONS}:
        raise ValueError(
            "design tokens require schema_version and colors, typography, "
            "spacing, layout, map, chart"
        )
    schema_version = settings["schema_version"]
    if type(schema_version) is not int or schema_version != DESIGN_TOKEN_SCHEMA_VERSION:
        raise ValueError(f"design token schema_version must be {DESIGN_TOKEN_SCHEMA_VERSION}")

    sections = _LEGACY_SECTIONS if _is_legacy_design_tokens(settings) else _SECTIONS
    for section, keys in sections.items():
        values = settings[section]
        if not isinstance(values, dict) or set(values) != set(keys):
            raise ValueError(f"design-token section {section!r} has missing or unknown values")
        for key, value in values.items():
            if section == "colors":
                valid = isinstance(value, str) and _HEX_COLOR.fullmatch(value) is not None
            elif key == "subregion_boundary_dash_px":
                valid = (
                    isinstance(value, list)
                    and len(value) == 2
                    and all(_valid_number(item, minimum=0, maximum=100) for item in value)
                )
            elif key == "font_family":
                valid = isinstance(value, str) and _FONT_FAMILY.fullmatch(value) is not None
            elif key == "base_line_height":
                valid = _valid_number(value, minimum=1, maximum=2)
            elif key == "map_height_vh":
                valid = _valid_number(value, minimum=25, maximum=90)
            elif section == "layout" and key in (
                "wide_breakpoint_px",
                "narrow_breakpoint_px",
            ):
                valid = _valid_number(value, minimum=320, maximum=2000)
            else:
                valid = _valid_number(value, minimum=0, maximum=2000)
            if not valid:
                raise ValueError(f"design-token value {section}.{key} is invalid")

    layout = settings["layout"]
    if layout["narrow_breakpoint_px"] >= layout["wide_breakpoint_px"]:
        raise ValueError("layout.narrow_breakpoint_px must be below wide_breakpoint_px")
    if layout["explore_min_width_px"] > layout["explore_width_px"]:
        raise ValueError("layout.explore_min_width_px must not exceed explore_width_px")
    if layout["details_min_width_px"] > layout["details_width_px"]:
        raise ValueError("layout.details_min_width_px must not exceed details_width_px")


def normalize_design_tokens(settings: dict) -> dict:
    """Resolve the original v1 boundary tokens to the expanded v1 presentation."""
    validate_design_tokens(settings)
    if not _is_legacy_design_tokens(settings):
        return settings
    return {
        **settings,
        "colors": {
            **settings["colors"],
            "map_domain_boundary": settings["colors"]["map_boundary"],
        },
        "map": {
            **settings["map"],
            "domain_boundary_width_px": settings["map"]["boundary_width_px"],
            "domain_boundary_halo_width_px": settings["map"]["boundary_halo_width_px"],
        },
    }


def _valid_number(value: object, *, minimum: float, maximum: float) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    return minimum < value <= maximum


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def design_tokens_sha256(path: Path) -> str:
    """Identify the exact UTF-8 token asset used for a viewer build."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def css_custom_properties(settings: dict) -> str:
    """Translate validated tokens to CSS custom properties with safe units."""
    settings = normalize_design_tokens(settings)
    declarations = []
    for section, values in settings.items():
        if section == "schema_version":
            continue
        prefix = "type" if section == "typography" else section
        for key, value in values.items():
            name = key.removesuffix("_px").removesuffix("_vh").replace("_", "-")
            if key.endswith("_px"):
                if isinstance(value, list):
                    value = " ".join(f"{item:g}px" for item in value)
                else:
                    value = f"{value:g}px"
            elif key.endswith("_vh"):
                value = f"{value:g}vh"
            elif key == "base_line_height":
                value = f"{value:g}"
            declarations.append(f"--{prefix}-{name}:{value}")
    return ":root{" + ";".join(declarations) + "}"


def viewer_styles(settings: dict) -> str:
    """Build readable CSS overrides for shared viewer and canvas presentation."""
    settings = normalize_design_tokens(settings)
    layout = settings["layout"]
    properties = css_custom_properties(settings)
    return f"""
{properties}
body {{
  display: flex;
  flex-direction: column;
  height: 100vh;
  margin: 0;
  color: var(--colors-primary-text);
  background: var(--colors-page-background);
  font: var(--type-base-font) / var(--type-base-line-height) var(--type-font-family);
}}
header {{
  flex: 0 0 auto;
  position: relative;
  display: flex;
  align-items: baseline;
  gap: var(--spacing-panel-gap);
  box-sizing: border-box;
  min-height: var(--layout-header-height);
  padding: var(--spacing-header-padding-y) var(--spacing-header-padding-x);
  background: var(--colors-header-background);
  color: var(--colors-header-title);
}}
header h1 {{
  margin: 0;
  font-size: var(--type-header-title);
  font-weight: 700;
}}
/* Dataset version, map display years and declared status follow the title. */
#dataset-line {{
  min-width: 0;
  color: var(--colors-header-secondary-text);
  font-size: var(--type-base-font);
  overflow-wrap: anywhere;
}}
#dataset-summary:not(:empty)::after {{
  content: " · ";
}}
#status {{
  color: var(--colors-status-text);
}}
.dataset-status {{
  display: inline-block;
  margin-left: var(--spacing-panel-gap);
  padding: 4px 8px;
  border: 1px solid var(--colors-header-secondary-text);
  border-radius: var(--spacing-control-radius);
  font-size: var(--type-secondary-text);
  line-height: normal;
}}
.dataset-status:empty {{
  display: none;
}}
#about-toggle {{
  flex: 0 0 auto;
  margin: 0 0 0 auto;
  padding: 6px 9px;
  border-color: var(--colors-header-secondary-text);
  background: transparent;
  color: var(--colors-header-title);
  font-size: var(--type-secondary-text);
}}
#about-toggle::before {{
  content: "\\25B8";
  display: inline-block;
  width: 1em;
}}
#about-toggle[aria-expanded="true"]::before {{
  content: "\\25BE";
}}
#about-toggle:hover {{
  background: var(--colors-button-hover);
}}
#about-panel {{
  position: absolute;
  top: calc(100% + var(--spacing-panel-gap));
  right: var(--spacing-header-padding-x);
  z-index: 20;
  box-sizing: border-box;
  width: min(34rem, calc(100vw - 2 * var(--spacing-header-padding-x)));
  max-height: 72vh;
  overflow: auto;
  padding: var(--spacing-panel-padding);
  border: 1px solid var(--colors-panel-border);
  border-radius: var(--spacing-control-radius);
  background: var(--colors-panel-background);
  color: var(--colors-primary-text);
  box-shadow: 0 3px 14px #0003;
}}
#about-panel[hidden] {{
  display: none;
}}
#about-panel h2 {{
  margin: 0 0 var(--spacing-panel-gap);
  font-size: var(--type-section-heading);
}}
#about-panel h3 {{
  margin: var(--spacing-panel-padding) 0 0.25rem;
  color: var(--colors-primary-text);
  font-size: var(--type-base-font);
}}
#about-panel dl {{
  display: grid;
  grid-template-columns: minmax(8rem, 0.8fr) minmax(0, 1.4fr);
  gap: 0.35rem var(--spacing-panel-gap);
  margin: 0;
}}
#about-panel dt {{
  color: var(--colors-secondary-text);
  font-weight: 600;
}}
#about-panel dd {{
  margin: 0;
  overflow-wrap: anywhere;
}}
#about-panel p,
#about-panel li {{
  line-height: var(--type-base-line-height);
}}
#about-panel .about-note {{
  color: var(--colors-secondary-text);
  font-size: var(--type-secondary-text);
}}
#maplegend small {{
  font-size: var(--type-small-text);
}}
#about-source-coverage {{
  margin: var(--spacing-panel-gap) 0;
  padding-left: 1.25rem;
}}
#about-error {{
  color: var(--colors-status-error);
}}
main {{
  display: grid;
  grid-template-columns:
    minmax(var(--layout-explore-min-width), var(--layout-explore-width))
    minmax(var(--layout-map-min-width), 1fr)
    minmax(var(--layout-details-min-width), var(--layout-details-width));
  /* The workspace fills the space left by the rendered header, which may wrap. */
  flex: 1 1 auto;
  min-height: 0;
  height: auto;
}}
aside {{
  padding: var(--spacing-panel-padding);
  background: var(--colors-panel-background);
  border-color: var(--colors-panel-border);
}}
#explore-panel {{
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  min-height: 0;
  overflow: hidden;
}}
#detail {{
  border-left: 1px solid var(--colors-panel-border);
  border-right: 0;
  /* Reserve the scrollbar so a growing value table cannot resize the chart
     under the pointer during inspection. */
  scrollbar-gutter: stable;
}}
#mapwrap {{
  background: var(--colors-map-background);
}}
label,
select,
input,
button {{
  font-family: var(--type-font-family);
}}
select,
input[type="number"],
input[type="text"],
input[type="search"] {{
  padding: var(--spacing-input-padding);
  border: 1px solid var(--colors-panel-border);
  border-radius: var(--spacing-control-radius);
  color: var(--colors-primary-text);
  background: var(--colors-panel-background);
}}
button {{
  padding: var(--spacing-button-padding-y) var(--spacing-button-padding-x);
  border: 1px solid var(--colors-panel-border);
  border-radius: var(--spacing-control-radius);
  background: var(--colors-button-background);
  color: var(--colors-button-text);
  cursor: pointer;
}}
button:hover,
#mapcontrols button:hover {{
  background: var(--colors-button-hover);
}}
#mapcontrols button[aria-pressed="true"] {{
  background: var(--colors-active-control-background);
}}
button:disabled {{
  cursor: default;
  opacity: 0.5;
}}
:focus-visible {{
  outline: 3px solid var(--colors-keyboard-focus);
  outline-offset: 2px;
}}
fieldset,
.panel-options,
#categories details {{
  border-color: var(--colors-border-subtle);
  border-radius: var(--spacing-control-radius);
}}
#primary {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.35rem 0.5rem;
  padding: 0 0 0.45rem;
  border-bottom: 1px solid var(--colors-border-subtle);
  background: var(--colors-panel-background);
}}
#primary label {{
  display: grid;
  gap: 0.15rem;
  min-width: 0;
  margin: 0;
  font-size: var(--type-small-text);
}}
#primary label:last-child {{
  grid-column: 1 / -1;
}}
#primary select {{
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
}}
.geographic-navigation {{
  margin: 0;
  padding: 0 0 0.45rem;
  border-bottom: 1px solid var(--colors-border-subtle);
}}
.geographic-navigation h2 {{
  margin: 0 0 0.3rem;
  font-size: var(--type-base-font);
}}
.geographic-navigation > label {{
  display: grid;
  gap: 0.2rem;
  margin: 0;
  font-size: var(--type-small-text);
  font-weight: 600;
}}
.navigation-entry {{
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  gap: 0.3rem;
}}
.navigation-entry input {{
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
}}
.navigation-entry button,
.category-actions button {{
  margin: 0;
  padding: 0.2rem 0.55rem;
  font-size: var(--type-small-text);
}}
.navigation-entry .navigation-options-toggle {{
  display: grid;
  place-items: center;
  min-width: 2rem;
  padding: 0.2rem;
}}
#gotooptions {{
  position: absolute;
  top: calc(100% + 0.15rem);
  right: 0;
  left: 0;
  z-index: 8;
  box-sizing: border-box;
  max-height: 14rem;
  overflow-y: auto;
  border: 1px solid var(--colors-panel-border);
  border-radius: var(--spacing-control-radius);
  background: var(--colors-panel-background);
  box-shadow: 0 2px 8px #0003;
}}
#gotooptions[hidden] {{
  display: none;
}}
#gotooptions [role="option"] {{
  padding: 0.35rem 0.55rem;
  cursor: pointer;
  overflow-wrap: anywhere;
}}
#gotooptions [role="option"][aria-selected="true"],
#gotooptions [role="option"]:hover {{
  background: var(--colors-active-control-background);
}}
#navigation-status {{
  min-height: 0;
  margin: 0.2rem 0 0;
  color: var(--colors-status-error);
  font-size: var(--type-small-text);
}}
#navigation-status:empty {{
  display: none;
}}
.compact-check {{
  margin: 0;
  font-size: var(--type-small-text);
}}
#chartoptions {{
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-height: 0;
  margin: 0;
  padding: 0.45rem;
}}
#chartoptions > summary {{
  margin: -0.15rem 0 0.35rem;
}}
#chartoptions fieldset {{
  margin: 0 0 0.35rem;
  padding: 0.3rem 0.45rem;
}}
#chartoptions fieldset label,
#categories label {{
  margin: 0.15rem 0;
  font-size: var(--type-small-text);
}}
#chartoptions > label {{
  margin: 0 0 0.15rem;
  font-size: var(--type-small-text);
}}
#categorySearch {{
  box-sizing: border-box;
  width: 100%;
  margin-top: 0.15rem;
}}
#categories {{
  flex: 1 1 auto;
  min-height: 4.5rem;
  overflow: auto;
  overscroll-behavior: contain;
}}
#categories details {{
  margin: 0.2rem 0;
  padding: 0.25rem 0.4rem;
}}
#categories summary {{
  font-size: var(--type-small-text);
  font-weight: 600;
}}
.category-actions {{
  display: flex;
  gap: 0.3rem;
  margin-top: 0.25rem;
}}
#maplegendstack {{
  position: absolute;
  left: var(--spacing-panel-gap);
  bottom: calc(var(--spacing-panel-gap) + 12px);
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.35rem;
  width: min(calc(var(--map-legend-width) + 24px), calc(100% - 24px));
  pointer-events: none;
}}
#maplegend,
#geographiclegend {{
  box-sizing: border-box;
  max-width: 100%;
  padding: 0.5rem 0.65rem;
  border: 1px solid var(--colors-panel-border);
  border-radius: var(--spacing-control-radius);
  background: var(--colors-map-overlay-background);
  color: var(--colors-primary-text);
  box-shadow: 0 2px 8px #0003;
  font-size: var(--type-small-text);
  pointer-events: auto;
}}
#maplegend {{
  bottom: auto;
  left: auto;
  z-index: auto;
  position: relative;
  width: min(var(--map-legend-width), 100%);
}}
#geographiclegend {{
  width: min(var(--map-legend-width), 100%);
}}
#geographiclegend[hidden] {{
  display: none;
}}
.boundary-legend-entry {{
  display: grid;
  grid-template-columns: 2.1rem minmax(0, 1fr);
  align-items: center;
  gap: 0.25rem 0.45rem;
  min-height: 1.35rem;
}}
.boundary-legend-entry + .boundary-legend-entry {{
  margin-top: 0.2rem;
}}
.boundary-legend-entry svg {{
  width: 2.1rem;
  height: 0.75rem;
}}
.boundary-qualification {{
  grid-column: 2;
  min-width: 0;
  color: var(--colors-secondary-text);
}}
.boundary-qualification summary {{
  cursor: pointer;
  font-size: var(--type-small-text);
}}
.boundary-qualification p {{
  margin: 0.2rem 0 0;
  overflow-wrap: anywhere;
}}
#maplegend {{
  width: var(--map-legend-width);
  background: var(--colors-map-overlay-background);
  border-color: var(--colors-panel-border);
  color: var(--colors-primary-text);
}}
#maplegend .ramp {{
  background: linear-gradient(
    90deg,
    var(--colors-map-fill-low),
    var(--colors-map-fill-high)
  );
}}
#tooltip,
#charttip {{
  background: var(--colors-chart-tooltip-background);
  color: var(--colors-primary-text);
  border-color: var(--colors-panel-border);
  border-radius: var(--spacing-control-radius);
}}
#tooltip {{
  max-width: calc(100% - 8px);
  box-sizing: border-box;
  overflow-wrap: anywhere;
}}
#inputdates,
.geography-note,
.export-note,
#exportstatus,
#toolhint,
#selectiontools,
table {{
  color: var(--colors-secondary-text);
  font-size: var(--type-secondary-text);
}}
td,
th {{
  border-bottom-color: var(--colors-border-subtle);
}}
#mapcontrols {{
  background: var(--colors-panel-background);
}}
#mapcontrols button {{
  color: var(--colors-button-text);
}}
#zoomrectangle {{
  border-color: var(--colors-map-selection);
}}
.map-appearance {{
  position: absolute;
  top: var(--spacing-panel-gap);
  right: var(--spacing-panel-gap);
  z-index: 5;
  box-sizing: border-box;
  width: max-content;
  max-width: min(16rem, calc(100% - 1.5rem));
  margin: 0;
  padding: 0;
  border: 1px solid var(--colors-panel-border);
  border-radius: var(--spacing-control-radius);
  background: var(--colors-panel-background);
  box-shadow: 0 1px 5px #0003;
}}
.map-appearance > summary {{
  padding: 0.45rem 0.7rem;
  color: var(--colors-primary-text);
  font-weight: 600;
  cursor: pointer;
}}
.map-appearance[open] {{
  width: min(16rem, calc(100% - 1.5rem));
  padding-bottom: var(--spacing-panel-gap);
}}
.map-appearance[open] > summary {{
  margin-bottom: var(--spacing-panel-gap);
  border-bottom: 1px solid var(--colors-border-subtle);
}}
.map-appearance > label,
.map-appearance > fieldset {{
  margin: 0.35rem 0.7rem;
}}
.map-appearance fieldset {{
  padding: 0.35rem 0.55rem;
}}
.map-appearance fieldset label {{
  display: flex;
  gap: 0.4rem;
  align-items: baseline;
  white-space: normal;
}}
.map-appearance fieldset input {{
  flex: 0 0 auto;
}}
.map-opacity-control {{
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 0.25rem 0.5rem;
  align-items: center;
}}
.map-opacity-control input[type="range"] {{
  grid-column: 1 / -1;
  width: 100%;
  margin: 0;
}}
.map-opacity-control span {{
  color: var(--colors-secondary-text);
  font-size: var(--type-small-text);
}}
#subbasinreference {{
  display: none !important;
}}
.geographic-navigation {{
  margin: var(--spacing-panel-gap) 0;
  padding-bottom: var(--spacing-panel-gap);
  border-bottom: 1px solid var(--colors-border-subtle);
}}
.geographic-navigation h2 {{
  margin: 0 0 0.35rem;
  font-size: var(--type-base-font);
}}
.geographic-navigation label {{
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 0.35rem;
  align-items: center;
  margin: 0;
}}
.geographic-navigation label > span {{
  grid-column: 1 / -1;
  font-weight: 600;
}}
.geographic-navigation input {{
  box-sizing: border-box;
  min-width: 0;
  width: 100%;
}}
#navigation-status {{
  min-height: 0;
  margin: 0.2rem 0 0;
  color: var(--colors-status-error);
  font-size: var(--type-small-text);
}}
#navigation-status:empty {{
  display: none;
}}
#detail > #element {{
  margin: 0 0 0.35rem;
  font-size: var(--type-section-heading);
}}
#detail > #element + #selectioncontext {{
  margin-top: 0;
}}
#selectioncontext {{
  margin: 0 0 0.4rem;
  font-size: var(--type-small-text);
}}
#selectioncontext .selection-geography {{
  margin-top: 0.2rem;
  font-size: var(--type-small-text);
}}
#selectioncontext .selection-geography > summary {{
  color: var(--colors-secondary-text);
  cursor: pointer;
}}
#selectioncontext .selection-geography ul {{
  margin: 0.25rem 0 0;
  padding-left: 1.25rem;
}}
#selectioncontext .selection-geography li + li {{
  margin-top: 0.15rem;
}}
#selectiontools {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem;
  margin-bottom: 0.4rem;
}}
#selectiontools[hidden],
#chart-section [hidden] {{
  display: none !important;
}}
#zoomselection {{
  margin-left: auto;
}}
#chart-section {{
  min-width: 0;
  margin-top: 0.35rem;
  padding-top: 0.4rem;
  border-top: 1px solid var(--colors-border-subtle);
}}
.chart-section-heading {{
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.35rem;
}}
#chart-heading {{
  margin: 0;
  font-size: var(--type-base-font);
}}
#chart-empty {{
  margin: 0.3rem 0;
  padding: 0.5rem 0;
  color: var(--colors-secondary-text);
  font-size: var(--type-secondary-text);
}}
#exportcontrols {{
  position: relative;
  z-index: 2;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem;
  margin: 0;
  padding: 0;
}}
.chart-export-actions {{
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-items: center;
  gap: 0.25rem;
}}
.csv-export-control {{
  position: relative;
}}
#exportcontrols button {{
  margin: 0;
  padding: 0.25rem 0.45rem;
  font-size: var(--type-small-text);
  white-space: nowrap;
}}
/* Keep the scope menu outside the scroll panel's clipping boundary. */
#csv-scope-options {{
  position: fixed;
  top: 0;
  left: 0;
  right: auto;
  z-index: 15;
  display: grid;
  min-width: 13rem;
  max-width: calc(100vw - 1rem);
  box-sizing: border-box;
  gap: 0.2rem;
  padding: 0.35rem;
  border: 1px solid var(--colors-panel-border);
  border-radius: var(--spacing-control-radius);
  background: var(--colors-panel-background);
  box-shadow: 0 2px 8px #0003;
}}
#csv-scope-options button {{
  width: 100%;
  text-align: left;
}}
#exportstatus {{
  flex: 0 0 100%;
  margin: 0;
  color: var(--colors-secondary-text);
  font-size: var(--type-small-text);
}}
#exportstatus:empty {{
  display: none;
}}
#chartwrap {{
  overflow: hidden;
  min-width: 0;
}}
#chart {{
  display: block;
  box-sizing: border-box;
  width: 100%;
  height: clamp(180px, 25vh, 240px);
  border: 1px solid var(--colors-border-subtle);
  border-radius: var(--spacing-control-radius);
  touch-action: pan-y;
}}
#chart:focus-visible {{
  outline-offset: -3px;
}}
#charttip {{
  position: absolute;
  z-index: 4;
  top: 0;
  left: 0;
  width: max-content;
  max-width: min(17rem, calc(100% - 1rem));
  min-height: 0;
  max-height: none;
  overflow: visible;
  padding: 0.3rem 0.45rem;
  border: 1px solid var(--colors-panel-border);
  box-shadow: 0 1px 5px #0003;
  font-size: var(--type-small-text);
  line-height: 1.35;
  pointer-events: none;
}}
#charttip[hidden] {{
  display: none;
}}
.chart-tip-date {{
  display: block;
  white-space: nowrap;
}}
.chart-tip-unit,
.chart-tip-summary {{
  font-weight: 400;
  color: var(--colors-secondary-text);
}}
.chart-tip-summary {{
  display: block;
  max-width: 12rem;
  white-space: normal;
}}
.chart-tip-row {{
  display: flex;
  align-items: center;
  gap: 0.3rem;
  white-space: nowrap;
}}
.chart-tip-name {{
  min-width: 0;
  max-width: 11rem;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.chart-tip-disambiguated {{
  max-width: 7rem;
  white-space: normal;
  overflow-wrap: anywhere;
}}
.chart-tip-value {{
  flex: none;
  margin-left: auto;
  padding-left: 0.6rem;
  font-variant-numeric: tabular-nums;
}}
.chart-series-sample {{
  display: inline-block;
  flex: none;
  width: 1rem;
  height: 3px;
  border-radius: 2px;
  vertical-align: middle;
}}
#legend {{
  margin: 0.35rem 0 0;
  font-size: var(--type-secondary-text);
}}
#legend[hidden] {{
  display: none;
}}
.chart-legend-date {{
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0 0.3rem;
  margin-bottom: 0.2rem;
  color: var(--colors-secondary-text);
}}
.chart-legend-date strong {{
  color: var(--colors-primary-text);
}}
.chart-legend-reset {{
  margin-left: auto;
  padding: 0.05rem 0.45rem;
  font-size: var(--type-small-text);
}}
.chart-value-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: var(--type-small-text);
  color: var(--colors-primary-text);
}}
.chart-value-table th {{
  padding: 0.1rem 0.2rem;
  color: var(--colors-secondary-text);
  font-weight: 600;
  text-align: left;
  vertical-align: bottom;
}}
.chart-value-table td {{
  padding: 0.12rem 0.2rem;
  text-align: left;
  vertical-align: top;
  line-height: 1.3;
}}
.chart-value-table th:first-child,
.chart-value-table td:first-child {{
  padding-left: 0;
}}
.chart-value-table th:last-child,
.chart-value-table td:last-child {{
  padding-right: 0;
}}
.chart-value-table .chart-value-sample {{
  width: 1rem;
}}
.chart-value-table td.chart-value-sample {{
  padding-top: 0.45rem;
}}
.chart-value-table .chart-value-name {{
  overflow-wrap: anywhere;
}}
.chart-value-table .chart-value-name small {{
  color: var(--colors-secondary-text);
  font-size: var(--type-small-text);
}}
.chart-value-table .chart-value-number {{
  width: 1%;
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}}
.chart-value-table th.chart-value-number {{
  white-space: normal;
  min-width: 4.5rem;
}}
.chart-value-unavailable td {{
  color: var(--colors-secondary-text);
}}
#chart-value-notes {{
  margin-top: 0.3rem;
}}
#chart-value-notes[hidden] {{
  display: none;
}}
#chart-value-notes > summary {{
  color: var(--colors-secondary-text);
  font-size: var(--type-secondary-text);
  cursor: pointer;
}}
#chart-value-notes p {{
  margin: 0.25rem 0 0;
  color: var(--colors-secondary-text);
  font-size: var(--type-small-text);
}}
#map-date-values {{
  margin-top: var(--spacing-panel-gap);
}}
#map-date-values > summary {{
  color: var(--colors-secondary-text);
  font-size: var(--type-secondary-text);
  cursor: pointer;
}}
#map-date-values #valuedate {{
  margin: var(--spacing-panel-gap) 0 0.3rem;
  font-size: var(--type-base-font);
}}
#map-date-values table {{
  margin-bottom: var(--spacing-panel-gap);
}}
#detail #inputdates {{
  margin: var(--spacing-panel-gap) 0;
}}
#source-intervals {{
  margin-top: var(--spacing-panel-gap);
}}
#source-intervals > summary {{
  cursor: pointer;
  color: var(--colors-secondary-text);
  font-size: var(--type-secondary-text);
}}
#source-interval-list {{
  margin: 0.35rem 0 0;
  padding-left: 1.25rem;
  font-size: var(--type-small-text);
  overflow-wrap: anywhere;
}}
#source-interval-list li + li {{
  margin-top: 0.25rem;
}}
#map:focus-visible {{
  outline: 3px solid var(--colors-keyboard-focus);
  outline-offset: -3px;
}}
#mapcontrols button[aria-pressed="true"] {{
  box-shadow: inset 0 0 0 2px var(--colors-map-selection);
}}
@media (max-width: {layout["wide_breakpoint_px"]:g}px) {{
  body {{
    display: block;
    height: auto;
  }}
  main {{
    grid-template-columns: minmax(0, var(--layout-compact-explore-width)) minmax(0, 1fr);
    grid-template-rows: minmax(var(--layout-map-height), auto) auto;
    height: auto;
  }}
  #detail {{
    grid-column: 1 / 3;
    border-top: 1px solid var(--colors-panel-border);
    border-left: 0;
  }}
}}
@media (max-width: {layout["narrow_breakpoint_px"]:g}px) {{
  header {{
    flex-wrap: wrap;
  }}
  header h1 {{
    flex: 1 1 60%;
  }}
  #dataset-line {{
    flex: 1 1 100%;
    order: 2;
  }}
  #about-toggle {{
    order: 1;
  }}
  #about-panel {{
    right: var(--spacing-header-padding-x);
    left: var(--spacing-header-padding-x);
    width: auto;
    max-height: 68vh;
  }}
  #about-panel dl {{
    grid-template-columns: minmax(6rem, 0.7fr) minmax(0, 1.3fr);
  }}
  main {{
    display: flex;
    flex-direction: column;
  }}
  aside {{
    border-right: 0;
    border-bottom: 1px solid var(--colors-panel-border);
  }}
  /* Keep the map reachable; the explore panel scrolls instead of collapsing controls. */
  aside:not(#detail) {{
    max-height: 50vh;
    overflow-y: auto;
  }}
  #explore-panel {{
    display: block;
  }}
  #chartoptions[open] {{
    display: flex;
  }}
  #mapwrap {{
    height: var(--layout-map-height);
    min-height: var(--layout-map-min-height);
  }}
  .map-appearance {{
    max-width: calc(100% - 1.5rem);
  }}
  .map-appearance[open] {{
    width: min(16rem, calc(100% - 1.5rem));
  }}
  #chart {{
    height: clamp(200px, 40vh, 300px);
  }}
}}
"""


def presentation_token_asset(
    manifest: dict, design_tokens_path: Path | None = None
) -> tuple[str, Path | None]:
    """Identify the token source used by an export and the file read, if any."""
    if design_tokens_path is not None:
        return "explicit_override", design_tokens_path
    if manifest.get("viewer_presentation") is None:
        return "repository_default", DEFAULT_DESIGN_TOKENS_PATH
    return "snapshot_manifest", None


def resolve_viewer_presentation(
    manifest: dict, design_tokens_path: Path | None = None
) -> tuple[dict, dict]:
    """Return validated tokens and metadata, using current defaults for old snapshots."""
    existing = manifest.get("viewer_presentation")
    token_origin, token_asset = presentation_token_asset(manifest, design_tokens_path)
    if token_asset is not None:
        tokens = load_design_tokens(token_asset)
        digest = design_tokens_sha256(token_asset)
        source = "explicit override" if token_origin == "explicit_override" else "default"
        interface_version = VIEWER_INTERFACE_STANDARD_VERSION
    else:
        if not isinstance(existing, dict):
            raise ValueError("manifest.viewer_presentation must be an object")
        if existing.get("design_token_schema_version") != DESIGN_TOKEN_SCHEMA_VERSION:
            raise ValueError("manifest has an unsupported design-token schema version")
        tokens = normalize_design_tokens(existing.get("design_tokens"))
        digest = existing.get("design_tokens_sha256")
        if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
            raise ValueError("manifest.viewer_presentation has an invalid token SHA-256")
        source = existing.get("source", "snapshot")
        interface_version = existing.get(
            "interface_standard_version", VIEWER_INTERFACE_STANDARD_VERSION
        )
        if not isinstance(source, str) or not isinstance(interface_version, str):
            raise ValueError("manifest.viewer_presentation metadata is invalid")

    metadata = {
        "design_token_schema_version": DESIGN_TOKEN_SCHEMA_VERSION,
        "design_tokens_sha256": digest,
        "design_tokens": tokens,
        "interface_standard_version": interface_version,
        "source": source,
    }
    return tokens, metadata
