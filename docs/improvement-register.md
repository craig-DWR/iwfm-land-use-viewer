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
| L2.2 | Plan a controlled historical regression reference: evidence, comparison methods, retention, and approvals. Do not establish a baseline yet. |
| L2.3 | Establish and verify the approved historical regression reference; keep it separate from later builds. |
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

## Candidates

| ID | Improvement | Priority | Proposed phase | Status |
|---|---|---|---|---|
| LU-01 | Controlled historical regression reference | High | L2 | Open |
| LU-02 | Dependency reproducibility, Ruff, and CI alignment | Medium–High | L3 / diversion Stage 4E | Open |
| LU-03 | Shared presentation settings and design tokens | Medium–High | L4 / diversion Stage 5 | Open |
| LU-04 | Repository and generated-artifact safeguards | High | L2 | Closed, December 6, 2026 |
| LU-05 | IWFM package compatibility, public readers, and private API dependency review | High | L3 | Open |
| LU-06 | Clean-environment and external-user acceptance | High before release | L5 | Open |
| LU-07 | Shared development standards and repository instructions | High | L2 | Closed, December 6, 2026 |
| LU-08 | Targeted technical correctness review | High | Early L3 | Open |
| LU-09 | Evaluate continued need for separate legacy and adapter processing paths | Medium–High | L3 | Open |
| LU-10 | Targeted Python maintainability improvements | Medium | L3 | Open |
| LU-11 | JavaScript maintainability and automated browser verification | Medium–High | L2 baseline / L4 implementation | Open |
| LU-12 | Interface, version metadata, charts, accessibility, and export alignment | Medium–High | L4 / diversion Stage 5 | Open |
| LU-13 | Release, licensing, technical documentation, and maintenance practices | High before release | L5 | Open |

### LU-01 — Controlled historical regression reference

- **Objective and evidence:** Preserve a reproducible record of historical
  viewer behavior before changing it. The [snapshot builder](../landuse_viewer_backend.py)
  records input hashes and dates, but L1.1 found no documented or tracked
  controlled land-use baseline. Reproducing historical output does not
  establish scientific correctness; that is a separate review (LU-08).
- **Dependencies and uncertainty:** Obtain owner approval of the reference
  dataset, access, retention location, and comparison methods in L2.2. No
  dataset was selected or processed in L2.1; external reference availability
  and appropriate numerical tolerances remain unknown.
- **Preliminary acceptance:** In L2.3, retain the approved input inventory and
  hashes, source revision, environment, build settings, snapshot and manifest,
  standalone exports, and representative numerical, geographic, and browser
  checks. Record what requires exact identity and what should be compared
  numerically or by observable behavior, with reasons for any tolerance.

### LU-02 — Dependency reproducibility, Ruff, and CI alignment

- **Objective and evidence:** Make installation and verification repeatable.
  Direct pins are in [requirements-adapter.txt](../requirements-adapter.txt)
  and [requirements-dev.txt](../requirements-dev.txt), but there is no
  complete dependency lock. The [PR workflow](../.github/workflows/python-format.yml)
  checks Python formatting only.
- **Dependencies and uncertainty:** Coordinate with diversion Stage 4E and
  LU-05. Decide supported Python coverage, whether a lock is appropriate, and
  where tests and any lint checks should run. Do not assume a new package
  version or CI browser is needed.
- **Preliminary acceptance:** Document and demonstrate a repeatable setup and
  run the approved focused checks with synthetic fixtures. Document which
  formatter, test, and any lint gates apply without changing build behavior.

### LU-03 — Shared presentation settings and design tokens

- **Objective and evidence:** Centralize common visual settings while keeping
  model-specific category colors and labels separate. The
  [presentation configuration](../model_configuration.py) already handles the
  latter; common styles are embedded in the [shared template](../viewer_assets/base.html).
- **Dependencies and uncertainty:** Coordinate with diversion Stage 5 and
  LU-12. The [interface standard](viewer-interface-standard.md#12-configurable-design-system)
  sets the direction; the token schema is not yet approved.
- **Preliminary acceptance:** Show that a shared map boundary color can be
  changed through configuration alone, followed by rebuilding and visual
  checks in both imagery modes. Keep readers, category colors, and technical
  results unchanged.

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

### LU-05 — IWFM package compatibility, public readers, and private API dependency review

- **Objective and evidence:** Preserve validation while reducing reliance on
  private APIs where justified. The [adapter](../iwfm_input_adapter.py)
  enforces an exact `iwfm-io` pin and uses private parsing primitives for
  supplemental format and category checks.
- **Dependencies and uncertainty:** Use LU-01 and LU-08 as reference points
  and coordinate version decisions with LU-02. Diversion findings on strict
  mode, numeric notation, and zone validation suggest cases to check, not
  confirmed land-use failures. Public API coverage is not yet established.
- **Preliminary acceptance:** Compare current and candidate public readers
  and existing guards using synthetic edge cases and the approved reference.
  Document compatibility, retained workarounds, and actionable diagnostics
  before recommending any reader or package change.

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
  install, build, and open the viewer; check representative selections,
  aggregation and exports in both imagery modes, including offline data
  access and understandable imagery failure behavior. Record limitations.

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

- **Objective and evidence:** Check that reported values reflect documented
  input meaning. The [date and data conventions](../README_landuse_regeneration.md#date-and-data-conventions)
  and [viewer interpretation](../README.md#viewer-controls-and-interpretation)
  describe July 1 queries, interval-end timestamps, acreage and percentages,
  and zone selection. L1.1 did not independently verify correctness.
- **Dependencies and uncertainty:** Use the LU-01 reference, small synthetic
  cases, and authoritative IWFM evidence where available. Record unresolved
  interpretation separately from disagreements with past behavior.
- **Preliminary acceptance:** Review temporal conventions and per-source
  coverage, category identities and groups, units, acreage and percentage
  calculations, missing versus zero, and geographic aggregation. Trace
  representative values from input through storage to displayed results and
  CSV/PNG exports; explain discrepancies and seek approval for corrections.

### LU-09 — Evaluate continued need for separate legacy and adapter processing paths

- **Objective and evidence:** Establish why both paths exist before deciding
  whether either should change. The [legacy and opt-in commands](../README_landuse_regeneration.md#opt-in-reader-and-static-export)
  differ in accepted inputs, units, and configuration; synthetic storage
  parity is checked in [test_iwfm_build.py](../tests/test_iwfm_build.py).
- **Dependencies and uncertainty:** Follow LU-01, LU-05, and LU-08, and
  confirm actual supported user workflows. Usage of each path and the range
  of models or snapshots that need it are unknown.
- **Preliminary acceptance:** Document use cases, compatibility, and
  safeguards for both paths, then compare retention and consolidation
  options. Recommend a change only with supporting evidence and an
  approved migration plan. Neither path is presumed removable.

### LU-10 — Targeted Python maintainability improvements

- **Objective and evidence:** Make technical logic easier to review where
  doing so solves a concrete problem. The [code map](../CONTRIBUTING.md#code-map)
  shows useful module boundaries; L1.1 noted that the backend spans geometry,
  snapshot storage, serving, and static exports.
- **Dependencies and uncertainty:** Prioritize specific findings from LU-08
  and use LU-01 and synthetic tests for comparison. The best boundaries
  depend on the work that needs to change, not on module length alone.
- **Preliminary acceptance:** Make small changes with clear responsibilities,
  traceable units and conventions, and focused tests. Show that preserved
  technical behavior and payload schemas match the reference.

### LU-11 — JavaScript maintainability and automated browser verification

- **Objective and evidence:** Protect interactive behavior while improving
  readability. The [shared template](../viewer_assets/base.html) mixes dense
  JavaScript, HTML, and CSS. [Renderer tests](../tests/test_viewer_renderer.py)
  inspect rendered source but do not exercise browser interactions.
- **Dependencies and uncertainty:** Identify representative interaction
  checks alongside the L2 baseline (LU-01); implement focused browser checks
  with L4 work (LU-03/LU-12). Browser tooling and CI scope are not yet decided.
- **Preliminary acceptance:** Record baseline interactions, then exercise
  selection, charts, exports, and imagery controls in both imagery modes
  with updated code. Keep standalone HTML and preserve its technical results;
  do not introduce a frontend toolchain merely to reformat source.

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
  distinct software, interface, dataset, and schema version information in
  the appropriate interface or provenance records. Check focus, keyboard
  operation, and readable status messages without changing technical meaning.

### LU-13 — Release, licensing, technical documentation, and maintenance practices

- **Objective and evidence:** Make the release understandable, supportable,
  and suitable for external distribution. User and regeneration guides
  already explain data and build conventions; L1.1 found no tracked license
  or formal release policy.
- **Dependencies and uncertainty:** Coordinate with diversion Stage 6 and
  LU-06, LU-08, and LU-12. The applicable license, third-party redistribution
  terms, and responsibility for maintenance require owner decisions.
- **Preliminary acceptance:** Record approved licensing and distribution
  terms, versions and provenance, intended support and limitations, release
  verification results, and maintenance responsibilities. Explain technical
  interpretation, online imagery dependencies, and data-sharing limits.
