# D06 — Portable Provenance and Safe Output Publication

**Status:** Decision proposal only. No provenance schema or publication behavior
is approved or implemented by this document.

## Decision requested

Approve a future design package for two independently versioned records:

1. **Snapshot-build provenance**, describing how an SQLite snapshot and its
   manifest were produced.
2. **Viewer-export provenance**, describing how a standalone or static viewer
   was produced from a particular snapshot and template.

Keep declared dataset identity separate from facts verified by the build.
Exports from an existing snapshot must remain possible when original IWFM
inputs are unavailable. A missing build record must be reported as unavailable;
an export must not infer or invent original-input provenance.

## Provenance responsibilities

| Record | Recommended location | Facts to record |
|---|---|---|
| Snapshot build | External `snapshot-provenance.json` beside the snapshot manifest | Independent schema version; UTC build time; viewer software version; full source commit and dirty-state flag; Python and relevant dependency versions; reader identity; input roles and SHA-256 values; effective project and presentation settings; dataset declaration; design-token and template identities; validation commands/results; SQLite and manifest hashes. |
| Viewer export | External sidecar beside each standalone HTML or static-site directory | Independent schema version; UTC export time; source snapshot SQLite/manifest hashes; viewer source revision and dirty state; imagery mode; effective export bounds; dataset declaration; template and design-token identities; software/dependency versions; validation commands/results; generated HTML or static-file hashes. |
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

## Current output paths and risks

| Path | Current behavior | Main risk to address |
|---|---|---|
| [`build_viewer.py`](../build_viewer.py), `build_project()` | Project preflight resolves configured paths. A requested retained snapshot must be absent or empty, then the backend builds into that directory. The HTML is assembled in a unique temporary directory beside its destination and published with a no-clobber hard link, or with `os.replace` when project `overwrite` is true. | The snapshot itself is built in place and may be partial if its build fails. A completed snapshot remains if the later viewer export fails, which is useful and should be retained. Path comparison catches resolved path equality but not hard-link aliases; output symlinks/reparse points need an explicit policy. |
| [`landuse_viewer_backend.py`](../landuse_viewer_backend.py), snapshot `build` | Creates the output directory, removes an existing `landuse.sqlite`, then writes the database, manifest and index directly. | The low-level public command can replace files without the high-level empty-directory guard. A mid-build failure can leave a mixed or incomplete snapshot. |
| [`export_landuse_standalone.py`](../export_landuse_standalone.py), `export()` | Reads the existing manifest and SQLite snapshot, prepares the complete HTML in memory, then calls `html.write_text()` on the requested path. The CLI has no overwrite option or output-alias check. | An existing target is truncated, a symlink or hard link can redirect the write, and an output path can alias the manifest, viewer source or other input. A failed write can leave a partial HTML file. |
| [`landuse_viewer_backend.py`](../landuse_viewer_backend.py), `export_web()` | Reuses or creates the destination, recursively removes its `years` and `history` directories, then writes static data and HTML files directly. | Existing generated content is deleted before replacement is complete. A failed export can leave a partial site; input/output aliases, directory junctions, hard links to files, and unrelated files in the destination are not comprehensively protected. |

The high-level project builder provides stronger standalone-HTML publication
than the lower-level commands. Its temporary HTML is on the destination
volume, but a crash can leave temporary directories. `overwrite=true` replaces
the prior HTML without retaining a rollback copy. None of the multi-file
snapshot or static-site writers currently publishes a complete staged
directory as one validated unit.

## Recommended publication contract

**Required protections**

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
- For a standalone file, publish the validated temporary file atomically where
  the filesystem supports it. For directories, use a same-volume staged
  directory and a documented backup/rename/rollback sequence. Preserve the
  old output if validation or ordinary publication fails.
- Keep a valid retained snapshot when its subsequent viewer export fails.
  Report the two outcomes separately; do not remove a successfully validated
  snapshot merely because the HTML could not be published.
- Clean up unique temporary outputs after ordinary exceptions, but never
  automatically delete an unrecognized existing path or stale temporary
  directory.

**Optional protections**

- Flush and synchronize staged files and directory metadata before a
  durability-sensitive publication, where supported.
- Retain one prior versioned backup after explicit overwrite, subject to owner
  policy for storage and cleanup.
- Record a generated-artifact inventory in the provenance sidecar; keep
  signatures and signed release manifests outside this proposal.

## Public-command compatibility and owner decisions

The project builder already has an explicit `overwrite` setting for its HTML
output. Keep it. The direct standalone exporter currently overwrites a file
without a flag; the low-level snapshot build replaces the database; and static
export replaces generated subdirectories. Introduce explicit overwrite options
for those commands and document the new behavior. The owner must decide whether
to make refusal immediate or use a short warning/deprecation period for
existing scripts. Do not silently change the meaning of `overwrite` to include
the retained snapshot or static-site directory.

Before implementation, the owner must also decide whether static overwrite
replaces the whole site or only a verified viewer-owned inventory, how long
backups are retained, whether provenance sidecars are required or optional for
legacy snapshots, and whether a moved viewer may include any additional
portable identity fields. These choices affect public command behavior,
storage, and distribution; this document does not make them.

## Failure-injection acceptance tests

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
