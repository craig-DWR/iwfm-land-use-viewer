# Contributing

Write for groundwater modelers who understand IWFM conventions but may not
know Python or this codebase. Prefer straightforward code and small changes.
Keep operational model inputs, personal configurations, environments, and
generated artifacts outside the repository. The [user setup guide](README.md#where-to-keep-each-set-of-files)
and [regeneration examples](README_landuse_regeneration.md#set-external-paths)
show how to separate source, inputs, and outputs.

## Development Standards

Follow [AGENTS.md](AGENTS.md) for repository instructions. The two shared
standards below are unmodified local copies from `craig-DWR/iwfm-diversion-viewer`
at source commit `b97efb8a1a0761b64315aa8b8d3d729742dcd4fc`.
The [development execution protocol](docs/execution-protocol.md) explains
authorized implementation autonomy, package review, verification, and
closeout expectations.

| Local standard | Version | Last change in the source repository |
|---|---|---|
| [Coding and Maintainability Standard](docs/coding-standard.md) | 1.1 | `421e06a8378630be922d7c88ae10b66da91a65c9` |
| [Viewer Interface Standard](docs/viewer-interface-standard.md) | 1.0 | `bd296b9ca9b035dc2b50235e10d9e76d5387dfb8` |

The interface standard sets the approved design direction, not the current
viewer's conformance. Review proposed updates to the shared standards with
the project owner rather than editing either copy independently. The coding
standard does not change the current formatter settings or introduce a lint
gate. The [improvement register](docs/improvement-register.md) tracks proposed
work and cross-viewer coordination.

## How The Viewer Is Built

1. Project JSON supplies verified paths, coordinates, units, map start year,
   imagery mode, and the referenced category/branding configuration.
2. The adapter reads land-use **input** files. Each source keeps its own ordered
   categories and interval-end timestamps; acreage is normalized explicitly.
3. The existing builder writes a SQLite snapshot, manifest, small index, and
   versioned snapshot-build provenance. The source inventory identifies the
   mesh, model mains, active land-use component and acreage files, and zone
   source; a copied zone definition is linked to its configured source by
   measured hash. Element acreage vectors use float32;
   stored regional totals use float64. Geometry uses the existing
   native-metre area denominator, separately from acreage conversion.
4. The standalone exporter embeds geometry and retained time series in HTML
   and writes a matching export-provenance sidecar. The browser sums element
   records for selections and regional views. Imagery stays online; land-use
   data stay embedded.

No IWFM simulation is run. Do not substitute budget-derived areas for the
land-use inputs when checking reader parity.

## Code Map

| Topic | Where To Look |
|---|---|
| Versioned project paths, preflight, complete input-path protection, temporary cleanup | [build_viewer.py](build_viewer.py): `load_project`, `preflight`, `build_project` |
| Ordered categories, v4.11 validation, acreage conversion, missing coverage | [iwfm_input_adapter.py](iwfm_input_adapter.py): `IWFMInputAdapter`, `UnitBasis`, `LandUseSource` |
| Adapter-to-snapshot wiring and stored precision | [iwfm_build.py](iwfm_build.py): `AdapterBuild`, `store_source` |
| Coverage dates, July 1 selection, geometry, SQLite, ZoneBudget membership/aggregation, staged snapshot build, HTTP, and static export | [landuse_viewer_backend.py](landuse_viewer_backend.py): `period_end_for_day`, `reconcile_dates`, `geometry`, `subbasins`, `build`, `serve`, `export_web` |
| Current-imagery compatibility entry point and `HTML` value | [c2vsim_landuse_explorer_expanded.py](c2vsim_landuse_explorer_expanded.py) |
| Historical-NAIP compatibility entry point and `HTML` value | [c2vsim_landuse_explorer_naip.py](c2vsim_landuse_explorer_naip.py) |
| Shared map/chart/selection/CSV/PNG template | [viewer_assets/base.html](viewer_assets/base.html) |
| Current/historical imagery fragments and assembly | [viewer_assets/imagery.json](viewer_assets/imagery.json), [viewer_renderer.py](viewer_renderer.py): `render_viewer` |
| Declared dataset identity and strict shared presentation tokens | [viewer_metadata.py](viewer_metadata.py), [viewer_presentation.py](viewer_presentation.py), [viewer_assets/design_tokens.json](viewer_assets/design_tokens.json) |
| Standalone export-period validation and source-interval selection | [viewer_coverage.py](viewer_coverage.py): `prepare_export_manifest` |
| Portable snapshot/export provenance and artifact identities | [viewer_provenance.py](viewer_provenance.py): versioned records, snapshot validation, privacy-conscious metadata |
| Output path checks, staging, overwrite recovery, and static ownership inventory | [viewer_publication.py](viewer_publication.py): destination validation and publication helpers |
| Dataset-aware header and responsive About panel | [viewer_assets/about_panel.html](viewer_assets/about_panel.html), [viewer_assets/about_panel.js](viewer_assets/about_panel.js), [viewer_presentation.py](viewer_presentation.py): `viewer_styles` |
| Stable IDs, labels/groups/colors, branding, zone terminology/names, compatibility hooks | [model_configuration.py](model_configuration.py): `resolve_configuration`, `resolve_zone_configuration`, `prepare_template` |
| Single-file HTML encoding and browser data API | [export_landuse_standalone.py](export_landuse_standalone.py): `export`, `API` |

The two compatibility entry points pass their imagery choice explicitly to the
shared backend and each expose their own `HTML` value. The standalone exporter
loads either entry point by file path and renders its declared imagery mode
when the shared renderer is available, retaining the `HTML` fallback for older
entry points. Static export uses the corresponding HTML and API insertion
marker. Shared-template comments and whitespace are copied into generated HTML.
Avoid changing those strings in readability-only work, and check both
`current` and `historical-naip` modes after template edits.

New snapshot builds include `snapshot-provenance.json`; standalone exports
write a sibling provenance sidecar, and static exports include
`export-provenance.json`. Historical snapshots without build provenance remain
usable and are reported as unavailable. Output publication is staged and
validated before promotion; overwrite permissions are distinct for project
HTML, retained snapshots, standalone files, and static sites. See the
[regeneration guide](README_landuse_regeneration.md#project-settings-and-output-safety)
for command behavior and its filesystem limitations.

Zone membership is read from at most one horizontal ZoneBudget definition per
build and stays keyed by the existing `subbasin` snapshot/API identifiers.
`model_configuration.py` resolves presentation names and terms; it never
changes membership or acreage. C2VSimFG v1.5's verified Bulletin 118 ZID names
are explicit in its presentation example. The shared HTML has only a narrowly
scoped fallback for snapshots created before configurable zone metadata.

IWFM `24:00` is next-day midnight. Endpoints are exclusive: lookup exactly at an
endpoint moves to the next interval. The caller supplies the first coverage
boundary; area endpoints alone do not establish it. July 1 is a common calendar
query across source schedules, not an average or a resampling of chart history.
Missing coverage must remain distinct from a covered zero.

## Reader Compatibility

The project pins `iwfm-io` 2.18.0, adopted after independent review and
passing hosted CI; LU-05 is closed. Retirement of the legacy input reader was
accepted in L3.4c and passed hosted CI; LU-09 is closed. The
snapshot manifest's `input_reader.version` records the installed distribution
version checked by the adapter. The input contract remains root-zone format
4.11 with inline, nonrecurring acreage on a verified square-foot model basis,
`FACT=1` or
`43560`, and no DSS. See the
[regeneration guide](README_landuse_regeneration.md#project-settings-and-output-safety)
for the supported settings.

The adapter uses the public `iwfm_io.IWFMFileReader` export for supplemental
header and crop-code checks. A public class export does not guarantee that
every method it exposes is a documented stable interface. Project preflight
still uses the private `iwfm_io._tokens` helpers to scan acreage headers and
the final dated endpoint one line at a time. No equivalent public streaming
API has been identified that preserves these checks without loading the full
acreage table.

Simulation, preprocessor, and element reads in adapter setup use explicit
`strict_mode(True)` contexts. So do the adapter's root-zone header and main,
component, crop-code, and acreage reads. The direct node and component reads
in project preflight use the ambient reader mode (strict by default in
2.18.0). Date conversion and the streaming token checks are not controlled
by strict mode. Strict parsing does not establish mesh membership, a verified
unit basis, or the completeness of each acreage interval.

Geometry and ZoneBudget validation remain in the adapter build, outside the
reader's strict parsing contract. Geometry keeps the native-metre acreage
denominator and rejects nonfinite coordinates and nonpositive or nonfinite
areas. Zone validation checks horizontal assignments against the mesh,
rejects undeclared IDs when a declaration table exists, and keeps `-99` for
unassigned elements. Public file readers alone do not enforce those rules.

## Install And Run Tests

The adapter dependencies have been verified only on Windows x64 with CPython
3.13.13. Other Python versions and operating systems are unverified. Ruff's
`py310` target is a formatting/parser setting, not a supported-runtime claim.
From PowerShell in the repository root, choose a new external environment
path for a clean installation:

```powershell
$Environment = Join-Path $env:LOCALAPPDATA 'IWFM-Land-Use-Viewer/python-env'
python -VV
if (Test-Path -LiteralPath $Environment) {
    throw 'Choose an unused environment path for a clean installation.'
}
python -m venv $Environment
```

To reuse an environment, set `$Environment` to its existing path and skip the
creation step. For either path, use that environment's Python to install and
verify the development setup:

```powershell
$Python = Join-Path $Environment 'Scripts/python.exe'
& $Python -VV
& $Python -m pip --version
& $Python -m pip install --only-binary=:all: -r .\requirements.txt -r .\requirements-dev.txt -c .\constraints.txt
& $Python -m pip check
& $Python -m pip freeze --all
& $Python .\.github\scripts\check_ci_environment.py
& $Python -B -m unittest discover -s tests -v
& $Python -m ruff format --check --no-cache .
```

The repository tests generate small temporary fixtures and require no local
model deck or comparison reports. Real decks and external tile loading are
separate checks; report the inputs, settings, coverage, precision differences,
and what was not verified.

The headless browser regressions use Python's standard library and require an
installed Chrome or Edge browser. The tests discover installed browsers and
fail clearly if none is available; they do not silently skip browser checks.
Set `$env:IWFM_LAND_USE_BROWSER` to a browser executable path to select one
browser explicitly.

`requirements.txt` lists direct runtime dependencies; `constraints.txt` pins
the tested runtime dependency closure. `requirements-dev.txt` contains Ruff
only. `requirements-adapter.txt` remains a compatibility wrapper for existing
commands and applies the same runtime constraints. Snapshot serving and
standalone/static export use only the Python standard library; input processing
requires the adapter dependencies.

For a runtime-only setup, establish `$Python` as above and use these commands
instead of installing the development requirements:

```powershell
& $Python -m pip install -r .\requirements.txt -c .\constraints.txt
& $Python -m pip check
& $Python -m pip freeze --all
```

In a fresh environment, the inventory should match `constraints.txt` plus
pip and, for the development setup, Ruff. In a reused environment,
`pip check` checks dependency consistency, not inventory equality. Review
`pip freeze --all` separately; previously installed packages can remain.

For future reader changes, first establish a technical requirement and evaluate
the candidate in a separate clean environment: run `pip check`, rerun the tests,
and build from the frozen reference into a new external directory. Compare it
with the accepted snapshot and retain all accepted artifacts unchanged. Do not
replace the constraints with a freeze from a mixed environment.

## Continuous Integration

[The CI workflow](.github/workflows/ci.yml) runs for pull requests, pushes to
`main`, and manual dispatch. It uses the Windows 2025 runner with Windows x64
and CPython 3.13.13, the only environment verified for the adapter
dependencies. It installs binary distributions from the approved requirement
files and constraints, reports Python, platform, pip, package, and Ruff
versions, checks exact dependency pins and `pip check`, then checks formatting,
requires installed Chromium-based Microsoft Edge, and runs the automated test
suite with Edge selected for browser verification. GitHub Actions are pinned
to full commit SHAs, checkout credentials are disabled, and workflow
permissions are limited to repository contents read access.

The local commands above cover the same installation, environment checks,
format check, and tests. The maintained Python tests use small synthetic
fixtures only; they must not access operational model inputs, frozen reference
databases, local archives, or generated C2VSimFG viewers. CI does not build
viewers, run operational regression builds, or claim scientific correctness.
The browser regressions cover local serving, standalone HTML, and static export
in both imagery modes using synthetic data, plus a representative standalone
HTML copy opened with a `file://` URL. The suite covers configured snapshots and
an unconfigured, multi-year snapshot derived from the existing deployment
fixture. That browser-only copy adds synthetic rice values for the viewer's
built-in default map group; shared deployment fixtures are unchanged. Expected
map percentages use the fixture's known 10- and 20-acre element areas.

The selection tests exercise subregion and subbasin map modes, but the current
interface has no separate geographic filter control. Some canvas interactions
invoke the registered pointer handlers directly; they are not full end-to-end
mouse gestures. The tests invoke headless Chromium directly and add no browser
automation framework or JavaScript dependency.

## Review A Change

Run the tests before proposing an application change. Compare original and new
stored values when touching readers, units, or dates. Preserve stable category
IDs even when labels change. Check group membership explicitly; do not infer
irrigation or idle status from display text. Keep commands/defaults unless the
task explicitly changes them. Leave automated formatting to its own PR.

## Format Python Code

From PowerShell in the repository root, install the development-only formatter
in an external environment. This does not install IWFM readers or plotting
packages, and viewers do not need Ruff to run:

```powershell
$FormatEnvironment = Join-Path $env:LOCALAPPDATA 'IWFM-Land-Use-Viewer/formatter-env'
python -m venv $FormatEnvironment
$FormatPython = Join-Path $FormatEnvironment 'Scripts/python.exe'
& $FormatPython -m pip install -r .\requirements-dev.txt
```

Format Python source and tests, or check without editing files:

```powershell
& $FormatPython -m ruff format .
& $FormatPython -m ruff format --check .
```

[pyproject.toml](pyproject.toml) limits discovery to Python files and sets the
syntax target Ruff assumes. [requirements-dev.txt](requirements-dev.txt) pins
the Ruff version used by CI. HTML,
JavaScript, JSON, and generated outputs are not formatting targets. Embedded
HTML/JavaScript strings must remain identical; do not enable docstring-code
formatting or apply lint autofixes as part of a formatting change.

If the format check fails, run the format command above, review the resulting
diff, run the check again, and run the repository tests. Include only intended
Python formatting changes. No VS Code extension or format-on-save setting is
required. Ruff is a formatter here; CI introduces no lint gate.

Inspect `git status --short` and `git diff --check` before any authorized
staging. Stage only intended files by name and inspect the staged list.
Never rely on ignore rules alone: check for model inputs, generated databases,
manifests, standalone HTML, static exports, private paths, and credentials.
Keep historical reference artifacts and review evidence in external archives.
