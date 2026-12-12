# Land Use Viewer Improvement Register

This register records candidates from the L1.1 source inventory and the L2.1
development setup. Priorities and phases are proposed; this register does not
authorize implementation. Open items have preliminary acceptance criteria;
closed items record their resolution and acceptance evidence.

## Sequencing and coordination

| Phase | Purpose |
|---|---|
| L1.1 | Inventory the current viewer and assess gaps against the shared standards. Source findings do not establish current test results or browser conformance. |
| L2.1 | Complete, December 6, 2026: adopted development standards and repository instructions, improved artifact safeguards, and recorded candidate work. |
| L2.2 | Complete: plan and approve the controlled historical regression reference, its comparison methods, retention, and acceptance checks. |
| L2.3 | Complete, December 6, 2026: L2.3a prepared and qualified the frozen reference inputs; L2.3b built and verified adapter and legacy snapshots; L2.3c exported and checked both standalone modes. The project owner accepted the reference and authorized LU-01 closeout. |
| L3 | Make targeted technical and infrastructure improvements. Coordinate dependency and verification decisions with diversion Stage 4E. |
| L4 | Align shared interface and presentation with diversion Stage 5 without changing land-use meaning. |
| L5 | Prepare for release. Coordinate clean-environment, accessibility, licensing, distribution, and maintenance checks with diversion Stage 6. |

Land use's existing project and presentation files, project-relative paths,
preflight, temporary snapshot handling, and no-overwrite publication are
potential precedents for diversion Stage 4E. See the
[project settings and output safety guide](../README_landuse_regeneration.md#project-settings-and-output-safety).
Stage names are coordination points, not approvals. Keep both repositories
independently buildable; do not add shared runtime dependencies, require a
common mapping library, or introduce a common application framework.

### Accepted cross-viewer references and leadership

- **Diversion safe rendering and template integrity:** Stage 4E.5 was accepted
  at commit
  [`f5e98e3`](https://github.com/craig-DWR/iwfm-diversion-viewer/commit/f5e98e33d6900cb984021b761da3f4e032e5bafc).
  The owner reported 302 maintained tests, including 15 JavaScript tests,
  and a controlled experiment using Leaflet 1.9.4. The accepted Stage 5A tree
  did not contain the requested `CROSS_VIEWER_HANDOFF.md`; no absent or
  uncommitted handoff is treated as accepted guidance here.
- **Diversion shared visual foundation:** Stage 5A was technically and
  visually accepted by the owner, with successful hosted CI, at commit
  [`afff2cb`](https://github.com/craig-DWR/iwfm-diversion-viewer/commit/afff2cbf7d33119dce78cbbc11b156b967caf626).
- **Shared-component leadership:** Diversion leads semantic design tokens,
  header and typography, About and dataset information, and standardized
  export conventions. Land use leads map navigation and appearance,
  descriptive subbasin names and boundary presentation, and chart styling
  and hover conventions. Each viewer leads its own domain-specific
  functionality. The repositories remain independent, with no common runtime
  dependency or lockstep development requirement.
- **Diversion Stage 5B coordination (owner-provided):** The project owner
  reports acceptance at
  [`15097d3`](https://github.com/craig-DWR/iwfm-diversion-viewer/commit/15097d3bcc90dcd17e4f1fe6b5c877f4ad5ddfc9)
  and identifies `Stage_5B_CROSS_VIEWER_HANDOFF.md` as a separately supplied
  coordination reference. This records the owner's reference only; the
  diversion checkout and handoff contents were not independently inspected.
  Stage 5B may proceed using the existing land-use map and Viewer Interface
  Standard v1.0. Reconcile the accepted cross-viewer safe-rendering and
  presentation requirements later using reviewed examples and an integrated
  interface assessment; this coordination does not establish current
  land-use conformance or authorize edits to the shared standard.
- **Diversion Stage 5E coordination (owner-provided):** The project owner
  reports completed Stage 5E technical acceptance, correction closeout, and
  successful hosted CI at
  [`1201f24`](https://github.com/craig-DWR/iwfm-diversion-viewer/commit/1201f245f976e36a0903c93cc7813100dda07a68),
  with `CROSS-VIEWER-CHART-EXPORT-HANDOFF.md` as a separately supplied
  reference. The owner approves the general direction of its chart-export
  conventions for the broader IWFM viewer ecosystem. The diversion checkout
  and handoff contents were not independently inspected for this record.
  Resulting land-use requirements are recorded under LU-12 and LU-13.

The project owner reports that diversion Stage 4E.2b.2 completed with its
first GitHub-hosted CI run passing 160 tests, including seven JavaScript
tests. This is an implementation precedent, not an independently verified
land-use result or a target test count. Any land-use adoption must follow
baseline reproduction and its own compatibility checks.

The project owner also reports that diversion Stage 4E.3a/b completed saved
configuration and portable build-provenance work, with byte-identical
historical and Nov20 HTML outputs and 223 passing local maintained tests.
These are reported diversion results and an implementation precedent, not
independently verified land-use behavior or a target test count. A dedicated
land-use compatibility and architecture assessment is required before
adopting any of these conventions.

## Candidates

| ID | Improvement | Priority | Proposed phase | Status |
|---|---|---|---|---|
| LU-01 | Controlled historical regression reference | High | L2 | Closed, December 6, 2026 |
| LU-02 | Dependency reproducibility, Ruff, and CI alignment | Medium–High | L3 / diversion Stage 4E | Closed, December 6, 2026 |
| LU-03 | Shared presentation settings and design tokens | Medium–High | L4 / diversion Stage 5 | Closed, December 8, 2026 |
| LU-04 | Repository and generated-artifact safeguards | High | L2 | Closed, December 6, 2026 |
| LU-05 | IWFM package compatibility, public readers, and private API dependency review | High | L3 | Closed, December 7, 2026 |
| LU-06 | Clean-environment and external-user acceptance | High before release | L5 | Open |
| LU-07 | Shared development standards and repository instructions | High | L2 | Closed, December 6, 2026 |
| LU-08 | Targeted technical correctness review | High | Early L3 | Closed, December 7, 2026 |
| LU-09 | Legacy input-reader retirement and adapter consolidation | Medium–High | L3 | Closed, December 7, 2026 |
| LU-10 | Targeted Python maintainability improvements | Medium | L3 | Closed, December 8, 2026 |
| LU-11 | JavaScript maintainability and automated browser verification | Medium–High | L2 baseline / L4 implementation | Open |
| LU-12 | Interface, version metadata, charts, accessibility, and export alignment | Medium–High | L4 / diversion Stage 5 | Open |
| LU-13 | Release, licensing, technical documentation, and maintenance practices | High before release | L5 | Open |

**Status count:** 9 closed, 4 open.

### LU-01 — Controlled historical regression reference

- **Resolution (Closed, December 6, 2026):** Established the controlled
  C2VSimFG v1.5 reference in the external `regression-reference-v1.5`
  archive. The owner completed the L2.3c manual checklist, confirmed that both
  standalone viewers operated as expected, approved the reference, and
  authorized LU-01 closeout.
- **Acceptance evidence:** L2.3a records the frozen 14-file input closure,
  configuration, and verified environment; its focused suite passed 85 tests.
  L2.3b reports exact agreement across 3,416,385 element-area records,
  23,849,621 category values, and 49,111 regional/zone aggregate values, with
  byte-identical SQLite files. L2.3c records the additional 2000/2024
  date/category/API checks, the 22-category irrigated group, and browser
  verification. Independent review of all three technical evidence packages
  is complete.
- **Reference identity and preservation:** The accepted software reference is
  commit `bebc4ac6c96c2d665cb680ff542e9877390d7a3c`. The adapter snapshot is
  the primary numerical reference; the legacy snapshot is retained as
  comparative evidence. Both standalone imagery variants are accepted
  functional references. Preserve the frozen inputs, manifests, snapshots,
  configurations, viewer files, original executed analyzer, corrected
  reusable analyzer, and all prior review evidence. Future builds must use
  separate output paths and must not overwrite accepted artifacts.
- **Qualification:** This reference records reproducible behavior and parity;
  it does not establish scientific correctness, publicly distributed
  release identity, external-release acceptance, or accessibility
  certification. Continue LU-08 as the independent technical correctness
  review.

### LU-02 — Dependency reproducibility, Ruff, and CI alignment

- **Resolution (Closed, December 6, 2026):** Completed L3.1a–L3.1d.1 in
  separate commits: dependency reproducibility
  (`f60e1fccdbbfa7c1724400135c7c623dd8d5da01`), formatting alignment
  (`53ce3b6041a7ff95fb07bc308aa3f819f44ecf38`), continuous integration
  (`dbf4f1450170d04ea220faba5585b454b224088f`), and the Windows temporary
  directory test-fixture correction
  (`635c76c4c8da8305537287d939770b0a4efdd3fd`).
- **Clean-environment evidence:** Windows x64 / CPython 3.13.13 resolved the
  14 pinned runtime packages, including iwfm-io 2.15.2; Ruff 0.14.3 was
  verified separately as the development tool. The L3.1b candidate reproduced
  the accepted adapter SQLite snapshot byte-for-byte (219,484,160 bytes;
  SHA-256 `f49d467f33d514f743f611caf6ecc5911270da0afc5355d3ebdda36bc78e656c`)
  and reproduced its manifest exactly. The clean-environment run establishes
  reproducibility for this controlled case, not scientific correctness or
  compatibility with other Python versions and operating systems.
- **Formatting evidence:** L3.1c aligned Ruff 0.14.3 formatting to 100 columns,
  double quotes, spaces, and LF. AST, comments, encodings, and tests were
  verified; formatting was committed separately from dependency changes.
- **Hosted CI evidence:** GitHub-hosted CI run
  [#2](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/47761953007)
  succeeded on commit `635c76c4c8da8305537287d939770b0a4efdd3fd` in 1 minute
  51 seconds. Dependency installation, environment and exact-pin checks,
  `pip check`, formatting, and the maintained test suite all passed. The job
  log confirms 85 tests and no skips. Run #1 exposed two failures caused by
  Windows short-path aliases in temporary test directories. The common fixture
  path was resolved in L3.1d.1; local reproduction confirmed both failures
  before the correction and both tests passing afterward. The fix preserved
  assertions and production path behavior.
- **Scope and qualification:** Tests use synthetic fixtures; CI does not read
  operational model inputs, build viewers, or perform the numerical
  regression. The L3.1b regression verifies reproducibility, not scientific
  correctness. Neither result establishes release readiness, external-user
  acceptance, or compatibility beyond the tested Windows environment.
- **Acceptance and status:** LU-02 is closed following independent review and
  successful hosted CI. Keep `requirements.txt` for direct runtime
  dependencies, `constraints.txt` for the tested runtime closure, and
  `requirements-dev.txt` for development tools. Retain the controlled
  dependency-upgrade procedure in
  [CONTRIBUTING.md](../CONTRIBUTING.md#install-and-run-tests), synthetic-only
  fixtures, minimal workflow permissions, full-SHA-pinned actions, and explicit
  browser/skipped-test reporting where applicable. JavaScript/browser
  verification remains in LU-11. Add lint gates only if justified; do not
  change build behavior or automatically adopt diversion Python/package
  versions. The diversion test count is not a target.

### LU-03 — Shared presentation settings and design tokens

- **Resolution (Closed, December 8, 2026):** L4.2 and L4.2a established
  versioned viewer configuration, distinct dataset declarations, and a
  complete, validated semantic design-token asset with an optional complete
  local replacement, as approved by the owner in D04 and D05. Both packages
  were independently accepted, and the owner accepted the revised
  operational viewer's header after visual review. Implementation commit
  `7b8d1702dba4bb1385bfeb8deacd2e0befe346d5` passed hosted CI. Details and
  continuing requirements follow.
- **Objective and evidence:** Centralize common visual settings while keeping
  model-specific category colors and labels separate. The
  [presentation configuration](../model_configuration.py) already handles the
  latter; common styles are embedded in the [shared template](../viewer_assets/base.html).
- **Dependencies and uncertainty:** Coordinate with diversion Stage 5 and
  LU-12. The [interface standard](viewer-interface-standard.md#12-configurable-design-system)
  sets the direction; no new schema or design token is approved here.
- **Reader migration and defaults (owner direction, December 7, 2026):**
  Adapter builds without model configuration may remain temporarily for
  C2VSimFG compatibility, but recommend configuration-driven regeneration for
  all new workflows. Address explicit ZoneBudget file selection and
  consequential model-specific defaults with LU-12. Do not silently
  generalize C2VSimFG-specific defaults to other IWFM models.
- **Cross-viewer design-token acceptance:** Adapt diversion's accepted
  semantic design-token architecture where compatible. Validate versioned
  token assets and compatible local overrides in rendered features. Keep
  shared styling, model-specific presentation, and technical configuration
  conceptually separate; preserve explicit model-specific defaults and
  compatibility assessments. For styling-only changes, verify technical
  payload and geometry equivalence. Treat configuration-derived descriptive
  text as literal data.
- **Preliminary acceptance:** Before implementation, assess a saved-project
  convention with an independent integer schema version; structured dataset
  identity (`model`, `dataset_id`, `version_label`, `status`, and optional
  `status_note`); and statuses `development`, `release`,
  `historical-reference`, and `unspecified`. Assess explicit input file roles,
  an optional model directory, relative model-directory paths based at the
  project configuration, relative input paths based at the model directory
  when supplied and otherwise at the configuration, and relative output paths
  based at the configuration. Validate unknown and unsupported settings
  strictly. Keep operational configurations out of Git and tracked examples
  placeholder-only. Preserve the land-use project schema version 1 and its
  separate presentation configuration capabilities. Require an explicit
  compatibility and migration assessment before any schema change. Distinguish
  project-configuration path resolution from IWFM's internal referenced-file
  semantics. Align literal schema details only after owner review. Show that a
  shared map boundary color can be changed through configuration alone,
  followed by rebuilding and visual checks in both imagery modes. Keep
  readers, category identities/colors, and technical results unchanged.
- **Owner decisions (December 8, 2026):** D04 approves extending the existing
  saved-project and model-presentation architecture with explicitly versioned
  configuration, distinct dataset declarations, and explicit model-specific
  defaults while preserving version-1 configurations. D05 approves a
  complete, validated, versioned semantic design-token asset with an optional
  compatible complete local replacement selected through saved project
  configuration; partial overrides and inheritance are excluded. D06 and D07
  remain deferred. Accepted diversion coordination references: Stage 5A
  `afff2cbf`, Stage 5B `15097d3bcc90dcd17e4f1fe6b5c877f4ad5ddfc9`, and Stage
  5C `3ff5d20302a21974120bf424500dd96d99d16614` (chart presentation, tooltip,
  and dynamic legend conventions, for L4.3 alignment).
- **L4.2 implementation (independently accepted):** Project format 2
  (`"version": 2`, recorded in the manifest as `project_schema_version`) adds
  a required `dataset_config`, an optional complete `design_tokens` file, and
  an optional `inputs.model_directory`; model input paths resolve from that
  directory when supplied, and other paths from the project file. Format 1
  files build unchanged. The
  [dataset declaration](../viewer_metadata.py) records the owner-declared
  `model`, `dataset_id`, `version_label`, `status` (`development`, `release`,
  `historical-reference`, `unspecified`), and optional `status_note`; the
  viewer displays these as declarations and does not verify them. Configured
  models use their validated `initial_map_category`; unconfigured snapshots
  keep the explicit C2VSimFG defaults (including `All rice`). The
  [token module](../viewer_presentation.py) validates the complete versioned
  asset (schema 1; unknown, missing, unsafe, duplicate-key, and out-of-range
  values rejected) and generates CSS custom properties used by the shared
  template and by map and chart canvas drawing. The manifest records token
  schema, source (`default` or `explicit override`), and SHA-256; existing
  snapshots without this metadata fall back to defaults. Overrides change
  presentation only; snapshot data is unchanged. The header shows the model
  title, declared dataset version, common map display years, and declared
  status; the About panel
  separates owner-declared facts from facts recorded by the snapshot and
  viewer, and reports unavailable software version and build revision as
  unavailable rather than inventing them. Configuration text is rendered as
  literal text. The desktop workspace uses the rendered header height; narrow
  layouts stack panels and keep the About control beside the title.
- **L4.2 verification:** 131 maintained tests passed without skips (118
  accepted baseline plus 13 new), including actual Chrome and Edge execution
  of header, About open/close and focus, literal metadata, token-applied
  button, map-canvas and chart-canvas pixels, non-rice configured
  initialization, direct-file standalone operation, and representative
  layouts at 1366×768, 1536×864, 1920×1080, and 640×900. A synthetic
  comparison of the HEAD and working-tree source across 12 builds (three
  decks, both configured imagery modes, both direct entry points) found
  identical SQLite bytes, technical manifest content, standalone geometry and
  value blocks, and static-export data; only the new `viewer_presentation`
  and `project_schema_version` manifest keys and presentation HTML differ.
  The accepted operational snapshot (219,484,160 bytes, SHA-256
  `f49d467f…e656c`) was used read-only for a representative external
  standalone viewer and remained unchanged. A configuration-only boundary
  demonstration rebuilt a synthetic format-2 project in both imagery modes
  with the default asset and with a complete token file changing only
  `colors.map_boundary`; the SQLite snapshots were byte-identical, the
  manifest recorded the token source, and screenshots showed the override
  color only in the override builds.
- **L4.2a owner visual-review corrections (independently accepted; owner
  visual acceptance December 8, 2026):** After comparing the representative
  operational viewer with
  the diversion viewer, the header follows the accepted diversion Stage
  5A/5C convention: an 18 px bold title; dataset information immediately
  after the title (declared `version_label`, then `Display years
  <first>–<last>` from the snapshot's common map display coverage) in the
  base font size; the declared `status` as an outlined label; and a
  right-aligned, outlined "About this viewer and dataset" control with a
  ▸/▾ disclosure indicator. The redundant model name and the technical
  `dataset_id` were removed from the header and remain in About. Header
  padding and minimum height now use 16 px and 54 px token values. Header
  text comes only from the dataset declaration and snapshot manifest, is
  rendered as literal text, and is omitted when not declared; status is
  shown as declared and is not inferred. Known differences from the
  diversion header: the gap between items and the status and About font
  size use the existing land-use tokens (8 px and 12 px rather than 10 px and
  13 px), because changing those shared values would also restyle the side
  panels. Browser checks verify header content, removal of the dataset ID,
  placement after the title, the outlined status, and narrow wrapping. The
  revised operational standalone viewer was exported from the unchanged
  accepted snapshot.
- **Acceptance (December 8, 2026):** Independent technical review accepted
  L4.2 (review package SHA-256 `0f33b9c2…7e126e`, complete patch
  `7ec538fe…a27a32`) and L4.2a (targeted diff `a6c685ec…bb7023`), including
  patch application, matching Git content identities for the resulting
  files, reverse applicability, Python syntax, 15 metadata, renderer, and
  presentation tests, and four standard-library-only deployment tests. The
  project owner opened the revised operational viewer and accepted the
  header. Before committing, the accepted source was reconstructed from the
  L4.2 package and L4.2a diff; all 25 changed files had Git blob identities
  identical to the working tree.
- **Accepted results:** Format-1 project files build unchanged, and format-2
  files add the versioned dataset declaration, optional model directory, and
  optional complete token file described above. Dataset declarations are
  displayed as owner declarations, not verified facts; status is not
  inferred. Token files are validated completely, and partial overrides are
  rejected. The configuration-only boundary demonstration changed the map
  boundary color in both imagery modes with byte-identical SQLite snapshots.
  The 12-build synthetic comparison preserved SQLite bytes, technical
  manifest content, standalone geometry and value blocks, and static-export
  data. The accepted operational snapshot was used read-only and remained
  unchanged.
- **Hosted implementation CI:** GitHub Actions
  [run #10](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48229957506)
  succeeded on `main` at `7b8d1702dba4bb1385bfeb8deacd2e0befe346d5` (parent
  `08b356ef7fea37dea64b0a1a629d8bd0e4e8819d`; job
  [`148051001034`](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48229957506/job/148051001034)).
  Windows 2025 / CPython 3.13.13 x64, pinned dependency installation and
  verification, dependency integrity (`pip check`), and Ruff 0.14.3
  formatting (25 files already formatted) passed. Headless Microsoft Edge
  158.0.4370.45 was required and found. The maintained suite ran 131 tests
  and reported `OK`, with no failures, errors, or skips; all nine browser
  verification module tests passed, and all 21 Edge page reports (427
  assertions, both imagery modes, all deployment modes, and the four
  representative viewports) passed. Hosted CI runs Edge only; Chrome
  results are from local verification.
- **Continuing requirements:** Closing LU-03 does not close map and chart
  presentation, cross-viewer boundary alignment, export, or accessibility
  work (LU-11 and LU-12), generic-model external-user acceptance (LU-06),
  portable provenance and independent export periods (LU-12), output
  protection (LU-04 and LU-09 records), or release preparation (LU-13).
  Software version and build-revision recording remain with LU-13 and the
  applicable LU-12 provenance work.

### LU-04 — Repository and generated-artifact safeguards

- **Resolution:** The [regeneration guide](../README_landuse_regeneration.md#set-external-paths)
  directs inputs and outputs outside the checkout, and [.gitignore](../.gitignore)
  protects known root-level artifact paths without broad file-type rules.
  No existing files were moved, deleted, or untracked.
- **Acceptance evidence:** Independent review of the supplied L2.1 review ZIP
  confirmed all 11 intended Git ignore matches and 15 intended nonmatches.
  The review identified a missing `$Python` assignment in the regeneration
  guide. Closeout added it; Copilot checked the corrected local examples
  for assignment order and PowerShell syntax without running a build.
- **Ongoing safeguard:** Files with other names can still be added
  accidentally. Ignore rules do not replace file-by-file staging review.
- **Potential follow-up (assigned to L4.4; LU-04 remains closed):** The
  one-command project builder protects its final HTML using temporary export
  and explicit overwrite handling, but lower-level snapshot building,
  standalone HTML export, and static-site export have different overwrite
  behavior. L4.4 is assigned to assess and address applicable collision,
  alias, partial-publication, and prior-output-loss risks before those export
  capabilities are expanded. Do not imply that existing behavior is a fully
  atomic multi-artifact transaction, and do not reopen LU-04 automatically.

### LU-05 — IWFM package compatibility, public readers, and private API dependency review

- **Resolution (Closed, December 7, 2026):** L3.3a assessed reader
  compatibility and recommended retaining iwfm-io 2.15.2 until a controlled
  candidate was justified. L3.3b adopted the public
  `iwfm_io.IWFMFileReader` export and records the actual installed reader
  version in the runtime manifest; its local commit is
  `ad776023b577d8c27d0594a56516a485a0f63054`. L3.3c upgraded iwfm-io from
  2.15.2 to 2.18.0 in commit
  `5181b70cf42110ca129fd9eb235d3f9ba38eb3fa`, retaining the exact-version
  guard and dynamically sourced manifest version.
- **Dependency and test evidence:** The verified platform remains Windows x64
  / CPython 3.13.13 with Ruff 0.14.3. Only iwfm-io changed among the 14 pinned
  runtime packages; the other 13 pins and the existing dependency architecture
  remain unchanged. The complete local maintained suite passed 97 tests with
  no failures, errors, or skips. The CI environment checker, dependency
  resolution, `pip check`, Ruff, and `git diff --check` passed.
- **Hosted CI evidence:** GitHub Actions
  [CI run #3](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/47882955229)
  succeeded on `main` at L3.3c commit
  `5181b70cf42110ca129fd9eb235d3f9ba38eb3fa`. The Windows 2025 `check` job
  completed successfully; its log reports 97 tests, `OK`, and no skips.
- **Controlled reference:** The adapter candidate reproduced the accepted
  LU-01 SQLite database exactly: 219,484,160 bytes and SHA-256
  `f49d467f33d514f743f611caf6ecc5911270da0afc5355d3ebdda36bc78e656c`.
  The only parsed manifest difference was `input_reader.version` changing
  from 2.15.2 to 2.18.0. All 14 frozen input identities were verified before
  and after the build, and the accepted project and presentation
  configurations were unchanged. The historical artifact inventory check
  matched 16 of 17 entries; its README entry predates the current accepted
  reference README. The inventory and reference archive were not modified.
- **Compatibility qualifications:** Root-zone support remains restricted to
  4.11. The private streaming token helpers remain in use. Viewer-specific
  geometry, ZoneBudget, and cross-file validation remain necessary; strict
  parsing does not establish every cross-file invariant. Using the public
  reader class export does not establish that every class method is documented
  as a stable public interface. Fortran D-exponent node coordinates remain
  unsupported by the tested package reader. The upgrade is verified only for
  the stated environment and tested inputs, not arbitrary IWFM models. The
  2.15.2 environment and L3.3b implementation are retained as rollback
  baselines.
- **Work tracked elsewhere:** LU-09 covers retirement of the legacy input
  parser and preservation of snapshot-based deployment. Saved-project and
  path semantics remain under LU-03;
  portable build/export provenance remains under LU-12; release compatibility
  and distribution requirements remain under LU-13. Preserve standalone
  export from an existing SQLite snapshot without requiring original IWFM
  inputs. LU-04 remains closed.

### LU-06 — Clean-environment and external-user acceptance

- **Objective and evidence:** Verify the user workflow from a clean checkout
  or distribution copy. The [quick start](../README.md) and
  [regeneration checks](../README_landuse_regeneration.md#quick-checks-after-regenerating)
  provide the workflow, but L1.1 found no recorded external-user acceptance.
- **Dependencies and uncertainty:** Requires release-candidate artifacts and
  an approved non-sensitive dataset or reference. Coordinate with LU-11,
  LU-12, and LU-13. The supported browser and platform test matrix remains
  to be agreed.
- **Preliminary acceptance:** A user without local developer settings can
  reproduce the existing baseline in a clean environment, install and build
  with standard Python/pip tooling, and open the viewer. Check representative
  selections, aggregation, and exports in both imagery modes, including
  offline land-use data and understandable imagery failure behavior. State
  verified Python/platform/browser compatibility and report browser
  availability and skipped checks explicitly. Owner acceptance of the
  regression reference is not release acceptance; record remaining
  limitations.
- **External-user acceptance (owner direction, December 7, 2026):** The
  intended audience includes DWR staff generating official C2VSimFG viewers,
  GSAs and consultants using generated viewers, consultants regenerating
  viewers from modified C2VSimFG inputs, and modelers of other IWFM model
  domains. Before public release, regenerate a viewer from a representative
  non-C2VSimFG IWFM model. Preferably, an independent technical user follows
  only the published installation and regeneration documentation without
  modifying application code. The representative model and tester have not
  been selected. Limit compatibility claims to verified supported input
  conventions; one successful model does not establish general IWFM
  compatibility. Select the representative model and independent tester
  during LU-06 preparation.

### LU-07 — Shared development standards and repository instructions

- **Resolution:** Adopted both shared standards unchanged, added
  [repository instructions](../AGENTS.md), and documented
  [standard versions and provenance](../CONTRIBUTING.md#development-standards).
- **Acceptance evidence:** Independent review of the supplied L2.1 review ZIP
  confirmed both standards' Git blob hashes matched the reported authoritative
  hashes and accepted the repository instructions, provenance, and register.
  Copilot separately checked the local standards against the committed
  diversion reference and verified the local change scope.
- **Follow-up:** Long-term synchronization remains open. Adoption does not
  establish interface conformance.

### LU-08 — Targeted technical correctness review

- **Resolution (Closed, December 7, 2026):** L3.2a completed the targeted
  technical inventory and independent source review. L3.2b exercised compact
  synthetic inputs through the readers, snapshot, API, viewer, chart, and CSV
  paths where practical. L3.2c implemented the approved validation corrections,
  focused regression tests, and coverage documentation. Independent review
  accepted the implementation and verification; no further L3.2c changes were
  requested.
- **Maintained verification:** The complete suite passed 95 tests with no
  failures, errors, or skips; Ruff formatting verification passed. One legacy
  and one adapter candidate snapshot were built from the frozen LU-01 inputs.
  Each SQLite database was 219,484,160 bytes with SHA-256
  `f49d467f33d514f743f611caf6ecc5911270da0afc5355d3ebdda36bc78e656c`;
  both candidate manifests were byte-identical to their respective accepted
  references. Frozen reference artifacts and the accepted synthetic evidence
  remained unchanged. No simulation or full keyed comparison was needed.
- **Finding dispositions:** LU08-F01 negative retained acreage validation and
  LU08-F03 shared nonpositive/nonfinite geometry validation were corrected and
  verified. LU08-F08 unsupported legacy area-file settings are rejected with
  actionable diagnostics. LU08-F02 retains supported temporal and interval
  behavior; documentation records the coverage qualifications and unresolved
  source-specific initial-coverage question. LU08-F05 aggregation and display
  arithmetic were accepted for the tested cases; preserve its synthetic and
  browser fixture for LU-11.
- **Separate work:** LU08-F04 remains a separate operational geographic
  input-data review. Transfer LU08-F06 reader compatibility and private API
  evaluation to LU-05. Retain LU08-F07 output-publication questions for the
  future architecture and output-protection assessment.
- **Qualification:** These checks support the tested viewer behavior within
  its documented input contract. They do not establish the scientific
  suitability of operational geographic assignments, generic compatibility
  with arbitrary IWFM inputs, or external-release acceptance.

### LU-09 — Legacy input-reader retirement and adapter consolidation

- **Owner decision (December 7, 2026):** The project owner approved
  consolidating input processing around the iwfm-io adapter and retiring the
  legacy input parser from the maintained application. The viewer is to
  become a reusable IWFM visualization application, with C2VSimFG as one
  supported configuration. Requiring technical users to install the verified
  Python and iwfm-io environment for input processing is acceptable. No formal
  deprecation period is required, provided historical reproducibility and a
  clear migration path are preserved. The original evaluation below is
  retained as background.
- **Retained capabilities:** Retirement removes legacy input parsing only,
  not viewer deployment. Preserve SQLite snapshot generation from supported
  IWFM inputs; user-selected and long historical coverage; local serving,
  standalone HTML export, and static website export from an existing snapshot
  using only the Python standard library, without original inputs or iwfm-io;
  current and historical NAIP modes; existing category, acreage, temporal,
  geographic, and aggregation semantics; and compatibility of accepted
  existing snapshots, including legacy-built snapshots without
  `model_configuration`. Do not remove shared functions merely because they
  originated in the legacy backend.
- **Implementation (L3.4c, accepted):** The legacy
  area parser, build branches, and entry-point re-exports were removed from
  [landuse_viewer_backend.py](../landuse_viewer_backend.py) and the two
  compatibility scripts. The adapter is the only build reader and is the
  default. `--reader legacy` remains solely to return an actionable migration
  error before dependency import or output creation; missing required IWFM
  main files also produce direct guidance. The existing entry-point names and
  `build`, `serve`, and `export-web` commands remain. Config-driven
  [build_viewer.py](../build_viewer.py) is the recommended primary workflow.
  Five parser-exclusive tests were removed; shared validation and scientific
  assertions remain. Geometry, ZoneBudget checks, source/date reconciliation,
  category and zone compatibility, SQLite writing, both imagery modes, and
  snapshot-based serving and export are retained. The standalone, static, and
  HTTP snapshot deployment paths are verified under `python -S`, without the
  adapter dependencies. The regeneration guide now documents the migration,
  supported input limits, and historical checkout procedure.
- **Additional migration decisions (owner direction, December 7, 2026):**
  Retain adapter builds without model configuration temporarily for C2VSimFG
  compatibility, while recommending configuration-driven regeneration for
  all new workflows. Keep the existing entry-point names and internal
  manifest keys for now. Do not silently generalize C2VSimFG-specific
  defaults to other IWFM models; address explicit ZoneBudget file selection
  and consequential defaults under LU-03 and LU-12. Select the representative
  external model and tester during LU-06 preparation. Keep the supported input
  contract limited to verified formats.
- **Historical reproducibility:** The frozen LU-01 reference and its recorded
  software revision `bebc4ac6c96c2d665cb680ff542e9877390d7a3c` remain
  unchanged. Commit `5181b70cf42110ca129fd9eb235d3f9ba38eb3fa`, which passed
  hosted CI with iwfm-io 2.18.0 and the LU-08 validation corrections, is the
  recommended final revision of the fully maintained legacy workflow; the
  later register-only commit is code-identical. Users can check out that
  revision into a separate detached worktree and follow its own regeneration
  guide, as documented in the
  [historical reproduction section](../README_landuse_regeneration.md#reproduce-the-legacy-reader-historically).
  Do not create a separate fork or archive copy of the parser. Preserve this
  historical revision hash; no tag is currently required.
- **Implementation verification (L3.4c, local):** The maintained suite passed
  97 tests with no failures, errors, or skips. Repository-wide Ruff formatting
  and `git diff --check` passed. Synthetic tests under `python -S` cover local
  snapshot serving, API values, standalone export, and static export for both
  imagery modes, including old manifest and zone-name compatibility.
  Rebuilding the adapter reference produced the accepted 219,484,160-byte
  SQLite database with SHA-256
  `f49d467f33d514f743f611caf6ecc5911270da0afc5355d3ebdda36bc78e656c`.
  All 14 frozen input identities matched; its manifest exactly matched the
  accepted iwfm-io 2.18.0 candidate, and the only difference from the frozen
  iwfm-io 2.15.2 manifest was `input_reader.version`. Both accepted legacy
  and adapter snapshots exported successfully under `python -S` to standalone
  HTML in current and historical-NAIP modes.
- **Supplemental verification (L3.4c.1):** A real synthetic CLI test replaces
  the mocked imagery-build test. It compares current imagery with the default
  reader against historical NAIP with explicit `--reader iwfm-io`, including
  full parsed manifests, installed reader version, pre-2000 dates, element
  geometry, acreage vectors, and region and zone aggregates. Representative
  vectors and totals are checked against expected acres. The maintained suite
  still has 97 tests, all passing with no failures, errors, or skips. Ruff
  formatting and `git diff --check` passed. The
  regeneration guide distinguishes application files for snapshot deployment,
  additional ingestion requirements, and already-generated standalone HTML.
  Read-only checks confirmed the existing L3.4c database and parsed manifest
  match the accepted L3.3c candidate. Direct hashes verified all 14 frozen
  inputs, 16 of 17 historical inventory rows, and both final accepted viewer
  hashes. The stale README row is unchanged from the previously recorded
  discrepancy. All four existing L3.4c exports matched their source snapshot
  manifests after export normalization and 48 sampled acreage vectors in
  total. No operational snapshot or viewer was regenerated. Independent
  review accepted the implementation and supplemental evidence, resolving
  LU09-R01, LU09-R02, and LU09-R03.
- **Hosted CI and closure (December 7, 2026):** GitHub Actions CI run
  [#4](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/47910659956)
  succeeded on implementation commit
  `b2cd613892149fa28f2e796268885e2354b39e82` (97 tests, no failures, errors,
  or skips).
  The planning record is commit
  `e24f48700c29ddc3d134bb8ed9366bfc3da3d188`. The maintained application now
  uses iwfm-io 2.18.0 as its only ingestion reader. LU-09 is closed; the
  accepted historical legacy revisions and migration procedure remain
  available as documented above.
- **Continuing requirements:** Closure of reader consolidation does not
  constitute external-user acceptance or public-release readiness. A
  representative non-C2VSimFG regeneration remains under LU-06; restricted
  historical coverage in standalone viewers remains under LU-11; presentation
  settings remain under LU-03, configuration and provenance work remains under
  LU-12; and external installation,
  supported-format, regeneration, migration, and distribution guidance remains
  under LU-13.
- **Original objective and evidence:** Establish why both paths exist before
  deciding whether either should change. The historical revision's reader and
  current adapter support different input contracts. Synthetic adapter
  storage parity across imagery entry points is checked in
  [test_build_viewer.py](../tests/test_build_viewer.py).
- **Original dependencies and uncertainty:** Use completed LU-01, LU-05, and
  LU-08 as technical reference points, and confirm actual supported user
  workflows. Usage of each path and the range of models or snapshots that
  need it are unknown.
- **Original preliminary acceptance (superseded where it conflicts with the
  owner decision):** Document use cases, compatibility, and safeguards for
  both paths, then compare retention and consolidation options. Recommend a
  change only with supporting evidence and an
  approved migration plan. The L2.3 parity result—3,416,385 element-area
  records, 23,849,621 category values, and 49,111 aggregate values matched
  for the frozen input set—is evidence of parity for that case, not proof
  that either path is unnecessary. Complete an independent compatibility
  and migration assessment before retiring either path. Neither path is
  presumed removable. Preserve the ability to export a standalone viewer
  from an existing SQLite snapshot independently of the original IWFM inputs.
  Evaluate output protections across both paths without automatically
  importing a different viewer's rollback semantics or claiming atomic
  multi-file publication.

### LU-10 — Targeted Python maintainability improvements

- **Objective and evidence:** Make technical logic easier to review where
  doing so solves a concrete problem. The [code map](../CONTRIBUTING.md#code-map)
  shows useful module boundaries; L1.1 noted that the backend spans geometry,
  snapshot storage, serving, and static exports.
- **Dependencies and uncertainty:** Prioritize specific findings from LU-08
  and use LU-01 and synthetic tests for comparison. The best boundaries
  depend on the work that needs to change, not on module length alone.
- **Assessment sequence (owner direction, December 7, 2026):** L3.5a is a
  cross-repository assessment of the committed land-use and diversion viewer
  sources against the shared Coding and Maintainability Standard, with the
  Viewer Interface Standard and repository instructions considered where
  relevant. The diversion viewer is comparison material, not a presumed
  preferred design. L3.5b will prioritize specific findings and obtain owner
  selection before changes; L3.5c will implement only the selected targeted
  improvements; and L3.5d will verify and close out that work. This assessment
  does not authorize a comprehensive refactor or changes to shared
  configuration/provenance architecture tracked elsewhere.
- **Approved implementation sequence (owner acceptance of the L3.5b plan,
  December 7, 2026):** L3.5c.1 covers M01 (documentation and type annotations
  for consequential technical interfaces), M02 (descriptive names and named
  technical constants), and M07 (development instructions and outdated
  wording). L3.5c.2 covers M06 (test organization, moved from the proposed
  L3.5c.3 so fixture decoupling precedes builder changes), M05 (SQLite and
  file resource management), and M03 (targeted snapshot-builder
  simplification). L3.5c.3 covers M04 (local API separation from the HTTP
  handler). L3.5d is final verification and LU-10 closeout. Each package
  requires separate authorization.
- **Deferred findings:** M08 saved-project configuration restructuring
  (LU-03); M09 portable provenance architecture (LU-12); M10 comprehensive
  output collision and publication safeguards (LU-03/LU-12, with LU-04
  safeguards retained); M11 independent snapshot and standalone export
  periods (LU-12); M12 embedded JavaScript readability and application
  structure (LU-11); and M13 generic model configuration and remaining
  C2VSimFG defaults (LU-03/LU-12).
- **L3.5c.1 implementation (independently accepted and committed December 7,
  2026; `9a756da8d52921e8869950062fc8dd5e96062dfe`):**
  [AGENTS.md](../AGENTS.md) now requires a coding-standard and readability
  self-assessment in implementation reports. Outdated opt-in adapter and
  legacy-geometry wording was corrected. Consequential functions in
  `landuse_viewer_backend.py`, `iwfm_build.py`, and
  `export_landuse_standalone.py` gained docstrings and annotations describing
  units, interval-ending and normalized endpoints, July 1 map query dates,
  independent source coverage, storage precision, and side effects. Ambiguous
  local names were replaced. Named constants were introduced for the
  square-metre-per-acre factor, the unassigned zone ID, key, and label,
  the Web Mercator latitude limit, the element-selection limit, the history
  shard size, and the area insert batch size. Values that the embedded
  JavaScript repeats are marked for LU-11 consistency. The `viewer_renderer`
  import moved to the module import section and a redundant condition was
  removed. No numerical calculation, SQL statement, packing format, output
  schema, or embedded JavaScript changed.
- **L3.5c.1 verification:** Synthetic snapshots built before and after the
  changes from identical fixtures (configuration-driven builds in both
  imagery modes, default and explicit-reader CLI builds, pre-2000 and
  independent source intervals, zone assignments including the unassigned
  zone, and nonzero and covered-zero acreage) produced byte-identical
  `landuse.sqlite`, `manifest.json`, `index.html`, and standalone viewers.
  Static exports matched by decompressed content. The acre factor retains
  its exact floating-point value and the conversion remains a division.
  All 97 maintained tests, including the `python -S` deployment tests,
  Ruff formatting verification, and `git diff --check` passed. No
  operational snapshot was rebuilt.
- **L3.5c.2 implementation (committed December 7, 2026;
  `95a17321bed6ec0c0f961c3ee16635f3121f095f`):** M06 moved shared
  synthetic input creation into
  `tests/synthetic_inputs.py` and removed test-fixture reuse through manually
  constructed `unittest.TestCase` instances. M05 now closes snapshot-build,
  static-export, standalone-export, and read-only zone-test connections when
  scopes exit, including failure paths, without changing explicit commits or
  transaction boundaries. M03 extracts zone-definition lookup, snapshot
  database initialization, element-record storage, source storage, and
  manifest construction from the builder coordinator; static export data
  writing and standalone snapshot encoding also have focused helpers.
  Failure-path resource tests and independent acreage/coordinate expectations
  were added. The existing `python -S` serving test now launches from the
  repository rather than its temporary output directory, avoiding a Windows
  temporary-directory cleanup failure while retaining standard-library-only
  execution.
- **L3.5c.2 verification:** All 101 maintained tests passed with no warnings;
  both `python -S` deployment tests passed. Ruff formatting verification
  passed for all 19 Python files, as did `git diff --check`. Repeated synthetic
  builds matched all 42 build artifact identities, 18 manifest byte/content/
  key-order comparisons, and 48 static-export file comparisons (gzip content
  compared decompressed). One controlled adapter regression build reproduced
  the accepted 219,484,160-byte database SHA-256
  `f49d467f33d514f743f611caf6ecc5911270da0afc5355d3ebdda36bc78e656c`;
  the parsed manifest and serialized key order also match. All 14 frozen
  input hashes matched before and after the build. Evidence and logs are
  retained outside the repository; no operational data or generated output
  was added to the checkout.
- **L3.5c.2 coordinate-test qualification:** The focused coordinate-test
  values are fixed regression expectations derived from the existing
  transform; they do not independently validate that transform. Separate
  review compared three coordinates using pyproj from EPSG:26910 to
  EPSG:3857, with a maximum discrepancy of about 0.000125 m. Do not add
  pyproj as a project dependency.
- **L3.5c.3 implementation (owner-authorized and independently accepted):**
  M04 separates active-period selection, geometry responses, map calculation,
  element-ID parsing and selection responses, and element/subregion/zone
  histories from the HTTP handler. The handler retains the routes, query
  parsing and validation order, HTTP errors, per-server cache, read-only
  connection lifetime, and response schemas. The unused `Handler.send_file`
  method was removed after confirming it had no callers. Focused in-memory
  SQLite tests cover independent source intervals, map-year values,
  float32 element and float64 aggregate vectors, acreage percentages,
  covered-zero values, selection ordering and limits, and history payloads.
  The project owner approved A01: static-export `README.txt` now gives
  portable instructions to start `python -m http.server 8000` from the
  exported website directory and open `http://localhost:8000/`, instead of
  embedding the absolute output path. A focused regression checks both
  imagery modes.
- **L3.5c.3 verification:** Against the saved c2 baseline, all 198 HTTP
  responses across both entry points and four snapshot scenarios matched in
  status, raw-body size and hash, parsed JSON hash, and error message.
  Serving did not change any snapshot file. Both 11-file synthetic static
  exports retained identical non-README content; their gzip payloads match
  after decompression. Compressed gzip bytes differ only in timestamp
  metadata. The README change is intentional and both outputs contain no
  absolute export path. All 110 maintained tests passed, including
  `python -S` deployment tests; Ruff formatting passed for all 20 Python
  files and `git diff --check` passed. No operational snapshot was rebuilt.
  Verification records and logs are retained outside the repository.
- **L3.5d.1 accepted implementation commit:** Commit
  [`e80175b`](https://github.com/craig-DWR/iwfm-land-use-viewer/commit/e80175bd25082aa218e83ea16b72ec16973d0101),
  parent `95a17321bed6ec0c0f961c3ee16635f3121f095f`, contains the accepted
  c.3 source and tests and c.3 register update. The four committed paths were
  verified against the accepted c.3 review package. Its supplemental
  HTTP evidence ZIP was independently accepted; recomputation confirmed 198
  matching response records, status totals 120/70/8, all four scenarios and
  both imagery modes, and unchanged snapshot identities before and after
  serving and between phases. The operational database identity matched the
  accepted reference. An independent reviewer also verified identical
  status and response bodies for 500- and 501-ID selection requests in both
  imagery modes.
- **Hosted implementation CI:** GitHub Actions
  [run #5](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48020211097)
  succeeded on `main` at
  `e80175bd25082aa218e83ea16b72ec16973d0101` (run ID `48020211097`, job ID
  `147319157148`). Windows 2025 / CPython 3.13.13 x64, pinned dependency
  installation and verification, dependency integrity (`pip check`), and
  Ruff 0.14.3 formatting all passed. Ruff reported 20 files already
  formatted. The complete maintained suite ran 110 tests and reported `OK`,
  with no failures, errors, or skipped tests.
- **LU-10 closeout (Closed, December 8, 2026):** M01–M07 are complete and
  independently accepted in L3.5c.1
  (`9a756da8d52921e8869950062fc8dd5e96062dfe`), L3.5c.2
  (`95a17321bed6ec0c0f961c3ee16635f3121f095f`), and L3.5c.3
  (`e80175bd25082aa218e83ea16b72ec16973d0101`). Owner-approved A01 is
  implemented and accepted. Synthetic snapshot and export comparisons,
  the controlled adapter regression against the accepted operational
  database, the c.3 HTTP comparison, and the independent selection-boundary
  checks are recorded above. The existing `python -S` deployment checks
  preserve standard-library-only snapshot serving. The fixed coordinate
  regression expectations remain qualified as not independently validating
  the transform; the separate pyproj comparison and its limitation are
  recorded above. M08–M13 remain deferred to LU-03, LU-11, LU-12, and LU-13
  and their recorded workstreams; no broad compatibility, scientific
  correctness, or external-release claim is implied.
- **Preliminary acceptance:** Make small changes with clear responsibilities,
  traceable units and conventions, and focused tests. Follow Coding and
  Maintainability Standard v1.1 and apply Ruff 0.14.3 formatting with its
  preferred 100-character line length, double quotes, spaces, and LF line
  endings. Keep formatting-only changes separate from substantive logic
  changes. Show that preserved technical behavior and payload schemas match
  the reference.

### LU-11 — JavaScript maintainability and automated browser verification

- **Objective and evidence:** Protect interactive behavior while improving
  readability. The [shared template](../viewer_assets/base.html) mixes dense
  JavaScript, HTML, and CSS. [Renderer tests](../tests/test_viewer_renderer.py)
  inspect rendered source but do not exercise browser interactions.
- **Dependencies and uncertainty:** Identify representative interaction
  checks alongside the L2 baseline (LU-01); implement focused browser checks
  with L4 work (LU-03/LU-12). The diversion viewer experienced local Edge
  headless shutdown instability while Chrome completed repeated runs. Do not
  change land-use browser infrastructure on that basis; select and verify
  tooling for this repository on its own merits.
- **L4.1 decisions:** D01 retains the custom canvas map and chart without
  adding Leaflet or a frontend framework. D02 uses Python standard-library
  test code to drive an installed Chromium-based browser and makes browser
  verification required in hosted CI. D03 keys chart values by stable
  category/group identity rather than display labels; labels remain
  presentation-only.
- **L4.1 implementation and owner-authorized additions:**
  `updateMapLegend` creates text and DOM elements instead of interpolating
  configured labels into `innerHTML`. `prepare_template` validates the
  expected occurrence counts for chart-identity and label-escaping
  substitutions. Standalone export validates its API, startup, and script
  insertion markers before embedding snapshot data, so user data containing
  startup-like text is not rewritten. Chart rows store values keyed by
  technical identity, preserving duplicate labels and a category named
  `date`. The new browser suite exercises synthetic current and
  historical-NAIP viewers through local serving, standalone HTML, and static
  export in Chrome and Edge, including selections, chart readouts, CSV/PNG
  exports, literal markup-like text, independent source intervals, and
  missing-versus-zero coverage. A focused regression checks missing and
  duplicate standalone markers. CI explicitly requires Edge and selects it
  for the maintained test run.
- **L4.1 verification evidence:** The locally installed Chrome and Edge
  passed all 12 browser/deployment/imagery combinations; all four tests in
  `test_browser_verification.py` passed. All 114 maintained tests passed,
  including the three snapshot-deployment tests run under `python -S`; Ruff
  formatting passed for all 21 checked files, and `git diff --check` was
  clean. In both imagery modes, the baseline and candidate SQLite databases
  and manifests were byte-identical. Static data files matched after gzip
  decompression, and standalone non-manifest data blocks were byte-identical.
  Expected HTML differences are limited to the updated viewer template and
  the repaired exact standalone-manifest round trip. Static non-HTML exports
  have identical content; their gzip wrappers differ only in timestamp
  metadata. The static README is byte-identical. Independent review accepted
  this baseline; the owner-authorized R01–R04 additions and hosted CI are
  tracked below. The pre-change browser run reproduced the
  configured-label rendering, startup-like template substitution, and chart
  identity defects. These functional checks do not establish full interface
  standard conformance, accessibility, or owner visual acceptance.
- **L4.1 conditional-acceptance additions (owner-authorized):** The existing
  browser test file now covers shift-click add/remove,
  geometry-domain reset, selection clearing, configured overlapping-group
  precedence and exact-once membership, property-like category labels, and
  literal Unicode/quoted/ampersand/markup-like text. A multi-year unconfigured
  snapshot checks built-in grouping, chart values, map percentages, and CSV
  output. A test-instrumented standalone copy is also opened with `file://`;
  generated standalone content remains unchanged. The operational reference
  SQLite identity is recorded outside the repository; no rows or tables were
  queried.
- **Stage 5B coordination and future requirements:** The owner-reported
  acceptance and separately supplied handoff reference are recorded above.
  Until an integrated land-use assessment is authorized, retain the current
  map and Viewer Interface Standard v1.0. Future work should evaluate the
  owner-described safe-rendering and presentation requirements for literal
  descriptive text, stable category/group identity, map navigation, chart
  readouts, and exports using reviewed examples. The separately supplied
  handoff contents were not independently inspected for this record; do not
  infer implementation details or current land-use conformance from the other
  viewer's acceptance.
- **L4.1 supplemental local verification:** Chrome and Edge passed 28 browser
  runs: 12 configured local/standalone-HTTP/static cases, 12 unconfigured
  local/standalone-HTTP/static cases, and four configured direct-file cases,
  covering both imagery modes. The maintained suite passed 116 tests,
  including the existing `python -S` deployment tests; Ruff formatting and
  `git diff --check` passed. For the unconfigured fixture, 1993 map values
  were 14 and 24 acres and percentages were 140% and 120% against known
  10- and 20-acre elements; 1990 values were 11 and 21 acres and 110% and
  105%. The map query selected the interval ending 1993-10-01 for the July 1,
  1993 display; the corresponding chart/CSV interval remains
  1992-10-01 through 1993-10-01. Map pointer-handler checks are not complete
  OS-driven gestures. Geographic modes are exercised, but the interface has
  no separate geographic filter control. Hosted CI and conditional
  independent acceptance were pending at the time of this supplemental local
  run; see final hosted CI evidence below.
- **Final L4.1 acceptance and hosted CI (December 8, 2026):** GitHub Actions
  run [#8](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48108677569)
  succeeded on commit
  `9593056d6b6d2ade0940e16a020e50e7549fc3ed`. On the Windows 2025 runner,
  dependency installation and integrity checks, environment and exact-pin
  verification, Ruff formatting, and the complete maintained suite all
  passed: 118 tests, no skips. The run selected Microsoft Edge
  158.0.4370.45 and passed all 14 headless browser reports across current and
  historical-NAIP imagery, configured and unconfigured snapshots, local and
  exported deployments, and the standalone `file://` case. The preceding
  run #7 stopped before tests because its PowerShell `--version` preflight
  treated Edge's nonzero process status as a launch failure despite printing
  a version banner. The follow-up commit removed that unreliable gate;
  version output is recorded while actual browser startup and behavior are
  verified by the headless tests. This completes L4.1 acceptance evidence.
  LU-11 remains open for its other proposed work; L4.2 has not started.
- **Preliminary acceptance:** Record baseline interactions, then exercise
  selection, charts, exports, and imagery controls in both imagery modes
  with updated code. Maintain appropriate JavaScript and browser checks,
  synthetic-only fixtures, and explicit browser availability; required
  browser checks must fail rather than be silently skipped. Do not impose
  diversion's 160-test count as a target. Keep
  standalone HTML and preserve its technical results; do not introduce a
  frontend toolchain merely to reformat source. Include focused failure
  injection for authorized output-publication changes: input/configuration/
  output collisions and aliases (including hard links), unique temporary
  paths, explicit overwrite, failures between related outputs, prior-output
  preservation, and ordinary-failure rollback where appropriate. Treat a
  retained snapshot as independently useful if later HTML export fails. These
  checks do not promise recovery from abrupt termination or a fully atomic
  multi-file transaction. Establish meaningful browser regression coverage
  before extensive presentation changes. Treat model- and
  configuration-derived descriptions as literal data, preferring
  `textContent`, DOM properties, and context-specific escaping. Where
  appropriate, give Leaflet tooltip APIs DOM elements containing literal text.
  Preserve punctuation, Unicode, and markup-like characters; prevent template
  substitutions from reinterpreting previously inserted data. Validate
  required template targets and expected occurrence counts, and preserve safe
  embedded-JSON encoding with exact data round trips. Add meaningful synthetic
  Python and JavaScript regression tests and verify applicable behavior in
  local serving, standalone HTML, and static export in both imagery modes.
  Consider actual Leaflet verification where consequential.
- **Restricted-coverage export check (owner direction, December 7, 2026):**
  When standalone exports can cover less than the full snapshot period (see
  LU-12), verify that a standalone viewer with restricted historical coverage
  reproduces the corresponding values from the full SQLite snapshot.
- **Output-publication follow-up (assigned to L4.4; LU-09 remains closed):**
  Coordinate with LU-04 to assess collision and alias handling, explicit
  overwrite behavior, partial publication, and prior-output preservation for
  snapshot, standalone, and static exports. Keep snapshot generation and
  existing snapshot-based deployment available; do not claim atomicity across
  multiple artifacts or reopen LU-09 solely for this deferred work.

### LU-12 — Interface, version metadata, charts, accessibility, and export alignment

- **Objective and evidence:** Apply the [interface standard](viewer-interface-standard.md)
  to observable land-use behavior. The template already has navigation,
  selection, chart, and CSV/PNG controls; L1.1 found gaps in shared styles,
  version metadata, and evidence of browser conformance.
- **Dependencies and uncertainty:** Coordinate LU-03 and LU-11 with diversion
  Stage 5. Actual rendered conformance, browser behavior, and accessibility
  have not been assessed against the standard.
- **Preliminary acceptance:** Verify the approved layout, navigation, map
  styles, chart readouts, and export conventions where applicable. Show
  distinct software, interface, dataset, and schema version information and
  structured dataset identity/development-release status in the appropriate
  interface or provenance records. Assess separate portable build and export
  provenance with an independent `report_schema_version`; a `declared_dataset`
  that distinguishes staff declarations from verified technical facts; input
  file records (`filename`, `model_relative_path`, `bytes`, `sha256`); hashes
  for project configuration, presentation configuration, and viewer template;
  effective build settings and UTC timestamp; actual Git revision,
  `uncommitted_changes`, and `revision_status`; actual installed reader and
  dependency versions; generated artifact hashes computed from written bytes;
  and technical validation results and warnings. Omit automatically
  generated absolute private paths, but review user-supplied text and filenames
  explicitly for distribution because hashes do not redact them. Keep
  execution-specific provenance out of the application runtime manifest
  unless required by a reviewed technical need; avoid self-referential hashes
  and unnecessary nondeterministic changes to generated artifacts. Preserve
  standalone export from an existing SQLite snapshot without original IWFM
  inputs. Coordinate saved project configuration, descriptive metadata,
  presentation settings, and portable provenance with diversion Stage 5, but
  require a dedicated compatibility and architecture assessment before
  implementation. Keep repositories independently buildable and configuration
  meanings separate. Check focus, keyboard operation, and readable status
  messages without changing technical meaning. The exact provenance-report
  architecture remains subject to project-owner approval.
- **Cross-viewer interface acceptance:** Use accepted diversion Stage 5A as
  the shared visual-foundation reference. Assess a dataset-aware header and
  responsive About panel; distinct dataset, software, interface,
  configuration, and design-token versions; and actual coverage, build
  revision, and dirty-state information when known. Verify accessible labels,
  keyboard focus, selection and pressed states, and safe rendering of
  descriptive metadata. Show descriptive subbasin names alongside official
  identifiers and follow land-use-led map-navigation and boundary
  conventions. Align chart-hover labels, colors, units, precision, and
  missing-data presentation. Adapt diversion-led standardized exports and
  consider spreadsheet formula interpretation if free-text CSV fields are
  introduced. Preserve comprehensive historical SQLite coverage and
  independently configurable narrower standalone export periods. Complete
  the dedicated configuration and portable-provenance architecture
  assessment before consequential implementation.
- **Snapshot and export periods (L4.4a accepted):** The optional
  `standalone_export_period` project setting and standalone exporter year
  arguments select standalone coverage from a previously built SQLite snapshot
  without rebuilding IWFM inputs or changing stored values or original source
  endpoints. With no bounds, the standalone viewer retains every stored
  interval; with a start only, it retains the interval active on January 1
  and all subsequent intervals through each source's actual final endpoint.
  An explicit end year requires every source to cover December 31 and clips
  chart/download coverage at the following January 1. July 1 display years
  are separate. Local serving and static export remain full-snapshot deployments.
- **L4.4a.1 acceptance:** Independent review accepted the coverage
  architecture, reviewed patch, and evidence. C01 rejects null period
  objects and null or invalid supplied bounds in both project formats.
  C02 records the original common endpoint and source schedules separately
  from effective viewer coverage; the viewer's legacy `coverage_end`
  reflects the common endpoint after any end bound. C03 verifies populated
  multi-year queries, grouped and multi-element values, zero versus
  unavailable coverage, independent tails, keyboard inspection, both CSV
  scopes, and PNG chart painting without changing the export formats.
  The operational 2015 start-only demonstration preserves July 1 maps
  through 2024, nonponded/native/urban coverage through September 30, 2024,
  and ponded coverage through March 31, 2025. The SQLite and on-disk
  manifest hashes remained unchanged. A complete 2015–2024 bounded
  export remains unsupported by that snapshot.
- **Accepted implementation and verification:** Commit
  `96691f8f5566fa44e4970a8620e8a8c7107646df` passed 146 maintained tests
  locally without skips, including 50 actual Chrome/Edge browser records
  with 1,910 passing assertions. Six standalone deployment tests also
  passed under standard-library-only Python. Hosted
  [run 48481173602](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48481173602)
  and [job 148928878949](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48481173602/job/148928878949)
  passed on Windows 2025 with pinned CPython 3.13.13, dependency integrity
  and Ruff checks, and 146 maintained tests without skips. Actual Edge
  158.0.4370.45 returned 25 passing browser records and 955 passing assertions.
- **L4.4b.1 export modernization (accepted after L4.4b.1b):** Replace the
  separate CSV scope selector/download action with a compact accessible scope
  disclosure; organize CSV output analytical-first, preserve available
  numeric precision, warn and ask before exporting formula-risk text, and use
  portable dataset-aware filenames. Produce standalone technical PNG figures
  through the shared chart painter, retaining selection, dataset, coverage,
  dates, units, and category colors while excluding transient inspection
  state. Preserve source values, intervals, category identity, chart behavior,
  and deployment modes. This bounded candidate does not implement a portable
  provenance architecture.
- **L4.4b.1a corrections (reviewed favorably; refined by L4.4b.1b):** E01 keeps the CSV scope menu compact, responsive, and within its
  actual hit area. E02 uses export-specific technical-figure typography and an
  adaptive multi-column legend. E03 detects formula-risk text, including
  tabs, line breaks, and invisible prefixes, and requires confirmation before
  export. E04 uses canonical dataset-aware `landuse` filenames while
  retaining compatible configured prefixes. Focused browser regressions cover
  these behaviors and the distinction between unavailable coverage and a
  covered zero. E05 contains actual operational exports for Element 5272's
  combined rice series, Subbasin 18's three rice categories, and Element
  32064's 20 nonponded categories, plus a restricted-period viewer. The
  July 1, 2024 readout for Element 32064 contains 13 positive values and seven
  covered zeros. The examples, refreshed standalone viewers, screenshots,
  maintained-suite log, structured browser records, deployment log, and
  artifact identities are retained in the external review evidence. No
  operational inputs were rebuilt; the accepted SQLite and manifest hashes
  remain unchanged.
- **L4.4b.1a verification (not owner acceptance):** The maintained suite
  passed 146 tests, including 50 actual Chrome and Edge browser records with
  2,158 successful assertions and no skipped tests. Six standard-library-only
  deployment tests passed under `python -S`; Ruff reported 27 files already
  formatted. `git diff --check` exited successfully, with only working-copy
  CRLF-to-LF notices for three modified files.
- **Owner manual export verification:** The owner manually generated and
  reviewed a Kings Subbasin technical figure with 20 nonponded series and an
  all-category analytical CSV from the L4.4b.1a viewer. These ordinary
  browser downloads establish operational download functionality and
  motivated the L4.4b.1b refinements.
- **L4.4b.1b dispositions (conditionally accepted after hosted CI):**
  - E01: The compact CSV scope menu and the Element IDs CSV button are
    hit-tested within the panel. Actual pointer activation of the PNG,
    both analytical CSV scopes, and the membership CSV was exercised with
    trusted pointer input; the captured Blob payloads match ordinary
    browser downloads byte for byte. Programmatic handler invocation remains
    separately covered by the maintained browser tests.
  - E02: Technical PNG figures use a "Land use history — <selection>"
    title, a model, version, and calendar-period subtitle, non-overlapping
    title, context, legend, plot, and footer blocks, 1/2/5-preferred acreage
    scales with four to six intervals, an "Acreage (acres)" axis title,
    year labels kept within the plot (including an endpoint tick), and a
    footer that retains declared dataset limitations and the gap wording.
  - E03: Formula-risk detection also covers whitespace preceding a tab or
    line break without a formula prefix. Cancellation and explicit
    confirmation remain verified; harmless text and numeric fields are
    unchanged. Spreadsheet safety is not guaranteed.
  - E04: Filenames omit the redundant legacy `C2VSimFG_v1_5_landuse`
    prefix, retain intentional custom prefixes, omit zone descriptions that
    only repeat the identifier, and identify selections of more than ten
    elements by count and a 12-digit hash.
  - E05: Final operational evidence uses the unchanged accepted snapshot
    and historical-reference declaration: single-series, Kings 6- and
    25-series, and bounded 2019–2022 PNG figures; Kings all-category and
    element-membership CSVs; and a 45-element multi-element selection.
  - E06: Analytical CSVs replace the repeated `element_ids` column with
    `selection_identity` and `selected_element_count`. The Kings
    all-category CSV fell from 8,136,017 to 775,465 bytes with identical
    analytical columns across all 588 records.
- **Analytical CSV and element-membership conventions:** One analytical row
  per interval and series retains intervals, category identity, acres,
  percentages, coverage status, and source-interval details.
  `selection_identity` has the form `<type>:<key>|elements:<n>|fnv1a64:<hash>`
  for a single element, subregion, or zone, and
  `elements|elements:<n>|fnv1a64:<hash>` for multi-element selections; the
  64-bit FNV-1a hash
  of the dataset, selection type and key, and sorted unique element IDs is a
  compact consistency check, not a cryptographic identity. A separate
  Element IDs CSV lists one row per element with the same identity, element
  area, subregion, and zone assignment status (`assigned`, `unassigned`, or
  `zones_not_configured`). Export stops with an error if membership and
  selection disagree.
- **L4.4b.1b implementation and verification:** Commit
  `19a51664ca6a0aade6cf9f3d98461a1fe4d16502` passed 146 maintained tests
  locally without skips, including 50 actual Chrome/Edge browser records
  with 2,338 passing assertions, six standard-library-only deployment
  tests, Ruff formatting, and `git diff --check`. Hosted
  [run 48639138040](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48639138040)
  passed on attempt 2
  ([job 149488520426](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48639138040/job/149488520426))
  on Windows 2025 with pinned CPython 3.13.13, dependency integrity and Ruff
  checks, and 146 maintained tests without skips. Actual Edge 158.0.4370.61
  returned 25 passing browser records and 1,169 passing assertions. Attempt 1
  ([job 149483573672](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48639138040/job/149483573672))
  failed only because one restricted-coverage probe exceeded its 10-second
  startup wait; it recorded no browser errors, and the unchanged commit passed
  on rerun. The accepted
  SQLite and manifest hashes remained unchanged, and no operational inputs
  were rebuilt.
- **L4.4b.2 authorization and implementation (accepted December 11, 2026):**
  The owner authorized the bounded D06 package for portable snapshot/export
  provenance and safer output publication. Independent review accepted the
  principal architecture and P01–P05 corrections. The accepted implementation
  adds versioned sidecars, compact portable viewer metadata, staged output
  validation, explicit overwrite scopes, and recoverable ordinary-failure
  handling. Declared dataset identity remains separate from measured facts;
  original IWFM inputs are not reverified during snapshot-only exports.
  Numerical calculations, geometry, geographic assignments, dependencies,
  and shared standards are outside this change.
- **P01–P08 dispositions:** P01–P05 were accepted in the preceding review.
  P06 generated and independently checked representative snapshot-build,
  standalone-export, and static-export provenance, including configured-zone
  source/copy identities and the static ownership inventory. P07 records
  explicit, repository-default, and inherited design-token origins accurately;
  standalone and static tests cover all three, including inherited tokens
  after removal of their original file. P08 verifies serving and both export
  modes report unavailable revisions in source distributions without Git
  metadata, including a copy nested in an unrelated repository.
- **L4.4b.2 local verification (December 11, 2026):** The final maintained
  suite ran 187 tests: 186 passed, one Windows symbolic-link permission test
  was skipped (`WinError 1314`), and there were no failures. Actual Chrome
  158 and Edge 159 verification produced 50 passing browser records and 2,338
  passing assertions. Thirteen standard-library-only deployment tests and
  nine focused provenance tests passed; the focused publication suite passed
  14 tests with the same symbolic-link permission skip. Ruff confirmed 31
  Python files formatted, and `git diff --check` passed. Two earlier targeted
  Windows deployment runs encountered transient `WinError 5` during directory
  promotion; the affected cases passed in isolation and the final full suite
  passed without failures or waived checks.
- **Accepted implementation and hosted CI:** Commit
  `634efbc9c01bf0e4050e58750c7c79a0e03b4eb8`
  ([hosted CI run 48854972731](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48854972731))
  passed on `windows-2025`. It ran all 187 maintained tests with no skips or
  failures and required actual Microsoft Edge 158.0.4370.61 execution: 25
  passing browser records and 1,169 passing assertions across current and
  historical-NAIP imagery and the tested deployment modes. Dependency
  integrity, pinned-environment checks, and Ruff formatting passed.
- **D06 implementation record:** The
  [D06 decision record](d06-decision-proposal.md) documents the authorized
  behavior and remaining filesystem limits. It does not approve licensing,
  release, or external distribution. Legacy snapshots without build
  provenance remain usable; unmarked static sites require a new output
  directory rather than in-place overwrite.
- **Configuration defaults (owner direction, December 7, 2026):** In
  coordination with LU-03, evaluate explicit ZoneBudget file selection and
  consequential model-specific defaults. Do not apply C2VSimFG-specific
  defaults silently to other IWFM models.
- **L4.3 side-panel requirements (owner visual review, December 8, 2026):**
  L4.3 shall:
  - Minimize unnecessary scrolling in both side panels.
  - Evaluate relocating Map appearance onto the map, following the diversion
    precedent.
  - Reduce redundant padding, headings, and nested containers.
  - Prioritize primary geographic and thematic navigation.
  - Keep chart-category selection readily accessible.
  - Move download controls near the beginning of the chart section.
  - Consolidate the fixed chart readout and legend into the planned dynamic
    legend.
  - Avoid unnecessarily large empty chart and readout areas when nothing is
    selected.
  - Preserve useful land-use-specific functionality.
  - Evaluate both the initial view and views with selected records at
    representative laptop viewport sizes.

  **L4.3 implementation (pending independent and owner acceptance):** Map
  appearance is a compact overlay on the map; the left panel prioritizes
  thematic controls and geographic navigation; selected-feature context
  reports geographic identities and acreage; and selected records can be
  brought into view. Chart-category selection remains available in the explore
  panel, while CSV/PNG controls lead the history section. Empty chart, legend,
  readout, export, and map-date areas are hidden until a selection exists.
  The chart has a floating, keyboard-inspectable interval readout and a
  persistent dynamic legend. Map-date values initialize the legend; pointer or
  keyboard inspection opens the floating readout, pointer exit hides the
  tooltip while retaining the last inspected date and values, and Escape
  restores map-date values. Configured chart-group toggles are respected even
  when a map selection exactly matches a configured group (V04). The same
  structured canvas painter serves the interactive chart and existing PNG
  renderer. The domain, subregion, and subbasin overlays use the validated
  design tokens. Focused browser checks cover the overlay, navigation,
  selection zoom, tooltip/readout state, keyboard chart inspection,
  interval/missing-value behavior, and both imagery modes across supported
  deployments. Initial and selected-record layouts were captured at CSS
  viewports 1366×768, 1536×864, and 1920×1080; both states were also captured
  at 640×900. Map appearance, disabled domain boundary, and chart-inspection
  states were captured at 1366×768. No geographic filter or comparison-series
  behavior is introduced. Scientific values, source-specific intervals,
  map-year query date, missing-versus-zero semantics, category identities and
  colors, CSV schema and value precision, PNG dimensions, and export framing
  remain unchanged. The chart plot itself is intentionally repainted through
  the shared interactive/export painter.
  **L4.3 final local verification (December 8, 2026; pending independent and
  owner acceptance):** The maintained suite passed 132 tests with no skips.
  All 42 browser result pages passed across Chrome and Edge. The four
  standard-library-only snapshot deployment tests passed under `python -S`.
  Ruff reported 25 files already formatted; `git diff --check` passed. The
  full test run emitted one non-failing pandas `ResourceWarning` about an
  unclosed SQLite connection; its cause was not isolated. The representative
  standalone viewer was regenerated from the accepted snapshot without
  rebuilding numerical inputs; the snapshot remained 219,484,160 bytes with
  SHA-256
  `F49D467F33D514F743F611CAF6ECC5911270DA0AFC5355D3EBDDA36BC78E656C`
  before and after export. Screenshot files and their hashes are listed in
  the external verification evidence.
- **L4.3a visual-reference refinement (December 9, 2026; pending independent
  and owner acceptance):** Compared the rendered land-use viewer with the four
  owner-supplied Stage 5E screenshots and the accepted diversion viewer
  presentation source. The details-panel design token now matches the
  diversion viewer's 420-pixel width and 340-pixel minimum. Map appearance is
  a 256-pixel maximum overlay with a full-width opacity control; the desktop
  chart height is intentionally reduced to 210–320 pixels to limit scrolling,
  while narrow layouts retain their dedicated sizing. A selected subregion
  now shows its subbasin count and acreage at a glance, with all configured
  subbasin names and ZoneBudget IDs available as text in a collapsed
  disclosure. Pointer exit intentionally hides the chart tooltip while
  retaining the inspected values in the legend until Escape restores the
  map-date readout. Selection identities, acreage, chart values, units, dates,
  source intervals, and export payloads are unchanged.
- **L4.3a final local verification (December 9, 2026; pending independent
  and owner acceptance):** The maintained suite passed 132 tests. Its 41
  browser result records covered 21 Chrome and 20 Edge runs, with 1,356
  assertions and no failures. The four standard-library-only snapshot
  deployment tests passed under `python -S`; Ruff reported 25 files already
  formatted; `git diff --check` passed. Two non-failing pandas
  `ResourceWarning`s reported unclosed SQLite connections. The refined
  standalone viewer was exported from the accepted snapshot without rebuilding
  it; the database and manifest hashes remained
  `F49D467F33D514F743F611CAF6ECC5911270DA0AFC5355D3EBDDA36BC78E656C` and
  `BE0CEA87021F65A8CC00F4402EC58585C89E73AE245F38F8B77BA386A8A084D1`.
  The candidate viewer, before-and-after screenshots, and a relative-path
  screenshot inventory are retained in the external L4.3a refined-viewer
  evidence directory. Screenshot raster sizes were verified against CSS
  viewports of 1366×768, 1536×864, and 640×900.
- **L4.3a chart-inspection refinement (December 9, 2026; pending independent
  and owner acceptance):** The floating tooltip is sized to its content and
  never scrolls internally. It shows a short date heading, then one compact
  row per series with a color sample, category name, and acres. Candidate
  positions on either side of the cursor are scored against the rendered
  stepped series, and the position hiding the fewest plotted points is used.
  The plot interior is preferred; compact charts may use the axis margins
  rather than cover the cursor. One to three series always list values. Four
  or five series list values only when the tooltip covers no more than 30% of
  the plot and fits beside the cursor. Larger selections, or plots without
  room, show the date, series count, and a reference to the value table. The
  cursor line and a value marker for every covered series are drawn in all
  cases. The
  dynamic legend is now a table (sample, Category, Acres, % of selected area)
  with right-aligned tabular numbers and the date shown once above it,
  labelled Map date, Inspected date, or Last inspected. Every selected series
  is listed, including covered zeros and "No coverage" rows. Duplicate
  category names show their category IDs. Pointer exit or keyboard blur
  retains the last inspected values. Escape or a "Show map date" button
  restores the map date. The stepped-interval, denominator, and coverage
  explanation moved to a collapsed "About these values" disclosure;
  source-interval details and map-date category values remain available.
  Display precision is: acres to whole numbers at 100 or more, one decimal
  from 1 to 100, two decimals below 1, and "<0.01" for small nonzero values;
  percentages to one decimal, with "<0.1" for small nonzero shares. The
  details panel reserves its scrollbar gutter so a growing table cannot
  resize the chart during inspection. Calculations, category identities,
  source intervals, chart combination (including V04), and CSV and PNG export
  semantics are unchanged.
- **L4.3a chart-inspection verification (December 9, 2026; pending
  independent and owner acceptance):** The maintained suite passed 132 tests
  with no skips. Its 42 browser result records (21 Chrome, 21 Edge) passed
  1,430 assertions, including tooltip fit, cursor clearance, and no tooltip
  scrolling for 1, 2, 5, and 20 series; legend coverage of zero and
  unavailable rows; pointer-exit retention; reset; and keyboard inspection.
  The four snapshot deployment tests passed under `python -S`. Ruff reported
  25 files already formatted, and `git diff --check` passed. Two non-failing
  pandas `ResourceWarning`s recurred. A candidate standalone viewer was
  exported from the accepted snapshot to a new external directory; the
  database and manifest hashes were unchanged. Real CDP pointer and keyboard
  events produced 13 screenshots for 1, 2, 5, and 20 series, covering hover,
  pointer exit, keyboard ArrowRight, End, and blur, Escape, the "Show map date"
  button, and the expanded notes. Captures were made at 1366×768 and 640×900;
  each PNG raster matched its CSS viewport. The measurements and a
  relative-path screenshot inventory are retained with the candidate. Still
  open for L4.3a visual acceptance: compact controls, download placement,
  map-appearance button sizing, and panel organization.
- **L4.3b owner visual-review refinements (December 9, 2026; pending
  independent technical and owner acceptance):** The final explore/map/detail
  panel structure is supplied as maintained static markup rather than created
  and relocated at startup. Primary geographic and thematic controls are
  compact; category lists scroll independently; Map appearance is a
  content-sized map overlay; and CSV/PNG actions lead the history section.
  Configured geographic terminology and names are used in selected-record
  summaries, while internal ZoneBudget IDs and subbasin details remain
  available in a collapsed disclosure and in navigation when needed to
  disambiguate names. Chart readout rows are ordered by unrounded acreage,
  descending, with stable source-order ties and covered zero before
  unavailable values; this changes display order only, not chart series,
  category identities/colors, calculations, or export order. Keyboard
  navigation advances across strict source-date boundaries and End selects the
  last included day before the exclusive endpoint. Resize repainting retains
  the inspected date and values. Acreage ticks retain readable nonzero
  precision, and calendar-year tick density adapts to plot width. Domain,
  subregion, and subbasin boundaries are drawn as separate role-aware layers
  using the existing v1 token contract; domain-specific color/width settings
  remain a future compatibility-reviewed schema/standard proposal. Interface
  Standard v1.0 is unchanged.
- **L4.3b finding dispositions (pending acceptance):** V01 side-panel
  scrolling is reduced and measured at 1366×768 and 1536×864; narrow 640×900
  layouts continue to scroll normally, and unusually large selection tables
  may require right-panel scrolling. V02 common controls and spacing are more
  compact, but remaining hard-coded presentation values mean no complete
  token-conformance claim is made. V03 places downloads at the beginning of
  the chart section and keeps detailed source and map-date information
  expandable. V04 combined-series expansion remains fixed and regression
  tested. V05 retains the content-sized, non-scrollable tooltip and tabular
  legend, with adaptive value summaries and persistent inspection state. V06
  moves technical IDs out of the selected-area summary, but does not claim
  exhaustive label-density evaluation for every dataset and zoom. V07 scores
  tooltip positions against the plot and cursor; constrained layouts may use
  axis margins, so not every plotted point is guaranteed to remain uncovered.
  V08 descending-acreage readout order is restored without reordering plotted
  or exported series.
- **L4.3b technical follow-ups:** Static template composition is checked
  fail-closed by renderer tests. Geography wording remains configuration
  driven; keyboard interval semantics and resize state have focused browser
  coverage; existing zero/unavailable distinctions and export payloads remain
  intact; and boundary drawing preserves the current token schema. Browser
  evidence covers one, two, five, and twenty displayed series, pointer and
  keyboard inspection, pointer exit, reset, resize, both imagery modes, and
  desktop and narrow layouts.
- **L4.3b final local verification (December 9, 2026; pending independent
  technical and owner acceptance):** The maintained suite passed 134 tests.
  Its 42 browser records (21 Chrome and 21 Edge) passed 1,650 assertions with
  no failures. Four standard-library-only snapshot deployment tests passed
  under `python -S`; Ruff reported 25 files already formatted;
  `git diff --check` passed, with two non-failing `ResourceWarning` lines. The
  accepted operational SQLite snapshot and manifest remained unchanged at
  SHA-256 `F49D467F33D514F743F611CAF6ECC5911270DA0AFC5355D3EBDDA36BC78E656C`
  and `BE0CEA87021F65A8CC00F4402EC58585C89E73AE245F38F8B77BA386A8A084D1`.
  The candidate standalone viewer and matched 1366×768 before/after captures
  are retained externally; the hover capture retains the rendered tooltip
  after a real pointer inspection for screenshot acquisition, and the
  separate after-exit capture verifies persistent readout behavior. The
  browser suite measured panel fit at 1366×768 and 1536×864 in both imagery
  modes, and stacked scrolling at 640×900. Owner visual acceptance remains
  open at that checkpoint; see L4.3c acceptance below.
- **L4.3c acceptance (December 9, 2026):** Independent review verified the
  L4.3b patch and source identities, screenshots, focused tests, JavaScript
  syntax, chart ordering, and keyboard interval behavior. The owner reviewed
  the operational viewer and accepted the overall L4.3 visual direction.
  The three remaining conditions were corrected and verified:
  - **R01 / V09:** Entering subregion or configured zone mode activates only
    its available boundary overlay. Element mode preserves settings, and
    users can turn off the activated layer without subsequent map updates
    turning it back on. Tests checked both checkbox states and canvas pixels.
  - **R02 / V08:** The value tooltip and table share descending unrounded
    acreage order, stable ties, and category identities and colors. Covered
    zeros precede unavailable values; duplicate names show category IDs.
    Chart painting and export order are unchanged.
  - **R03 / V06 / T01:** Map hover identifies the geographic feature, thematic
    category and value in the displayed unit, using literal text and the
    existing map data. Empty-selection headings use grammatical and
    configured wording. Internal IDs remain available in details and
    disambiguated navigation. This does not establish label density for
    every model and zoom level.
- **Remaining L4.3 finding dispositions:** V01 ordinary panel scrolling was
  reduced; large selections and narrow layouts can still scroll. V02 compact
  controls are accepted visually; full shared-token reconciliation remains
  open. V03 downloads lead the chart section; detailed export-control
  refinements are deferred. V04 combined-series expansion is fixed and
  regression tested. V05 the adaptive tooltip and persistent readout are
  verified. V07 tooltip placement avoids the cursor where possible, but
  constrained layouts can use axis margins. T02 keyboard navigation follows
  exact interval boundaries and stops before the final exclusive endpoint.
  T03 inspection state persists through resize and pointer exit and resets
  deterministically. T04 boundary roles and navigation use the current
  renderer and token contract; independent domain/subregion tokens are not
  part of this change. T05 populated-series and pixel/layout browser checks
  are retained, with logs, exit statuses, and browser records in the external
  final evidence. T06 maintains the static panel markup and bounded
  interaction changes; further embedded JavaScript and CSS maintainability
  work remains under LU-11.
- **Accepted implementation and verification:** Commit
  `e9dd8b09270210d656c932aa197d273daa121e56` passed local verification:
  134 maintained tests with no skips, 42 Chrome/Edge browser records with
  1,826 assertions, four standard-library deployment tests, Ruff format, and
  Git whitespace checks. At 1536 × 864 in current imagery, ordinary one-
  and three-series details panels fit their 809 px height in Chrome and
  Edge. The final operational viewer was exported separately and both the
  accepted SQLite and manifest hashes were unchanged. Hosted
  [run 48442722387](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48442722387)
  and [job 148798342177](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48442722387/job/148798342177)
  passed on Windows 2025 with pinned Python 3.13.13, dependency integrity
  and formatting checks, 134 maintained tests without skips, and 21 actual
  Microsoft Edge 158.0.4370.45 records with 913 passing assertions.
- **Deferred export and shared-standard work:** In L4.4, replace the CSV
  scope selector and separate download button with a compact, accessible
  action; move persistent CSV interval explanations into expandable context;
  finalize technical-figure layout and export typography. For eventual
  shared-standard reconciliation, evaluate remaining component tokens and
  independent domain/subregion styling tokens with compatibility review.
  Consider activating only the corresponding available overlay upon entering
  an exploration mode while preserving unrelated settings and honoring
  manual overrides until re-entry. Interface Standard v1.0 is unchanged.
- **Cross-viewer chart-export conventions (diversion Stage 5E, owner
  direction December 8, 2026):** Adapt these conventions for land use:
  - Standalone technical-figure PNG exports with concise titles, dataset and
    period context, readable axes, explicit units, legends, and interpretive
    footers.
  - Default 1440 × 1000 figure dimensions as an initial shared candidate,
    with additional height where land-use category legends require it.
  - Consistent interactive and exported chart painting; exported figures
    exclude transient tooltip and cursor state.
  - Analytical-first rectangular CSVs, with technical selection information
    and provenance columns afterward.
  - Numerical serialization that preserves the precision actually
    available.
  - Detection of spreadsheet formula risk, with a warning and explicit
    confirmation, without silently changing original source text.
  - Portable dataset-aware filenames with a short viewer token and the
    applicable selected period.
  - Preservation of land-use category colors, geographic identities,
    inclusive-start/exclusive-end intervals, stepped values, and the
    distinction between zero and unavailable values.

  L4.3 prepares for consistent interactive and export chart painting through
  the shared painter and makes download controls readily accessible.
  Substantive changes to PNG dimensions/content, CSV schema/precision,
  spreadsheet formula-risk handling, and portable filenames are reserved for
  L4.4. The Stage 5B and 5C handoff requirements remain in force; do not
  present them as completed by L4.3.
- **Proposed shared-standard reconciliation topics:** Header and About
  presentation; compact responsive panels; navigation, basemap, and
  boundary conventions; floating chart tooltips and dynamic legends;
  density-adaptive comparison styles where genuine comparison roles exist;
  tooltip contrast; technical-figure hierarchy and export typography; CSV
  organization and numerical precision; spreadsheet formula-risk handling;
  and portable filenames. Viewer Interface Standard v1.0 remains unchanged.
  A coordinated candidate v1.1 may be prepared during integrated acceptance,
  subject to review and approval.
- **V10 — Dynamic geographic boundary legend (owner preference, December 11,
  2026; assigned to L4.4c):** During integrated review, show compact legend
  entries for enabled and available geographic boundary layers, using their
  configured styling and geographic terminology. Omit zone-boundary entries
  when the model has no zone assignments. The land-use candidate derives
  entries from effective renderer state and includes the configured
  Bulletin 118 interpretation. The accepted diversion Stage 5F implementation
  already provides a corresponding renderer-style boundary legend
  (`578285bedd7172bbd66e98976aecdc54e41065a3`). Both implementations remain
  subject to final operational confirmation and coordinated standard review;
  v1.1 is not adopted.
- **V11 — Header and About control alignment:** Implemented in the L4.4c
  candidate using the shared semantic tokens while retaining land-use
  coverage, dataset status, and Bulletin 118 interpretation. Dataset-specific
  content and compact land-use controls are intentional variations.
- **V12 — Map appearance alignment:** Implemented with the accepted
  land-use panel order, terminology, and in-panel, outside-click, and Escape
  behavior. Land-use imagery, opacity controls, and selection tools remain
  viewer-specific; no basemap was added.
- **V13 — Equivalent side-panel typography:** Implemented through resolved
  presentation tokens. Panel dimensions and compact chart/category controls
  remain intentional viewer-specific variations rather than pixel-identical
  copies.
- **V14 — Chart styling consistency:** Existing chart behavior was retained
  and verified, including the “Calendar year” axis title, rotated acreage
  title, lighter gridlines, persistent readout, category colors, and stepped
  source intervals. No numerical values or interval semantics were changed.
- **V15 — Technical PNG and export conventions:** Implemented with concise
  qualified footers, generic case-preserving portable filenames, and the
  geographic-qualification fallback. PNG footers show the local export date,
  optional explicit figure notes, and coverage disclosures only where needed.
  Shared gaps and category-dependent availability are described without
  repeating the dataset status or the detailed source endpoints.
  Analytical precision, half-open intervals, CSV scopes, and membership
  behavior remain unchanged.
- **V16 — Interface Standard v1.1 conformance and coordination:** The
  L4.4c.3 matrix is a candidate assessment only. Interface Standard v1.0
  remains governing. Coordinated adoption, the corresponding diversion
  zoom-to-window icon update, and final operational acceptance are deferred.
- **L4.4c.2 owner-review corrections:** C05a preserves configured model
  capitalization in portable filenames; C05b renders configured geographic
  qualification in technical figures using the figure/legend/About fallback.
  C07 restores geographic search and selection by name and identifier; C08
  dismisses About without consuming outside interactions and restores focus
  on Escape; C09 uses the approved magnifier-and-dashed-window icon with the
  required tooltip; C10 fits selections and navigated geographies around
  visible map overlays; and C11 paints unique selected-element edges after
  fills while retaining internal boundaries. These land-use corrections do
  not change geography, calculations, or the diversion repository. The
  consolidated owner review and confirmation of C07-C11 are complete. The
  C12 footer wording correction keeps the approved subbasin qualification
  and removes the unrequested general notes. The historical reference does
  not supply a separate figure note. No further comprehensive owner
  operational testing is required; formal coordinated acceptance is separate.

### LU-13 — Release, licensing, technical documentation, and maintenance practices

- **Objective and evidence:** Make the release understandable, supportable,
  and suitable for external distribution. User and regeneration guides
  already explain data and build conventions; L1.1 found no tracked license
  or formal release policy.
- **Dependencies and uncertainty:** Coordinate with diversion Stage 6 and
  LU-06, LU-08, and LU-12. The applicable license, third-party redistribution
  terms, and responsibility for maintenance require owner decisions.
- **Preliminary acceptance:** Record approved licensing and distribution
  terms, verified Python/platform compatibility, versions and portable
  provenance, intended support and limitations, release verification
  results, and maintenance responsibilities. Explain technical
  interpretation, online imagery dependencies, data-sharing limits, and that
  owner acceptance of the historical reference is not external-release
  acceptance or accessibility certification. Include a distribution review
  for user-supplied dataset declarations, free-text notes, filenames, and
  metadata; portable hashes and omission of generated absolute paths do not
  by themselves establish that user-supplied content is safe to distribute.
- **External modeler documentation (owner direction, December 7, 2026):**
  Provide clear installation, supported-format, regeneration, migration
  (including from the retired legacy reader; see LU-09), and distribution
  instructions for external IWFM modelers. Include a generic example
  configuration or tutorial that does not depend on C2VSimFG-specific
  application assumptions.
- **Integrated release acceptance:** Include an integrated cross-viewer
  interface assessment and final safe-rendering and template-integrity
  verification. Address accessibility, licensing, external-modeler
  documentation, distribution review, and maintenance responsibilities
  before release.
- **Export documentation (diversion Stage 5E coordination):** The L4.4c
  regeneration guide documents figure contents and dimensions, explicit
  figure notes, conditional coverage disclosures, CSV column organization
  and numerical precision, the spreadsheet formula-risk warning and
  confirmation, and portable filenames. Continue integrated user-document
  review under LU-13, including the meaning of intervals and of zero versus
  unavailable values in exported data.

## L4 planning and deferred work

The proposed sequence is L4.1 browser verification and safe-rendering
foundation; L4.2 configuration and shared visual foundation; L4.3 maps,
geographic controls, and chart presentation; and L4.4 export capabilities and
integrated interface acceptance. L4.3 and L4.4a are accepted.
L4.4b.1 export modernization and the bounded L4.4b.2 D06 implementation are
accepted. The L4.4c.3 land-use candidate has completed consolidated owner
review and C07-C11 confirmation. The C12 closeout evidence records the final
footer wording checks and the operational candidate's clean source revision.
Formal coordinated acceptance is separate. Interface Standard v1.0 remains
governing and proposed v1.1 is not adopted. The candidate does not include
diversion changes, external distribution authorization, or L5 work.
LU-03 remains closed. LU-06, LU-11, LU-12, and LU-13 remain open for external
user acceptance, JavaScript maintainability, export work, portable
provenance, integrated verification, and
release preparation. L4.4 also includes the deferred LU-04/LU-09 output
safeguards. Preserve separate viewer builds and do not change shared
standards without explicit approval.
