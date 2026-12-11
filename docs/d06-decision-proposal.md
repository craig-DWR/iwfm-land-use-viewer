# D06 — Portable Provenance and Safe Output Publication

**Status:** The owner approved D06 in full before L4.4b.2 began. Independent
review accepted the principal architecture and P01–P05 corrections. P06–P08
are implemented in commit `634efbc9c01bf0e4050e58750c7c79a0e03b4eb8`;
hosted CI run [48854972731](https://github.com/craig-DWR/iwfm-land-use-viewer/actions/runs/48854972731)
passed for that exact commit. The bounded implementation is accepted. This
approval is not release, licensing, or external-distribution authorization.

## Decision scope

The implementation adds two independently versioned records:

1. **Snapshot-build provenance**, describing how an SQLite snapshot and its
   manifest were produced.
2. **Viewer-export provenance**, describing how a standalone or static viewer
   was produced from a particular snapshot and template.

Keep declared dataset identity separate from facts verified by the build.
Exports from an existing snapshot remain possible when original IWFM inputs
are unavailable. A missing build record is reported as unavailable; an export
does not infer or invent original-input provenance.

## Implemented L4.4b.2 decisions

- New snapshots carry `snapshot-provenance.json`; standalone exports write a
  sibling `<html-filename>.provenance.json`; static sites carry
  `export-provenance.json`. Compact portable metadata is also included in the
  existing manifest shown by the viewer. The records use schema version 1 and
  do not hash themselves.
- Historical snapshots without build provenance remain readable and
  exportable. If a build record is present, exporters validate its schema and
  the recorded SQLite, manifest, and index identities against the files read.
  Original IWFM inputs are not reverified during snapshot-only export, and the
  export record says so. Dataset declarations remain owner-declared, separate
  from measured input hashes and software facts.
- Snapshot builds identify every active input role, including mesh, model
  mains, land-use component and acreage files, and the configured zone
  definition. When a zone definition is copied for consumption, provenance
  preserves the configured source identity and records the consumed-copy
  relationship and matching hash.
- Build, export, and serving revisions are recorded separately. A measured
  revision includes the full commit and working-tree dirty state; a distribution
  without its own Git checkout, including one nested in an unrelated repository,
  reports the revision as unavailable rather than borrowing an enclosing commit.
- Exported presentation records distinguish an explicit token override, the
  repository default read for a snapshot without presentation metadata, and
  values inherited from the consumed snapshot manifest. Inherited token values
  and their declared digest are preserved; the export does not claim that the
  original token-file bytes were reverified.
- Project `overwrite` remains limited to the standalone HTML and its sidecar.
  Retained-snapshot replacement has a separate `snapshot_overwrite` setting.
  The low-level snapshot builder and standalone exporter use explicit
  `--overwrite` options. Static-site overwrite is allowed only for a site whose
  ownership marker and exact file inventory verify; an unmarked legacy site
  must use a new destination.
- `--keep-backup` and the corresponding project settings explicitly retain a
  prior artifact after an authorized overwrite. Without that opt-in, a
  successfully verified replacement removes the prior copy; recovery material
  is retained when an ordinary publication failure requires it.
- New output paths are checked against input/configuration paths and linked
  paths. Complete outputs are staged on the destination volume and validated
  before publication. Related standalone files use rollback on ordinary
  publication failures; directory replacement retains a recoverable backup
  when promotion or verification fails. These measures are not crash-proof
  transactions and do not guarantee recovery from power loss, abrupt process
  termination, filesystem-specific failures, or hostile concurrent changes.
- No dependencies, scientific calculations, geometry, geographic assignments,
  numerical payloads, or shared standards are changed by this package.

These are implementation decisions for the bounded package, not general
release or distribution policy. Optional durability synchronization, signed
release manifests, broader provenance requirements, and output-format
redesign remain out of scope.

## Provenance responsibilities

| Record | Location | Facts recorded |
|---|---|---|
| Snapshot build | `snapshot-provenance.json` inside the snapshot directory | Independent schema version; UTC build time; viewer software version status; full source commit and dirty-state flag; Python and relevant dependency versions; reader identity; complete active input roles and SHA-256 values; configured zone source and consumed-copy relationship; effective project and presentation settings; dataset declaration; design-token and template identities; validation results; SQLite, manifest, and index hashes. |
| Viewer export | `<html-filename>.provenance.json` beside standalone HTML, or `export-provenance.json` inside a static-site directory | Independent schema version; UTC export time; source snapshot SQLite/manifest hashes; separate viewer export revision and dirty state; imagery mode; effective export bounds; dataset declaration; template identities and explicit/default/inherited token origin; software/dependency versions; validation results; generated HTML or static-file hashes. |
| Portable viewer | Existing embedded manifest and visible About panel | Only the safe model/dataset declaration and effective coverage needed to understand the moved viewer. Do not embed local paths, credentials, complete build logs, or a hash of the HTML containing that value. |
| Analytical CSV | Existing export metadata columns | Selection, source intervals, coverage, units, declared dataset identity, export period/scope, and timestamp. Keep exact values and current CSV semantics. Do not duplicate the full provenance sidecar. |
| Technical PNG | Human-readable figure context | Selection, units, actual plotted period, independent-coverage caveat, relevant declared dataset limitations, and export date. Do not place hashes or a large provenance block on the figure. |

Use explicit `declared` and `verified` labels. Dataset name, version and status
come from the owner declaration; source hashes, software versions and tests
are recorded only when measured. Record input file roles (for example
root-zone, preprocessor, simulation and zone definition) with content hashes,
not copied inputs. Record effective non-path configuration and identify
external configuration files by role and hash. Exclude personal absolute
paths, environment locations, credentials, and unrelated model data.

The snapshot-build record, export sidecar, and live serving manifest have
separate revision fields. Do not infer one from another. A dirty flag qualifies
the measured commit; unavailable Git metadata remains explicitly unavailable.
For inherited presentation tokens, the export preserves the manifest's token
values and declared SHA-256, identifies the manifest as the effective source,
and does not list an unrelated repository-default token file as an export
asset. The original token file is not independently reverified during
snapshot-only export.

Do not put a record's own hash inside that record. Sidecars may hash the
SQLite database, snapshot manifest, standalone HTML, and each static artifact.
If a later archive needs a hash of the sidecar, place it in an external
inventory or archive manifest.

Keep reproducibility claims precise. Separate stable technical payload
identity from run metadata such as timestamps, source dirty state and export
time. A snapshot-only export can verify the snapshot files it reads and the
exporter it runs; it cannot re-verify the original IWFM inputs without those
files. Existing snapshots without provenance remain exportable, with their
missing history explicitly marked.

## Output paths and publication behavior

| Path | Implemented behavior | Remaining limitation |
|---|---|---|
| [`build_viewer.py`](../build_viewer.py), `build_project()` | The backend stages and validates the snapshot. Project `overwrite` controls the HTML/sidecar pair; `snapshot_overwrite` independently controls a complete retained snapshot. A successfully built retained snapshot remains available if later export fails. | Pair publication has ordinary-failure rollback but is not crash-proof. No-overwrite file publication needs hard-link support. |
| [`landuse_viewer_backend.py`](../landuse_viewer_backend.py), snapshot `build` | Builds the database, manifest, index, and provenance in a same-volume stage; validates them before promotion. Replacing an existing snapshot requires `--overwrite` and a valid snapshot. | Directory promotion is a recoverable sequence, not a multi-file atomic transaction. A process or machine interruption can require manual recovery from a backup. |
| [`export_landuse_standalone.py`](../export_landuse_standalone.py), `export()` | Validates the snapshot, renders HTML and its provenance sidecar in a same-volume stage, and publishes the pair. Existing outputs require `--overwrite`. | Filesystem and interruption limits apply; a distribution reviewer must still inspect declared dataset text and other user-provided metadata. |
| [`landuse_viewer_backend.py`](../landuse_viewer_backend.py), `export_web()` | Builds a complete site and provenance in a same-volume stage. Replacement requires `--overwrite` and a matching viewer ownership marker plus exact file inventory. | Legacy unmarked sites cannot be replaced in place. Directory publication is not crash-proof; users should retain backups and use a new destination if uncertain. |

Path checks reject symlink/reparse destinations and protect input/configuration
aliases, including existing hard-link aliases. They do not claim to defend
against malicious concurrent filesystem manipulation. Ordinary failures are
surfaced explicitly; temporary staging cleanup can itself fail and is reported
with the relevant path and original error.

## Publication contract and verification

The following protections are implemented. Focused synthetic tests cover
ordinary failures, aliases, rollback, and legacy compatibility; final
verification records the exercised paths and platform limitations.

- Default to refusing an existing file or output directory. Require explicit,
  documented overwrite authorization for each public command that can replace
  an artifact. Keep the high-level project's existing `overwrite` setting
  explicit and limited to the artifact it names.
- Resolve and validate input, configuration, snapshot and output paths before
  writing. Reject output aliases to inputs and configuration, including
  existing hard-link aliases; do not follow an output symlink, junction or
  reparse point implicitly. Report the conflicting paths and the required
  corrective action.
- Generate into a unique staging location on the destination volume. Validate
  the complete staged database/manifest/viewer or static-site inventory before
  publication. Never delete the last valid output before the replacement is
  ready.
- Publish standalone HTML and its sidecar using no-clobber hard links or an
  authorized backup-and-rollback sequence. For directories, use a same-volume
  staged directory and a backup/rename/rollback sequence. Preserve the old
  output if validation or ordinary publication fails.
- Keep a valid retained snapshot when its subsequent viewer export fails.
  Report the two outcomes separately; do not remove a successfully validated
  snapshot merely because the HTML could not be published.
- Clean up unique temporary outputs after ordinary exceptions, but never
  automatically delete an unrecognized existing path or stale temporary
  directory.

**Optional protections**

- Flush and synchronize staged files and directory metadata before a
  durability-sensitive publication, where supported.
- Add signatures or signed release manifests outside this package.

## Public-command behavior

Project `overwrite` continues to apply only to HTML and its sidecar.
`snapshot_overwrite` independently authorizes replacement of a retained project
snapshot; low-level snapshot and standalone commands use `--overwrite`.
Static-site overwrite replaces only a verified viewer-owned inventory, not an
unmarked legacy site. `--keep-backup` is a separate explicit opt-in and requires
the corresponding overwrite authorization; the project-level `keep_backup`
and `snapshot_keep_backup` settings apply to their named artifacts. Successful
replacements remove the verified backup by default, while the opt-in retains
the prior artifact. Backups needed for recovery remain on failure. Existing
snapshots without provenance stay compatible. Portable viewer metadata is
limited to software name, compact build/export/serving revisions, and whether
snapshot-build provenance is available.

Local serving, standalone export, and static export validate the same snapshot
database, manifest, coverage, and available build-provenance identities before
use. Static publication additionally verifies its complete site inventory and
ownership marker. Export provenance inventories standalone HTML or static-site
artifacts; the static ownership marker also inventories its owned provenance
file.

## Failure-injection review criteria

Use small synthetic snapshots and temporary directories. Preserve sentinel
files and compare hashes before and after each injected failure.

1. Build into a missing or empty snapshot destination, then fail during
   database writing, manifest writing and final validation. The prior
   destination must remain intact; no success-shaped partial snapshot may be
   published.
2. Successfully build a retained snapshot, then fail standalone HTML rendering
   or publication. The snapshot must remain valid; an existing HTML target
   must remain byte-identical; a new target must be absent.
3. Inject a race in which an output appears after preflight. No-overwrite
   publication must preserve that file and report the conflict.
4. Exercise existing files/directories, explicit overwrite, read-only
   destinations, permission errors, replace/rename failures, and rollback
   failure. Report both the primary and rollback errors and preserve any
   recoverable backup.
5. Test exact, symlink/junction and hard-link aliases between outputs and
   configuration, input, snapshot database and manifest. Refuse aliases before
   modifying any target.
6. Fail static export after writing several year and history shards. The
   previous complete site must remain available, or the new destination must
   remain unpublished; unrelated files must not be deleted.
7. Export from a snapshot with original model inputs unavailable. Verify that
   the sidecar identifies the snapshot hashes and marks original-input
   verification unavailable rather than failing or inventing provenance.

## Atomicity limits

Same-volume rename or replacement can protect a single file against ordinary
process errors, but does not guarantee durability after power loss. Filesystem
semantics, network shares, antivirus locks, permissions and Windows directory
replacement behavior vary. A snapshot or static site contains multiple files;
no portable operation makes all of them atomic at once. A crash between moving
an old directory to backup and promoting the staged directory can leave a
recoverable backup and an incomplete destination. The implementation must
report these states and preserve recovery material; it must not claim
transactional or crash-proof publication.
Creating symbolic links may require elevated Windows permissions, so the
Windows test suite can report that specific filesystem case as skipped when
the account cannot create links. The genuine link-protection test must still
run on a platform that permits link creation; a skip is not a passing link
test.
Two earlier targeted Windows deployment-suite runs also encountered a
transient `WinError 5` during directory promotion. The affected cases passed
when rerun alone, and the final complete maintained suite passed without
failures; the transient filesystem error was not waived or converted into a
skip.

The L4.4b.2a maintained-suite log records 185 tests run, 184 passed, one
platform-permission skip, and zero failures.

The final L4.4b.2b local maintained-suite run records 187 tests run, 186
passed, one platform-permission skip, and zero failures. Actual Chrome and
Edge verification produced 50 passing browser records and 2,338 passing
assertions. The standard-library-only deployment suite passed all 13 tests;
the focused provenance suite passed all 9 tests; the focused publication
suite passed 14 tests with the same Windows symbolic-link permission skip.

Hosted CI for the accepted implementation commit ran on `windows-2025`,
required Microsoft Edge, and completed the same 187-test maintained suite
with no skips or failures. Edge 158.0.4370.61 produced 25 passing browser
records and 1,169 passing assertions across current and historical-NAIP
imagery and the tested deployment modes. Dependency integrity, pinned
environment checks, and Ruff formatting also passed.
