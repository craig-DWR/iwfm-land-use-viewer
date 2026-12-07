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

The project owner reports that diversion Stage 4E.2b.2 completed with its
first GitHub-hosted CI run passing 160 tests, including seven JavaScript
tests. This is an implementation precedent, not an independently verified
land-use result or a target test count. Any land-use adoption must follow
baseline reproduction and its own compatibility checks.

## Candidates

| ID | Improvement | Priority | Proposed phase | Status |
|---|---|---|---|---|
| LU-01 | Controlled historical regression reference | High | L2 | Closed, December 6, 2026 |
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

- **Objective and evidence:** Make installation and verification repeatable.
  The L3.1a assessment found that adapter runtime requirements were declared
  separately from development tools, without a complete constrained runtime
  closure; the original PR workflow checked formatting only. L3.1a is complete.
- **L3.1b result (independently reviewed):** Added direct runtime requirements
  and a tested runtime constraints file. Retained `requirements-adapter.txt`
  as a compatibility wrapper. A new Windows x64 / CPython 3.13.13 environment
  resolved all 14 runtime pins using binary distributions; `pip check`, the
  85 existing tests, and the current Ruff formatting check passed. One
  adapter project build reproduced the accepted SQLite size and SHA-256 exactly; its manifest
  matched the accepted manifest, including all 14 source hashes from the
  frozen input manifest. The external candidate configuration, outputs, and
  build log are retained outside the checkout. This reproduces the controlled
  technical baseline; it does not establish scientific correctness or
  compatibility on other Python versions or operating systems.
- **L3.1c result (independently reviewed and accepted):** Committed the
  behavior-preserving Ruff alignment at 100 columns with double quotes, spaces,
  LF line endings, and Ruff 0.14.3. AST, comments, encodings, and tests were
  verified; the formatter changes are committed separately from dependency
  setup.
- **L3.1d implementation status:** The new CI workflow covers pull requests,
  pushes to `main`, and manual dispatch on Windows 2025 / CPython 3.13.13 x64.
  It uses full-SHA-pinned actions, contents-read permission, disabled checkout
  credentials, binary-only constrained installation, exact package checks,
  `pip check`, formatting, and the synthetic Python suite. Local checks do not
  establish successful GitHub-hosted execution. JavaScript and browser tests
  do not yet exist for this viewer and remain deferred to LU-11; they are not
  claimed or run here.
- **Dependencies and remaining work:** Coordinate with diversion Stage 4E and
  LU-05. Keep iwfm-io at 2.15.2 until the separate LU-05 compatibility review.
  Do not assume a new package version or browser test framework is needed.
- **Acceptance and status:** LU-02 remains open pending successful
  GitHub-hosted verification of L3.1d and independent acceptance.
  Continue using `requirements.txt` for direct runtime dependencies,
  `constraints.txt` for tested pinned runtime and transitive dependencies,
  and `requirements-dev.txt` for development tools. Use standard Python and
  pip tooling, independently verify Python/platform and package compatibility
  in a clean environment, and use the controlled dependency-upgrade procedure
  in [CONTRIBUTING.md](../CONTRIBUTING.md#install-and-run-tests). Do not
  automatically adopt diversion Python or package versions. Align formatting
  checks and maintained automated tests with Stage 4E, using synthetic fixtures
  only and no operational model inputs.
  Keep workflow permissions minimal and pin GitHub Actions to full commit
  SHAs. Report browser availability and skipped tests explicitly where
  applicable. Add lint gates only if justified; do not change build behavior
  or treat diversion's test count as a target.

### LU-03 — Shared presentation settings and design tokens

- **Objective and evidence:** Centralize common visual settings while keeping
  model-specific category colors and labels separate. The
  [presentation configuration](../model_configuration.py) already handles the
  latter; common styles are embedded in the [shared template](../viewer_assets/base.html).
- **Dependencies and uncertainty:** Coordinate with diversion Stage 5 and
  LU-12. The [interface standard](viewer-interface-standard.md#12-configurable-design-system)
  sets the direction; the token schema is not yet approved.
- **Preliminary acceptance:** Coordinate saved project JSON conventions as
  diversion's configuration work proceeds. Separate model configuration,
  descriptive dataset metadata, and presentation settings; record structured
  dataset identity and development/release status, and validate configuration
  strictly. Align common keys, path resolution, metadata responsibilities,
  and portable provenance through joint review, without deciding literal
  field names or schemas in this task. Alignment is bidirectional: preserve
  useful existing land-use configuration capabilities rather than assuming
  diversion conventions supersede them. Show that a shared map boundary
  color can be changed through configuration alone, followed by rebuilding
  and visual checks in both imagery modes. Keep readers, category
  identities/colors, and technical results unchanged.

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
- **Preliminary acceptance:** Prefer public `iwfm-io` APIs where technically
  appropriate. Compare current and candidate readers and existing guards
  using synthetic edge cases and the approved reference. Record actual
  installed reader versions and portable input-hash provenance. Document
  compatibility, retained workarounds, and actionable diagnostics before
  recommending any reader or package change.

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
  approved migration plan. The L2.3 parity result—3,416,385 element-area
  records, 23,849,621 category values, and 49,111 aggregate values matched
  for the frozen input set—is evidence of parity for that case, not proof
  that either path is unnecessary. Complete an independent compatibility
  and migration assessment before retiring either path. Neither path is
  presumed removable.

### LU-10 — Targeted Python maintainability improvements

- **Objective and evidence:** Make technical logic easier to review where
  doing so solves a concrete problem. The [code map](../CONTRIBUTING.md#code-map)
  shows useful module boundaries; L1.1 noted that the backend spans geometry,
  snapshot storage, serving, and static exports.
- **Dependencies and uncertainty:** Prioritize specific findings from LU-08
  and use LU-01 and synthetic tests for comparison. The best boundaries
  depend on the work that needs to change, not on module length alone.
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
  with L4 work (LU-03/LU-12). Browser tooling and CI scope are not yet decided.
- **Preliminary acceptance:** Record baseline interactions, then exercise
  selection, charts, exports, and imagery controls in both imagery modes
  with updated code. Maintain appropriate JavaScript and browser checks,
  synthetic-only fixtures, and clear reporting of browser availability or
  skipped tests. Do not impose diversion's 160-test count as a target. Keep
  standalone HTML and preserve its technical results; do not introduce a
  frontend toolchain merely to reformat source.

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
  interface or provenance records. Coordinate saved project configuration,
  descriptive metadata, presentation settings, and portable provenance
  (including actual reader versions and input hashes) with diversion Stage 5
  as its configuration conventions evolve. Keep repositories independently
  buildable and configuration meanings separate. Check focus, keyboard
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
  terms, verified Python/platform compatibility, versions and portable
  provenance, intended support and limitations, release verification
  results, and maintenance responsibilities. Explain technical
  interpretation, online imagery dependencies, data-sharing limits, and that
  owner acceptance of the historical reference is not external-release
  acceptance or accessibility certification.
