# Regeneration And Advanced Options

Use this reference when you already have a SQLite snapshot, need the original
commands, or want advanced project/category options. For the recommended
model setup instructions, see [README.md](README.md). For architecture and tests,
see [CONTRIBUTING.md](CONTRIBUTING.md). Keep model inputs, edited project and
presentation settings, snapshots, manifests, standalone HTML, and static-site
exports outside the repository. Keep historical references and temporary
comparisons in separate external folders, away from outputs that may be replaced.

## Files to keep together

- `landuse_viewer_backend.py` — shared build, local-server, and static-export implementation.
- `c2vsim_landuse_explorer_expanded.py` — current-imagery compatibility script; keeps the original build, serve, and export-web commands and exposes current-mode `HTML`.
- `c2vsim_landuse_explorer_naip.py` — historical-NAIP compatibility script; keeps the same commands and exposes historical-mode `HTML`.
- `export_landuse_standalone.py` — compresses a built SQLite snapshot into one HTML file using either template.
- `viewer_renderer.py`, `viewer_assets/base.html`, `viewer_assets/imagery.json`, and `model_configuration.py` — shared viewer rendering and presentation hooks required by both entry points and exporters. Keep both asset files in `viewer_assets/` beside the renderer; paths are resolved relative to the renderer, not the working directory.
- `subbasin_names.json` — DWR name data used only to preserve Bulletin 118 labels when opening older snapshots without configurable zone metadata; new C2VSimFG settings carry explicit zone names.
- This README.

The original legacy build and snapshot-to-HTML export use the Python standard
library. The opt-in iwfm-io reader and one-command project build need the
constrained dependencies in [requirements.txt](requirements.txt) and
[constraints.txt](constraints.txt), installed in an isolated environment.
The retained [requirements-adapter.txt](requirements-adapter.txt) is a
compatibility wrapper for existing install commands. Adapter dependencies have
been verified only on Windows x64 with CPython 3.13.13; other Python versions
and operating systems are unverified. See
[CONTRIBUTING.md](CONTRIBUTING.md) for environment creation, installation,
inventory checks, and dependency-upgrade procedure. On Windows, open
PowerShell in this folder.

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
python .\export_landuse_standalone.py --data $Snapshot --viewer .\c2vsim_landuse_explorer_expanded.py --html (Join-Path $Output 'C2VSimFG_landuse_standalone.html')
python .\export_landuse_standalone.py --data $Snapshot --viewer .\c2vsim_landuse_explorer_naip.py --html (Join-Path $Output 'C2VSimFG_landuse_standalone_naip.html')
```

Exporting reads the database without modifying it. Progress messages report
the records compressed and the final HTML size. Existing HTML outputs at
those paths are replaced; choose new filenames to keep previous exports.

Open either resulting HTML directly in a current Edge, Chrome, or Firefox browser. No Python server, SQLite file, or other accompanying files need to be distributed with it. The aerial imagery needs an internet connection; the land-use data and charts are embedded.

## Rebuild when the model input data changes

Skip this step if you are only regenerating HTML from an existing SQLite snapshot.

Set `$Inputs` to the full path of a model input folder outside the repository.
It must contain one matching file for each of:

- `C2VSimFG_Nodes.dat`
- `C2VSimFG_Elements.dat`
- `C2VSimFG_NonPondedCrop_Area.dat`
- `C2VSimFG_PondedCrop_Area.dat`
- `C2VSimFG_NativeVeg_Area.dat`
- `C2VSimFG_Urban_Area.dat`

The prefixes may differ, but the distinguishing filename portions (Nodes, Elements, NonPondedCrop_Area, and so on) must remain. Each DAT may instead be a ZIP containing one DAT. Do not leave both DAT and ZIP alternatives, or multiple versions of the same input, in the input folder.

The legacy reader expects the four C2VSimFG area-file header fields in order:
`FACT`, `NSP`, `NFQ`, and `DSSFL`. On the documented square-foot model basis,
`FACT=43560` means the inline values are already acres. Use `NFQ=0` for a
nonrepeating time series and leave `DSSFL` blank with a slash-led line such as
`/ DSSFL`. Use the [iwfm-io adapter](#opt-in-reader-and-static-export) for
supported `FACT=1` inputs in square feet. The legacy reader rejects fractional
inputs (`FACT=0`), other factors, recurring timelines, and DSS input.

Zero acreage is valid. The legacy reader rejects negative and nonfinite
acreage in records retained for the snapshot; it does not validate acreage
values in discarded historical records. Both builders reject nonfinite node
coordinates and nonfinite or nonpositive computed element areas before
writing the SQLite database.

For optional zone exploration, also include a verified element-based
ZoneBudget definition, such as `ZBudget_C2VSimFG_GSP_Subbasins.DAT`. Its
filename must contain `ZBudget` or `ZoneDef`. Membership and boundaries come
from those element assignments, not external polygons. Include the zone file
again on each rebuild to preserve the zone mode.

Build one snapshot using either builder; both viewer variants use the same snapshot format:

```powershell
$Inputs = 'C:\Path\To\LegacyLandUseInputs'
python .\c2vsim_landuse_explorer_expanded.py build --input $Inputs --output $Snapshot --start-year 2000 --utm-zone 10
```

This creates or replaces the snapshot at `$Snapshot`. UTM zone 10N is the
existing C2VSimFG default; change the option only if your node coordinates use
a different supported UTM north zone.

Then run the two HTML export commands above. Changing an input file does not automatically update an existing snapshot or HTML.

## Optional: view the SQLite snapshot through Python

```powershell
python .\c2vsim_landuse_explorer_expanded.py serve --output $Snapshot --port 8766
```

Open http://127.0.0.1:8766. For NAIP, use the other script and a separate port:

```powershell
python .\c2vsim_landuse_explorer_naip.py serve --output $Snapshot --port 8767
```

Open http://127.0.0.1:8767. Press Ctrl+C in the corresponding PowerShell window to stop a server. Standalone HTML files do not require these servers.

## Date and data conventions

- The map's display year is the condition on July 1, not a water-year average.
- IWFM input timestamps mark interval ends. For example, `09/30/2024_24:00` ends the interval at midnight starting October 1, 2024.
- A rebuild with start year 2000 retains blocks with normalized endpoints from January 1, 1999 onward. Keeping preceding endpoints helps locate the interval containing January 1, 2000, where charts and CSV start. The first retained endpoint is not necessarily the first endpoint in the original file; neither establishes the beginning of input coverage.
- The legacy build has no verified coverage-start metadata. Before choosing a
  display year, verify that each input source covers January 1 of that year;
  an endpoint later than January 1 is not sufficient evidence by itself.
- The standalone exporter preserves all dates and float32 acreage values stored in the snapshot; it does not replace the time series with July 1 samples.
- Regional totals are calculated from element records in the standalone viewer. Identical acreage vectors are stored once and referenced by compressed indices.
- Imagery year is independent of land-use year. Historical NAIP choices are fixed-year layers; Latest NAIP is an updating USDA service.
- CSV export offers charted series or all individual land-use categories. Dates use inclusive starts and exclusive ends, with blank acreage where a source has no input coverage. The Excel-compatible CSV includes selection identity, subregions, subbasins, crop codes, acres, and percentages. Element IDs are included for element selections; regional exports use their regional identity.
- PNG export includes selection context, units, dates, and the chart legend. Chart colors are tied to categories/groups and stay consistent as visible series change.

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
zone definitions. `subbasin_names.json` supplies that legacy fallback data;
the generated HTML embeds it and makes no network lookup. Rebuild an older
snapshot only to use new ZoneBudget assignments or presentation settings.

Source: https://gis.water.ca.gov/arcgis/rest/services/Geoscientific/i08_B118_CA_GroundwaterBasins/FeatureServer/0 (name records retrieved October 14, 2026; source layer describes basin boundaries current December 9, 2022).

## CSV number formatting (October 15 update)

Exported acreage columns (`acres` and `selected_area_acres`) use two decimal places. Percentages use one decimal place. Blank values for missing coverage remain blank. This formatting applies to charted-series and all-category exports for every selection type, in both viewer variants. Values are rounded only when writing the CSV; the embedded input values, aggregation calculations, map and chart data are unchanged. Consequently, displayed rounded components may not sum exactly to a displayed rounded total.

## Navigation fix October 29 2026

The right-panel Go to suggestions follow Explore by: element IDs in Element mode, subregion numbers in Subregion mode, and configured zone names in the third mode. Type an ID or name to narrow the suggestions, then click Go. Switching modes clears the previous geographic selection. Both imagery modes use the same behavior.

## Opt-In Reader And Static Export

The original scripts default to the legacy C2VSimFG parser: four fixed source
lists, inline `FACT=43560` acreage, and native metre geometry. Prefer the
adapter for verified v4.11 model inputs, including `FACT=1` square-foot values,
and model category configuration. No unsupported adapter input silently falls
back to the legacy reader.

After completing the [main README's environment setup](README.md#set-up-the-viewer-tools-once-per-windows-account),
run this assignment in each new PowerShell session before building or exporting
below. You do not need to activate the environment.

```powershell
$Python = Join-Path $env:LOCALAPPDATA 'IWFM-Land-Use-Viewer/python-env/Scripts/python.exe'
```

For an opt-in build, use the external paths set above. Set `$Model` to the
full path of the model package and `$Inputs` to an external folder for the
optional ZoneBudget file (an empty folder if not using zones). Set
`$Presentation` to the full path of your external category/branding JSON.

```powershell
& $Python .\c2vsim_landuse_explorer_expanded.py build `
	--reader iwfm-io --input $Inputs --output $Snapshot --start-year 2000 --utm-zone 10 `
	--rootzone-main "$Model\Simulation\RootZone\C2VSimFG_RootZone.dat" `
	--preprocessor-main "$Model\Preprocessor\C2VSimFG_Preprocessor.in" `
	--simulation-main "$Model\Simulation\C2VSimFG.in" --model-config $Presentation
```

The NAIP entry point accepts the same build options. `--coverage-start` can
replace simulation `BDT` only when you have verified the actual inclusive
starting instant. It is the lower coverage bound used for each source. The
build rejects a chart start (January 1 of the display start year) earlier than
that bound. Each source still has its own interval endpoints and final coverage.
For arbitrary IWFM inputs, no verified general method has been established
for inferring a source-specific initial coverage boundary from interval
endpoints alone, including whether a source starts later than `BDT`.

A static folder export is different from a standalone HTML file: it needs a
web server and every generated file. It retains histories but precomputes
July 1 maps. Choose a separate external folder for the site:

```powershell
$StaticFolder = Join-Path $Output 'static'
& $Python .\c2vsim_landuse_explorer_expanded.py export-web --output $Snapshot --web-output $StaticFolder
```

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
- `snapshot_directory` is optional and must be new or empty. Omit it for
	temporary intermediates. The command never deletes a user-supplied directory;
	a failed retained build may leave intermediates there for inspection.
- Existing final HTML is protected. `overwrite: true` explicitly permits
	replacement only after successful export. Default no-overwrite publication
	needs filesystem hard-link support, such as NTFS, and fails safely otherwise.
	Choose a new filename rather than overriding protection unintentionally.

Project preflight validates the metadata it accepts, then the adapter validates
full area records during the build. The candidate reader is pinned to 2.18.0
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
