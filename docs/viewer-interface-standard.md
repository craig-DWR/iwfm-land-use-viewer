# IWFM Input Viewer Interface Standard

| Property | Value |
|---|---|
| Interface standard version | 1.0 |
| Design approval date | December 5, 2026 |
| Status | Approved design direction; implementation and visual verification pending |
| Initial applications | IWFM land use viewer and IWFM diversion viewer |
| Intended applicability | Future IWFM input viewers, including models other than C2VSimFG |

This specification defines an approved design direction. It does not assert
that either existing viewer conforms to the standard. Interface standard
version is distinct from viewer software versions, model dataset versions, and
configuration schema versions; record and report those separately.

## 1. Objectives and conventions

The standard aims to:

- Establish a coherent visual and interaction identity across IWFM input
  viewers.
- Support groundwater modelers, technical reviewers, and users with varying
  levels of IWFM expertise.
- Preserve meaningful differences between viewer-specific functionality.
- Make routine presentation revisions inexpensive and straightforward.
- Support consistent, interpretable charts and exports.
- Maintain accessible, understandable interactions.
- Preserve standalone HTML distribution.
- Avoid unnecessary coupling between independently maintained viewer
  repositories.

This document distinguishes:

- **Approved common conventions:** shared requirements and initial design
  values in this specification.
- **Recommended conventions:** shared capabilities or patterns that are
  preferred where appropriate.
- **Viewer-specific options:** behavior or presentation retained because the
  viewer has a distinct technical purpose.
- **Implementation details:** values or techniques that remain open until
  implementation and verification.

Approval of a design direction does not mean that implementation, conformance,
or accessibility has been verified.

## 2. Visual identity

The following palette is approved as the initial set of shared semantic
colors. These values may be revised through review; they are not permanently
fixed constants.

| Semantic role | Initial value |
|---|---|
| Header background | `#14394A` |
| Header title | `#FFFFFF` |
| Header secondary text | `#D2E5EC` |
| Primary text | `#182836` |
| Secondary text | `#49616C` |
| Page background | `#F3F6F8` |
| Panel background | `#FFFFFF` |
| Panel borders | `#CCD5DB` |
| Button background | `#E6EEF2` |
| Active control background | `#D3E9EE` |
| Keyboard focus | `#247AA5` |

Initial typography and spacing values:

| Property | Initial value |
|---|---|
| Font family | `system-ui, Arial, sans-serif` |
| Base font size | 14 px |
| Base line height | 1.45 |
| Header title | 18 px, semibold |
| Panel headings | 18 px, semibold |
| Subheadings | 14 px, semibold |
| Secondary text | 12–13 px |
| Chart tick labels | 11 px |
| Panel padding | 16 px |
| Control corner radius | 5 px |
| Input padding | 8 px |
| Button padding | 7 px vertical, 10 px horizontal |

Provide consistent hover, active, disabled, and keyboard-focus states. Do not
invent additional exact design values where none have been approved; resolve
them through implementation and visual testing.

## 3. Layout and information hierarchy

Use a three-panel desktop arrangement:

1. **Explore and configure** — selection controls, filters, map appearance, and
   viewer-specific options.
2. **Map** — model geography, navigation, selection, legends, and contextual
   layers.
3. **Details** — selection information, charts, values, exports,
   interpretation, and help.

Panel widths may vary by viewer while maintaining a coherent layout. Provide
responsive behavior for narrower browser windows. Support narrow-screen
usability without making phone optimization the primary development objective.
Use consistent control labels, grouping, expandable sections, and spacing, but
do not require identical controls for viewers with different technical
purposes.

Exact responsive breakpoints, panel widths, and additional layout dimensions
remain implementation details to determine and verify. Make them configurable
where practical.

## 4. Header and dataset identification

Use a consistent header identifying:

- Model name and viewer purpose, such as C2VSimFG diversion inputs.
- Model dataset version and relevant development or release status.
- Input data coverage.

Provide an expandable **About this viewer and dataset** section containing,
where applicable:

- Model name and dataset identifier.
- Dataset development or release status.
- Actual input coverage and relevant temporal conventions.
- Viewer software version.
- Interface standard version.
- Build date and source revision.
- Repository and documentation links.
- Applicable limitations.

Derive coverage from verified inputs and configuration; do not hard-code an
assumed common period across datasets. Retain detailed input hashes in build
provenance records rather than requiring them in the normal interface. Supply
model names and metadata through configuration rather than hard-coding
C2VSimFG throughout the implementation.

## 5. Map symbology

Use these approved initial conventions for geographic boundaries:

| Feature | Color | Width | Line style | Halo | Default |
|---|---|---:|---|---|---|
| Model domain | `#182836` | 3 px | Solid | White | On |
| Subregion boundaries | `#14394A` | 2 px | Dashed, 8/5 px starting pattern | White | On |
| Subbasin boundaries | `#DA8BE8` | 2.5 px | Solid | `#182836` | Off |
| Model element edges | `#758A90` | 0.7 px | Solid | None | Zoom-dependent |

The orchid subbasin color replaces the earlier gold proposal. Gold is not the
standard subbasin color.

Use contrasting halos where appropriate to maintain visibility on aerial
imagery and light basemaps. Halo thickness, opacity, detailed mesh visibility
thresholds, and drawing order remain implementation details to verify against
representative maps.

Use consistent terminology for model domain, subregion, subbasin, and element
edge controls. Disable or omit unavailable geographic layers appropriately.
Viewer-specific layers may use their own semantic styles.

## 6. Selection and comparison

Use these approved initial semantic colors:

| Role | Color |
|---|---|
| Primary selection | `#0072B2` |
| Comparison selection | `#D55E00` |
| Hovered or inspected feature | `#164F68` |

Distinguish primary and comparison selections with labels and visual
characteristics in addition to color. Use solid primary chart lines and dashed
comparison chart lines as the initial comparison convention. Use suitable
outline or halo treatments for selected geographic features.

The diversion viewer may retain `#9CA3AF` for its viewer-specific gray
no-surface-water-assignment layer. Do not describe that layer as identifying
groundwater pumping or groundwater dependence. Do not replace land-use
crop-category colors with the semantic selection palette; they encode different
information.

Provide a clearly identifiable current selection, appropriate geographic
context, and explicit zoom-to-selection functionality. Retain
viewer-specific selection semantics.

## 7. Map navigation, appearance, and basemaps

Standard map navigation tools are:

- Zoom in.
- Zoom out.
- Reset to model extent.
- Zoom window.

Use consistent symbols, ordering, descriptive accessible names, and keyboard
focus. Box selection is viewer-specific and should be offered only where
technically meaningful.

Provide an identifiable **Map appearance** panel with common boundary
terminology and applicable viewer-specific layers. Basemap conventions:

- Aerial imagery: standard capability.
- Plain background or no basemap: standard capability.
- Light reference map: recommended.
- Historical NAIP imagery: optional viewer-specific capability.
- Appropriate attribution: required.
- Understandable imagery failure feedback: required.

Prefer a common primary aerial imagery source where practical, but do not
mandate identical imagery providers or mapping libraries. The land use viewer
may retain its custom canvas implementation and the diversion viewer may
retain Leaflet; a mapping technology replacement is not required merely to
achieve interface consistency.

Provide clear map legends for meaningful displayed symbology, including
applicable viewer-specific features and selection roles.

## 8. Chart presentation

Standardize chart typography and axis appearance, readable numeric tick
intervals, explicit units in axis titles or labels, subtle gridlines, and
consistent legend presentation. Provide hover cursor and associated value
feedback, plus a fixed chart readout below the plot. Clearly identify primary
and comparison series where applicable. Use appropriate number and date
formatting, and distinguish missing values from zero.

Retain chart types and time conventions appropriate to the underlying input
data. Examples include land use input intervals and stepped series, monthly
diversion input series, and complete October–September water-year totals. Do
not change temporal interpretation, aggregation, units, or underlying
calculations to achieve visual consistency.

Exact chart margins, heights, gridline colors, tick algorithms, and line widths
beyond approved conventions remain implementation details requiring visual
verification.

## 9. Exports

Time-series viewers should provide **Download CSV** and **Save chart (PNG)**.
CSV exports should use:

- UTF-8 with BOM.
- Consistent escaping and quoting.
- Valid rectangular tables.
- ISO `YYYY-MM-DD` calendar dates where applicable.
- Explicit water-year fields where applicable.
- Explicit units.
- Dataset identity and viewer software version.
- Relevant selection identity and temporal coverage.
- Appropriate numeric precision and clear handling of missing values.

Do not use non-tabular comment rows for metadata.

Use this common filename pattern:

`<model>_<dataset>_<viewer>_<selection>_<content>.<ext>`

Examples:

- `C2VSimFG_v2_0_diversion_32_monthly.csv`
- `C2VSimFG_v1_5_landuse_Kaweah_chart.png`

Preserve unambiguous record identities in filenames and exports, explicitly
differentiating diversion IDs from bypass time-series column identifiers.
Use 1440 px as the initial PNG export width. Exported chart images should
include chart title, selection identity, dataset information, period, units,
and legend. Viewer-specific export columns and content are permitted.

## 10. Help, technical interpretation, and accessibility

Use this common help structure as applicable:

- About this viewer and dataset.
- About these values.
- Help.
- Technical input specifications.

Clearly explain underlying model input data, applicable limitations, and the
meaning of displayed quantities. Describe viewer-specific selection and
filtering semantics. For example, a land use viewer summarizes selected
geographic areas, while a diversion viewer subbasin filter identifies supplies
associated with elements in the selected area; it does not apportion the
complete diversion input series to that area.

Accessibility requirements include:

- Descriptive accessible control names.
- Visible keyboard focus.
- Keyboard-operable selection controls.
- Meaningful status and error messages.
- Sufficient visual contrast.
- Non-color distinctions where color alone would carry important information.
- Appropriate responsive behavior.
- Clear data and selection descriptions.

Require appropriate visual and interaction testing. Adopting this standard or
palette alone does not establish formal accessibility compliance.

## 11. Standalone distribution and offline behavior

Preserve independently distributable standalone HTML. The approved target is
for generated viewers to remain functional without internet access, except for
online basemaps and explicitly documented external resources. Avoid mandatory
runtime dependencies on remote CDNs where practical. Evaluate embedding or
bundling required application assets into generated HTML, subject to licensing
and redistribution requirements.

Clearly document which resources require internet access and how failures are
communicated. The original diversion viewer currently depends on remotely
loaded Leaflet assets. Offline functionality is a future implementation
objective, not an existing capability.

## 12. Configurable design system

Centralized presentation configuration is a high-priority approved
requirement. Each repository should eventually maintain a small, versioned
design-values asset, provisionally:

`viewer_assets/design_tokens.json`

The implementation must:

- Centralize shared interface colors, typography, spacing, and applicable
  layout dimensions.
- Centralize geographic boundary styles, selection styles, and chart
  presentation values.
- Make CSS, canvas charts, and map rendering consume corresponding shared
  presentation settings.
- Keep model-specific presentation configuration separate from common
  interface styling.
- Avoid scattered hard-coded styling values.
- Support routine color, line-style, typography, and similar changes through
  configuration and rebuilding.
- Avoid requiring changes to IWFM readers or technical processing for ordinary
  presentation revisions.

The exact token schema is not approved. Do not implement or prescribe an
unnecessarily complex configuration framework as part of this specification.
A later acceptance demonstration must show that a shared boundary-color
change can be made through configuration alone, followed by rebuilding and
verification. Retain the ability to adjust the approved design in response to
subsequent reviewer feedback.

## 13. Cross-repository maintenance and versioning

Maintain independently buildable viewer repositories. Do not introduce a third
shared repository, shared runtime dependency, or mandatory common mapping
library at this stage.

Maintain a canonical, versioned interface specification, with synchronized
reviewed copies in participating repositories. The definitive long-term
canonical repository location and synchronization procedure remain to be
agreed. This initial specification serves as the reviewed reference for
subsequent migration work.

Record the implemented interface standard version in each viewer. Review,
version, and synchronize changes to shared conventions deliberately.
Distinguish changes to shared design conventions from viewer-specific
additions.

## 14. Conformance and verification

The following later checks are required to establish implementation
conformance:

- Desktop and narrow-window layout.
- Representative aerial, light, and plain-background maps.
- Boundary visibility and selection differentiation.
- Map navigation and viewer-specific interactions.
- Chart presentation and hover behavior.
- CSV and PNG exports.
- Keyboard operation and focus.
- Accessible control labels and status feedback.
- Offline behavior and imagery failure.
- Configuration-only presentation changes.
- Preservation of technical calculations and data interpretation.

These are future checks; this specification does not claim that they have been
completed.
