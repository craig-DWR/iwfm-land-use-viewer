# Regeneration And Advanced Options

Use this reference when you already have a SQLite snapshot, need the original
commands, or want advanced project/category options. For the recommended
model setup instructions, see [README.md](README.md). For architecture and tests,
see [CONTRIBUTING.md](CONTRIBUTING.md). Keep model inputs, edited project and
presentation settings, snapshots, manifests, standalone HTML, and static-site
exports outside the repository. Keep historical references and temporary
comparisons in separate external folders, away from outputs that may be replaced.

## Files to keep together

### Serve or export an existing SQLite snapshot

Keep the application files below together, along with the snapshot's
`landuse.sqlite` and matching `manifest.json` in their own snapshot folder.
These commands use only the Python standard library, but still need the
application modules and assets. They do not need the original model inputs
or an iwfm-io installation.

- `landuse_viewer_backend.py` — shared build, local-server, and static-export implementation.
- `iwfm_build.py` — supplies command-line build options for the shared command interface, even when you only serve or export. Its third-party reader imports are used only for ingestion.
- `c2vsim_landuse_explorer_expanded.py` — current-imagery compatibility script; keeps the original build, serve, and export-web commands and exposes current-mode `HTML`.
- `c2vsim_landuse_explorer_naip.py` — historical-NAIP compatibility script; keeps the same commands and exposes historical-mode `HTML`.
- `export_landuse_standalone.py` and `viewer_coverage.py` — select the standalone
  coverage and compress a built SQLite snapshot into one HTML file.
- `viewer_provenance.py` and `viewer_publication.py` — validate portable
  provenance and safely publish generated files and static-site directories.
- `viewer_renderer.py`, `viewer_metadata.py`, `viewer_presentation.py`,
  `viewer_assets/base.html`, `viewer_assets/imagery.json`,
  `viewer_assets/design_tokens.json`, `viewer_assets/about_panel.html`,
  `viewer_assets/about_panel.js`, `viewer_assets/canvas_theme.js`, and
  `model_configuration.py` — shared viewer rendering and presentation hooks
  required by both entry points and exporters. Keep these files together;
  asset paths are resolved relative to the renderer, not the working directory.
- `subbasin_names.json` — DWR name data used only to preserve Bulletin 118 labels when opening older snapshots without configurable zone metadata; new C2VSimFG settings carry explicit zone names.

### Build a new snapshot from IWFM inputs

Keep the deployment files above and add `iwfm_input_adapter.py` for ingestion
and `build_viewer.py` for the recommended project-configuration workflow.
Provide the supported model inputs and your project and presentation settings
for that workflow. Install the constrained dependencies in
[requirements.txt](requirements.txt) and [constraints.txt](constraints.txt)
in an isolated environment.
The retained [requirements-adapter.txt](requirements-adapter.txt) is a
compatibility wrapper for existing install commands. Adapter dependencies have
been verified only on Windows x64 with CPython 3.13.13; other Python versions
and operating systems are unverified. See
[CONTRIBUTING.md](CONTRIBUTING.md) for environment creation, installation,
inventory checks, and dependency-upgrade procedure. On Windows, open
PowerShell in this folder.

### Open an already-generated standalone HTML viewer

Open the HTML file directly in a current browser. You do not need Python,
the application files, or an accompanying SQLite database. Online imagery
still needs an internet connection.

## Set External Paths

Run the commands below from the repository root so the script paths work.
Replace the example work folder with your own folder outside the repository.

```powershell
$Work = 'C:\Path\To\ViewerWork'
$Output = Join-Path $Work 'output'
$Snapshot = Join-Path $Output 'landuse_explorer_new'
New-Item -ItemType Directory -Path $Output -Force | Out-Null
```

For an existing snapshot, set `$Snapshot` to its actual full path. For a new
build, choose a different snapshot path if you need to keep the previous one.

## Regenerate HTML from an existing database

The external snapshot folder must contain both `landuse.sqlite` and its
matching `manifest.json`. The standalone exporter does not use its `index.html`.

```powershell
python -S .\export_landuse_standalone.py --data $Snapshot --viewer .\c2vsim_landuse_explorer_expanded.py --html (Join-Path $Output 'landuse_standalone.html')
python -S .\export_landuse_standalone.py --data $Snapshot --viewer .\c2vsim_landuse_explorer_naip.py --html (Join-Path $Output 'landuse_standalone_naip.html')
```

Exporting reads the database without modifying it. Progress messages report
the records compressed and the final HTML size. New exports refuse existing
HTML or provenance sidecars. Use `--overwrite` only when replacing both is
intended; the new pair is validated before publication and ordinary failures
attempt to restore the prior pair. The sidecar is useful for review but is not
required to open or distribute the standalone HTML.
Pass `--keep-backup` together with `--overwrite` to retain the previous HTML
and sidecar; the command reports each retained path. Without it, successful
overwrites remove their backups after verification.
Optional `--dataset-config` and `--design-tokens` arguments can supply a
validated dataset declaration and a complete presentation-token asset when
exporting an existing snapshot. The same optional overrides are available for
`serve` and `export-web`; they affect the viewer and returned/exported
manifest, not the snapshot database or on-disk manifest.

For a recent-history viewer that retains the latest available model inputs,
usually specify only a start year. For example, this starts the chart on
January 1, 2015 and retains each source's actual ending date:

```powershell
python -S .\export_landuse_standalone.py --data $Snapshot --viewer .\c2vsim_landuse_explorer_expanded.py --html (Join-Path $Output 'landuse_2015-onward.html') --export-start-year 2015
```

Specify an end year only when you want to stop after a complete calendar year.
For example, this creates a 2015–2023 viewer from the same snapshot:

```powershell
python -S .\export_landuse_standalone.py --data $Snapshot --viewer .\c2vsim_landuse_explorer_expanded.py --html (Join-Path $Output 'landuse_2015-2023.html') --export-start-year 2015 --export-end-year 2023
```

The start bound begins chart inspection on January 1 of that year. The end
bound includes December 31 and uses January 1 of the following year as an
exclusive chart/download boundary. Each source must cover the requested
calendar period; an unsupported, reversed, or incomplete period fails with an
error instead of being expanded or truncated. The exporter retains the source
value active at the start and the boundary value needed through the end, while
preserving each original IWFM interval endpoint and its stored float32 values.
Chart inspection and the existing CSV/PNG actions are limited to the effective
viewer period. The source snapshot is opened read-only and is unchanged.
For the accepted C2VSimFG v1.5 reference, a 2015–2024 request is rejected:
nonponded, native, and urban source coverage does not extend through December
31, 2024, even though July 1 maps are available through 2024. A 2015 start-only
export retains those three sources through September 30, 2024 and ponded
coverage through March 31, 2025, without extrapolation.

Either bound may be omitted. An omitted start uses the snapshot's configured
chart start. An omitted end retains each source's independent available tail,
including intervals beyond the last common July 1 map year. With no bounds,
the exporter keeps the existing unrestricted behavior and embeds every stored
source interval.

The same period can be selected in a format-1 or format-2 project file with an
optional top-level `standalone_export_period` object, for example:

```json
"standalone_export_period": {"start_year": 2015, "end_year": 2023}
```

This setting affects only the standalone HTML output. If `snapshot_directory`
is configured, it still retains the complete history available to that build;
later period variants can be exported directly from that snapshot. Existing
project files that omit this object keep their accepted behavior.

Local `serve` and static-site `export-web` continue to expose the full
snapshot; restricted periods are not supported for those deployment forms.
The standalone About panel distinguishes snapshot endpoint coverage from the
viewer chart period and common July 1 map years.
Each standalone export also writes a sibling `<filename>.provenance.json`
record. It identifies the source snapshot and export artifacts, records
verified software and template facts, and marks original-input verification
unavailable for snapshot-only exports. Existing snapshots without build
provenance remain exportable and are labeled as such.
In standalone metadata, `snapshot_coverage.common_map_end` is the snapshot's
original exclusive common endpoint. The viewer's `coverage_end` is the
exclusive common endpoint after applying any end bound. It is not necessarily
the end of each charted source. `export_coverage.effective.chart_end_exclusive`
is set only when an end year was explicitly requested.

Open either resulting HTML directly in a current Edge, Chrome, or Firefox browser. No Python server, SQLite file, or other accompanying files need to be distributed with it. The aerial imagery needs an internet connection; the land-use data and charts are embedded.

## Build a snapshot from IWFM inputs

New builds use iwfm-io; the former legacy area-file parser is not part of the
maintained application. The recommended workflow uses a copied project
configuration, such as [examples/svsim-project.json](examples/svsim-project.json),
with its matching presentation file. Edit the input paths, supported model
metadata, selected display start year, and output name before building:

```powershell
$Python = Join-Path $env:LOCALAPPDATA 'IWFM-Land-Use-Viewer/python-env/Scripts/python.exe'
$Project = Join-Path $Work 'project.json'
& $Python .\build_viewer.py --config $Project
```

The project file resolves relative paths from its own folder. It selects the
adapter and requires root-zone and preprocessor main inputs, a presentation
configuration, explicit map coordinates and units, and a display start year.
Supply simulation main input or an independently verified `coverage_start`.
The coverage start must be at or before January 1 of the display year. The
adapter retains each source's own intervals and coverage; it does not treat
missing input as zero.

To retain comprehensive snapshot history within the existing storage rules,
set `map.start_year` to the earliest full display year whose January 1 is on
or after the authoritative coverage start and whose July 1 is covered by
every source. For example, choose 1974 for an October 1, 1973 authoritative
start if all sources cover July 1, 1974. The builder can retain eligible
initial partial-year endpoints subject to its cutoff (January 1 of the year
before `map.start_year`) and authoritative coverage rules; it does not claim
to retain original input records earlier than the model's authoritative
coverage. A retained endpoint does not establish coverage before that start,
and the viewer does not offer a full calendar-year chart for the initial
partial year.

Project format 1 remains supported with its existing path behavior. Format 2
adds an optional `inputs.model_directory`; when present, model input paths are
relative to that directory, while the model directory, dataset declaration,
presentation configuration, optional design-token file, and output path are
relative to the project JSON. Format 2 requires a separate versioned dataset
declaration. The tracked
[SVSim format-2 example](examples/svsim-project-v2.json) and
[dataset declaration](examples/svsim-dataset.json) contain only illustrative
metadata and placeholder input paths. Dataset identity and status are
owner-declared, not independently verified. A declaration may also include
`figure_note` and `geographic_qualification`: the latter accepts `about` and
`legend` text, plus optional `figure` text. These owner-supplied descriptions
appear in About, the applicable boundary disclosure, or the technical figure;
they do not verify a geographic assignment or change geometry, acreage, or
input coverage. Use `figure_note` for explicit, publication-oriented dataset
qualifications needed to interpret a technical figure. The PNG does not copy
dataset status or `status_note` automatically; both remain available in About
and CSV metadata. Review these declarations before sharing a viewer. An
optional design-token file may use either complete version-1 structure: the
original boundary fields (`map_boundary`, `boundary_width_px`, and
`boundary_halo_width_px`) or the expanded domain-boundary fields. The original
form resolves its domain outline from those existing values; the exact file
SHA-256 remains tied to the unmodified asset while effective viewer settings
include the resolved values.
Partial, hybrid, and unknown token settings are rejected. The default token
asset is used when no override is specified.
Both project formats also accept the optional
`standalone_export_period` object. Supply at least one integer year; do not
use `null` for the object or a bound. Omitted bounds inherit the snapshot's
chart start and independent source tails, respectively; the format-2 example
shows a bounded standalone export. Omit the object to preserve unrestricted
standalone output.

For a direct adapter build, use the explicit IWFM input paths and configuration
on either compatibility entry point. Configured builds are recommended,
especially for non-C2VSimFG models:

```powershell
$Model = 'C:\Path\To\IWFMModel'
$Inputs = 'C:\Path\To\OptionalZoneDefinition'
$Presentation = 'C:\Path\To\project-presentation.json'
& $Python .\c2vsim_landuse_explorer_expanded.py build `
    --reader iwfm-io --input $Inputs --output $Snapshot --start-year 2000 --utm-zone 10 `
    --rootzone-main "$Model\Simulation\RootZone\RootZone.dat" `
    --preprocessor-main "$Model\Preprocessor\Preprocessor.in" `
    --simulation-main "$Model\Simulation\Simulation.in" --model-config $Presentation
```

Use verified paths, model units, coordinates, and zone definitions; the
example C2VSimFG-oriented `--start-year` and `--utm-zone` values above are not
universal defaults. Currently supported input conventions are restricted to
root-zone format 4.11, NAD83/GRS80 UTM north coordinates in metres, supported
square-foot area factors, and inline nonrecurring time series. DSS, repeating
timelines, element-area fractions, other factors, formats, and projections are
not supported. Zero acreage is valid; negative or nonfinite acreage is
rejected. Invalid node coordinates and nonfinite or nonpositive computed
element areas are rejected.

Direct adapter builds without `--model-config` remain temporarily for
C2VSimFG compatibility only; they require all four C2VSimFG land-use
components and retain its category aliases and defaults. This is not a generic
IWFM mode. Use a project configuration for other models.

An optional verified horizontal ZoneBudget definition provides subbasin
exploration. Zone membership comes from its element assignments, not external
polygons. The reader's strict parsing validates the individual inputs;
viewer-specific checks still reconcile dates and validate cross-file
relationships, geometry, and zone assignments.

`--reader legacy` is retained only to report an actionable migration message;
it does not build snapshots. For historical reproducibility, see the separate
revision instructions below. Existing snapshots remain usable by both viewer
variants and both imagery modes:

```powershell
python -S .\c2vsim_landuse_explorer_expanded.py serve --output $Snapshot --port 8766
python -S .\c2vsim_landuse_explorer_naip.py serve --output $Snapshot --port 8767
```

Open http://127.0.0.1:8766 and http://127.0.0.1:8767 in separate browser tabs.
Press Ctrl+C in each PowerShell window to stop its server. Serving these
snapshots requires no adapter dependency or original model inputs. Static-site
export likewise reads the SQLite snapshot:

```powershell
$StaticFolder = Join-Path $Output 'static'
python -S .\c2vsim_landuse_explorer_expanded.py export-web --output $Snapshot --web-output $StaticFolder
```

Changing an input file does not update an existing snapshot or HTML. Build a
new snapshot first, then export from it.

## Reproduce the legacy reader historically

The last accepted fully maintained legacy workflow is revision
`5181b70cf42110ca129fd9eb235d3f9ba38eb3fa`. To keep the current checkout
untouched, create a separate detached worktree from that revision and follow
the regeneration instructions committed there:

```powershell
$HistoricalCheckout = 'C:\Path\To\iwfm-land-use-viewer-legacy-5181b70'
git worktree add --detach $HistoricalCheckout 5181b70cf42110ca129fd9eb235d3f9ba38eb3fa
Set-Location $HistoricalCheckout
```

Use the historical checkout's `README.md` and
`README_landuse_regeneration.md` for its supported legacy inputs and commands.
Keep historical inputs, snapshots, and outputs separate from current builds.
Revision `5181b70...` includes the accepted iwfm-io 2.18.0 implementation and
LU-08 corrections as well as the legacy parser; it is the historical
reproduction point, not a supported current build path.

## Date and data conventions

- The map's display year is the condition on July 1, not a water-year average.
- IWFM input timestamps mark interval ends. For example, `09/30/2024_24:00` ends the interval at midnight starting October 1, 2024.
- A rebuild with start year 2000 retains blocks with normalized endpoints from January 1, 1999 onward. Keeping preceding endpoints helps locate the interval containing January 1, 2000, where charts and CSV start. The first retained endpoint is not necessarily the first endpoint in the original file; neither establishes the beginning of input coverage.
- Adapter builds require simulation `BDT` or an independently verified
  `coverage_start` at or before January 1 of the display year. The supplied
  boundary applies to each source; interval endpoints alone do not establish
  a source-specific later start.
- The standalone exporter preserves all dates and float32 acreage values stored in the snapshot; it does not replace the time series with July 1 samples.
- Regional totals are calculated from element records in the standalone viewer. Identical acreage vectors are stored once and referenced by compressed indices.
- Imagery year is independent of land-use year. Historical NAIP choices are fixed-year layers; Latest NAIP is an updating USDA service.
- CSV export offers charted series or all individual land-use categories. Each
  row represents one category over an inclusive-start, exclusive-end chart
  interval. Analytical columns come first, followed by selection identity,
  source-interval detail, and declared dataset/build metadata. Element IDs are
  included for element selections; regional exports include their geographic
  identifiers. Declared geographic interpretation is included in the
  `geographic_qualification_about`, `geographic_qualification_legend`, and
  `geographic_qualification_figure` columns in both CSV scopes. An unavailable
  acreage is blank; a covered zero is `0`.
- CSV numbers retain the precision available to the viewer rather than being
  rounded for display. Text that could be interpreted as a spreadsheet formula
  is left unchanged, but triggers a warning and explicit confirmation before
  download. If opening a flagged CSV in spreadsheet software, import the
  affected columns as text.
- Filenames are portable ASCII names containing the declared model and dataset,
  any configured export prefix, the `landuse` viewer token, selection, export
  content, and (for chart exports) the chart period. The canonical
  `C2VSimFG` model name retains its capitalization.
- PNG export creates a 1440-pixel-wide technical figure with a minimum height
  of 1000 pixels; additional legend rows increase its height. It includes the
  geographic title, model, dataset version, plotted period, selected area,
  and series colors. The footer includes the browser's local export date, any
  explicitly configured figure note, and the applicable geographic
  qualification for a subbasin. A gap note appears when no plotted category
  has data for an interval. If only some categories have data for an interval,
  the footer instead notes that availability varies by category. Both notes
  appear only if both conditions occur. A covered zero is not a gap. The
  image uses the chart's shared renderer without the inspection cursor.

## Quick checks after regenerating

Open both HTML files, select a familiar element, and confirm its geography and values. Check a zone that spans several subregions. Turn rice categories on/off and verify the group color stays consistent. Download a CSV and PNG. If imagery is unavailable, the embedded data should still work; check the aerial-imagery checkbox or choose another imagery source where available.

No model input data or SQLite database is included in this small regeneration kit. Keep your original inputs and snapshot separately.

## C2VSimFG Names And Older Snapshots

New C2VSimFG v1.5 builds use the explicit `zones.names` entries in
[examples/c2vsimfg.json](examples/c2vsimfg.json). They apply to the standard
`C2VSimFG_ZBudget_GWSubbasins.DAT` definition only: each ZID is paired with its
Bulletin 118 code in that file, and the settings map that exact ZID to the DWR
name plus code. The last zone, Suisun Bay, keeps its literal file label. A
different C2VSimFG zone definition needs its own labels; do not reuse this ZID
mapping unless its definition matches.

Older snapshots have no `model_configuration.zones` metadata. The compatibility
renderer still recognizes known Bulletin 118 codes in those manifests and
preserves familiar labels such as North American (5-021.64) and
Unassigned (ZoneBudget -99). This fallback does not affect new configured
zone definitions. `subbasin_names.json` supplies that older-snapshot fallback
data; the generated HTML embeds it and makes no network lookup. Rebuild an older
snapshot only to use new ZoneBudget assignments or presentation settings.

Source: https://gis.water.ca.gov/arcgis/rest/services/Geoscientific/i08_B118_CA_GroundwaterBasins/FeatureServer/0 (name records retrieved October 14, 2026; source layer describes basin boundaries current December 9, 2022).

## CSV columns and numeric precision

The chart CSV starts with `interval_start_inclusive`,
`interval_end_exclusive`, category name and identity, category codes, acres,
percent of selected area, and coverage status. Later columns provide the
selection type and name, `selection_identity`, `selected_element_count`,
subregion and zone identifiers, source intervals, dataset declaration, viewer
coverage, and available software/configuration metadata. Combined chart groups
remain identified as groups; their source intervals are listed separately in
the `source_interval_details_json` column. Selected element IDs are not
repeated on every chart row.

The Element IDs CSV is the authoritative membership record for a selection. It
has one row per selected element, sorted by element ID, with
`selection_identity`, `element_id`, `subregion_id`, the element's zone type,
ID, name and `zone_assignment_status` (`assigned`, `unassigned`, or
`zones_not_configured`), the stored element area, and the same selection and
dataset metadata. It has no date columns and its filename has no period.

`selection_identity` joins the two files. It has the form
`<selection type>:<ID>|elements:<count>|fnv1a64:<16 hexadecimal digits>`, or
`elements|elements:<count>|fnv1a64:...` for multi-element selections. The hash
is a 64-bit FNV-1a value over the dataset ID, selection type and key, and the
sorted unique element IDs, so it does not depend on selection order, chart
dates, or category scope. It is a compact matching label, not a cryptographic
or collision-proof identifier; use the Element IDs CSV to confirm membership.
If the viewer cannot reconcile the mapped members with the reported selection
count, both exports stop with an error rather than writing partial membership.
Both CSVs include the declared `geographic_qualification_about`,
`geographic_qualification_legend`, and `geographic_qualification_figure` text,
as well as the complete dataset `status_note`. Missing declarations are marked
`Not recorded`.

Numeric values use the shortest decimal representation that round-trips to the
viewer value. This preserves the precision available from the snapshot,
including decoded float32 acreage values; it does not add precision that the
stored values do not contain. `coverage_status` distinguishes `covered_zero`
from `unavailable`, and unavailable acreage is blank. The percentage uses the
selected-area denominator and is serialized from the unrounded values.

CSV text fields are quoted, but quoting does not prevent spreadsheet formula
interpretation. If a text value begins with a formula-risk character, the
viewer identifies the affected columns and asks before creating the file.
Confirmation preserves the original text; cancellation creates no download.
Import potentially flagged columns as text when opening the file in spreadsheet
software.

Filenames include the declared model and dataset, the canonical `landuse`
viewer token, geographic selection, export content (charted categories, all
categories, element IDs, or technical figure), and, for chart exports, the
chart period. Zone selections use the configured zone term, ID, and name, for
example `subbasin-42-kings-5-022-08`; selections of more than ten elements use
the count and the first 12 digits of the selection hash. A configured
`export_filename_prefix` remains a leading custom-name component whenever it
is supplied; the viewer does not remove a prefix because it repeats model,
dataset, or viewer words. The canonical `C2VSimFG` model token keeps its
capitalization; other filename components use lowercase ASCII. Unsafe
characters are replaced with hyphens. Chart filenames use the inclusive first and last selected
month (`YYYY-MM-to-YYYY-MM`) when both boundaries align with months; otherwise
they use the inclusive ISO dates (`YYYY-MM-DD-to-YYYY-MM-DD`). CSV date columns
retain their original interval-start-inclusive and end-exclusive convention.

PNG figures are 1440 pixels wide and at least 1000 pixels high. Long legends
increase the height and use multiple columns where space permits. The figure
contains a geographic title, the declared model, dataset version and plotted
period (month wording when the period starts and ends on month boundaries),
the selected area, a rounded acreage axis, and every plotted category. When
plotted series begin or end on different dates, a note states those dates. The
footer records the declared dataset status, distinguishes unavailable coverage
from covered zero, and gives the export date. The map date is not included
because the figure shows the chart period. Source coverage remains independent;
the figure does not imply a shared endpoint or extrapolate values. It uses the
same chart painter and category colors as the viewer, without exporting a
temporary tooltip or cursor.

## Navigation fix October 29 2026

The right-panel Go to suggestions follow Explore by: element IDs in Element mode, subregion numbers in Subregion mode, and configured zone names in the third mode. Type an ID or name to narrow the suggestions, then click Go. Switching modes clears the previous geographic selection. Both imagery modes use the same behavior.

## Project Settings And Output Safety

The one-command project schema is demonstrated by [examples/svsim-project.json](examples/svsim-project.json).
Its paths resolve relative to the JSON, not the launch directory. Required
fields are `version: 1`, `reader: iwfm-io`, input mains, a presentation-config
reference, `map.start_year`, explicit coordinates/units, imagery mode, and
`output_html`. Supply simulation `BDT` or explicit `coverage_start`.

- Supported coordinates are NAD83/GRS80 UTM north in metres, zone 1-60.
	The command trusts the declaration; verify it from model/GIS documentation.
- Model area units must be square feet. Preprocessor `UNITLTOU=FEET` and
	`FACTLTOU=1` establish them. Node factor must be near 3.28084, allowing the
	checked 3.2808 within tolerance 0.0001. Area factors are 1 or 43560.
- Imagery is `current` or `historical-naip`; historical mode defaults to NAIP
	2022. It changes the available imagery controls, not land-use dates.
- `inputs.zone_definition` is optional. It must be a verified horizontal
	element mapping (`ZEXTENT=1`) in a matching ZBudget/ZoneDef DAT or ZIP.
- `snapshot_directory` is optional and must be new or empty by default. Omit it
  for temporary intermediates. `snapshot_overwrite: true` separately
  authorizes replacement of an existing complete viewer snapshot; it does not
  authorize replacing the HTML. A successful retained snapshot remains
  available if the later viewer export fails.
- `keep_backup: true` retains the previous HTML/sidecar pair and requires
  `overwrite: true`. `snapshot_keep_backup: true` separately retains the
  previous configured snapshot and requires both `snapshot_directory` and
  `snapshot_overwrite: true`. Each setting applies only to its named artifact;
  the command reports retained paths.
- Existing final HTML and its provenance sidecar are protected.
  `overwrite: true` explicitly permits replacing that pair only after a
  successful export. Snapshot replacement requires the separate
  `snapshot_overwrite: true` setting. Default no-overwrite HTML publication
  needs filesystem hard-link support, such as NTFS, and fails safely otherwise.
  Choose a new filename rather than overriding protection unintentionally.
- To replace an existing populated snapshot with the low-level `build` command,
  pass `--overwrite`; the existing snapshot must be complete and valid. New or
  empty snapshot destinations do not need that flag. Add `--keep-backup` only
  with `--overwrite` to retain the prior snapshot. The standalone exporter
  also accepts `--overwrite` for its HTML and sidecar pair, with the same
  optional `--keep-backup` behavior.
- Static `export-web` refuses a populated destination by default. Its
  `--overwrite` option replaces only a site whose viewer ownership record and
  exact generated-file inventory verify; older unmarked sites must be exported
  to a new directory. Use `--keep-backup` with `--overwrite` to retain the prior
  site. Static sites include `export-provenance.json` and explicit unrestricted
  snapshot, chart, source, and map-display coverage metadata.

New snapshot, standalone, and static outputs carry separate provenance
records. A missing build record on an older snapshot is reported as
unavailable rather than inferred. Provenance records avoid absolute paths and
credentials, but user-supplied dataset declarations and file names still need
review before distribution. Snapshot input roles include the mesh, model
mains, active land-use component and acreage files, and any zone definition.
When a project copies its zone file for the build, provenance records the
configured source and verifies that the consumed copy has the same SHA-256.
The snapshot build revision is separate from the revision serving or exporting
that snapshot; modified working trees are identified as such. A matching
artifact hash establishes that the recorded bytes match the file, but does not
authenticate who created the record or independently prove every historical
claim within it. Dataset declarations remain owner-supplied. Same-volume
staging and rollback cover ordinary process failures; they do not guarantee
recovery from power loss, abrupt termination, filesystem-specific failures,
or hostile concurrent changes.

Project preflight validates the metadata it accepts, then the adapter validates
full area records during the build. The reader is pinned to 2.18.0
and remains limited to root-zone 4.11; fractions (`FACT=0`), DSS, recurring
timelines, other factors, formats, and projections are unsupported. Existing
snapshots can still be exported without using this reader.

## Configurable ZoneBudget Zones

`inputs.zone_definition` in project.json names the optional horizontal
ZoneBudget definition. Its path is relative to project.json, like the other
input paths. Put display terminology and optional labels in the separate file
named by `presentation_config`:

```json
{
	"version": 1,
	"categories": {},
	"groups": [],
	"initial_map_category": "nonponded:GR",
	"zones": {
		"singular": "County",
		"plural": "Counties",
		"names": {
			"1": "Colusa County",
			"2": "Glenn County"
		}
	}
}
```

For example, add this property alongside the other inputs in project.json:

```json
"zone_definition": "../Model/ZoneBudget/ZoneDef_Counties.DAT"
```

Use a horizontal ZoneBudget definition (`ZEXTENT=1`) with at most one zone
assignment per model element. The viewer sums acreage for the whole elements
assigned to each zone. It cannot use zones that vary by model layer or split an
element's acreage across geographic boundaries. If your ZoneBudget analysis
uses layers, keep that file and create a separate horizontal definition for
the viewer. You can also omit the zone file and explore by element or model
subregion. A custom type replaces the existing Subbasin option; it does not
add another exploration mode.

Zone IDs in `zones.names` are the ZIDs in that particular definition. Names do
not alter membership, boundaries, or acreage. Explicit configured names take
precedence over nonempty file labels; missing names use the configured type
and ID, such as `County 3` or `Zone 3`. The special `-99` unassigned bucket is
reserved and cannot be configured as a user zone. Unassigned elements remain
available in Element and Subregion modes.

The [C2VSimFG v1.5 presentation example](examples/c2vsimfg.json) includes the
verified ZID-to-Bulletin 118 names for the standard
`C2VSimFG_ZBudget_GWSubbasins.DAT` definition. That file declares the mapping
from each ZID to its code; the names are not inferred from sequential IDs.
The sample's Zone 37 is `5-021.64`, displayed as `North American (5-021.64)`;
Zone 46 is the literal `Suisun Bay`. If you use another C2VSimFG ZoneBudget
definition, update or remove the `zones.names` entries to match that file's
ZIDs, or retain its own descriptive labels. Do not copy the sample mapping to
another definition. Existing projects can keep the familiar labels by adding
the `zones` object to their presentation file. Older snapshots without this
object continue to open; the viewer uses its legacy Bulletin 118 compatibility
mapping for those snapshots. Rebuild to use new ZoneBudget assignments or
presentation settings.

## Category And Branding Configuration

Use [examples/c2vsimfg.json](examples/c2vsimfg.json) for C2VSimFG presets or
[examples/svsim-presentation.json](examples/svsim-presentation.json) for a
minimal SVSim file. The project JSON references this separate schema; it does
not duplicate category settings.

| Setting | Meaning |
|---|---|
| `version` | 1 |
| `categories` | Optional label/color overrides keyed by source/code ID, such as `nonponded:OR`. Colors are six-digit hex values. |
| `groups` | List of unique `group:` IDs, labels, colors, and nonempty unique category-ID members. Groups cannot contain groups. |
| `initial_map_category` | Required existing category or group ID. |
| `chart_toggle` | Optional group binding: `nonpondedgroup`, `rice`, `refuge`, or `native`; each existing control may be bound once. |
| `minimum_members` | Optional selected-member threshold for checkbox grouping; default 1. |
| `partial_label` | Optional label for partial groups; selected count is appended. |
| `model_title` | Optional literal-text browser/page/PNG title. Omit to retain defaults. |
| `export_filename_prefix` | Optional 1-80 ASCII letters/digits/underscores/hyphens, starting with a letter/digit. Paths, dots, spaces, and device names are rejected. |

IDs and acreage columns come from the input reader, never labels or group
names. Missing or conflicting descriptions use neutral labels. Duplicate
display names remain distinct series. Configured CSV category codes are stable
IDs; no-config snapshots retain legacy aliases. Colors affect chart/legend
series, not the existing numerical map ramp.

Without a ZoneBudget mapping, the third mode and its controls/context are hidden
and CSV subbasin values are blank, with the same column schema. With a supplied
mapping, genuinely unassigned elements remain grouped under the reserved
ZoneBudget `-99` label; user settings cannot rename that sentinel.

## Sharing The Build Settings With A Colleague

When someone else will rebuild the viewer, send or identify:

- The link to this viewer repository.
- Your project.json and the presentation file it references.
- The complete model package used, such as its release name and where the
  colleague can obtain it.
- The optional ZoneBudget definition, either included or identified by name
  and source, if the build used zones.
- Which local paths the colleague must change: the three model main files,
  any `zone_definition`, and `output_html` if they want a different location.
- A known crop, element or zone, and year to check after their build.

Keep the settings files alongside the generated HTML so the next rebuild
starts from the same choices.
