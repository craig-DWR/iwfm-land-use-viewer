# Land Use Viewer Development Instructions

## Scope and preflight

This repository builds viewers for IWFM land-use inputs, not simulated results.
Write for groundwater modelers familiar with IWFM without assuming Python or
Git experience. Follow applicable parent and directory instructions as well as
the task's authorized scope.

Before substantive work, verify and report the physical checkout, Git root,
branch, HEAD, locally recorded upstream (if configured), and staged, unstaged,
untracked, and relevant ignored files. Confirm the intended workstream; stop and
report an unexpected state rather than switching checkouts or disturbing
unrelated work. Keep changes small and distinguish behavior-preserving work
from intentional technical changes. A proposed improvement is not approval.
Follow the [development execution protocol](docs/execution-protocol.md) for
authorized autonomy, package review, verification, and Git closeout.

## Standards and technical integrity

Follow the [Coding and Maintainability Standard](docs/coding-standard.md) for
new or substantially changed code, and the [Viewer Interface Standard](docs/viewer-interface-standard.md)
for authorized interface work. Adoption does not establish current interface
conformance. Use [CONTRIBUTING.md](CONTRIBUTING.md) for the code map, setup,
verification commands, and shared-standard provenance.

Implementation reports must include a brief coding-standard and readability
self-assessment of newly written and substantially modified code. Review that
code from the perspective of a groundwater modeler or engineer who did not
write it, including whether comments and docstrings remain understandable
without the project's development history. Identify and justify material
deviations from the standard. Passing tests alone are not sufficient evidence
of maintainability.

Preserve documented IWFM dates, independent source coverage, units, acreage
and geometry denominators, category identities, geographic assignments, and
defaults unless a change is explicitly authorized. Keep missing coverage
distinct from zero and group membership keyed by category ID, not label.
Keep input interpretation separate from presentation.

Use focused verification for the affected behavior. Compare stored and
displayed values as appropriate when changing readers, units, dates,
calculations, or aggregation. Check both `current` and `historical-naip` modes
after shared-template changes; template edits affect generated viewers. Report
what was actually verified and any limitations. Preserve standalone HTML and
independent builds; do not add a shared runtime or common framework.

## Model data and Git

Keep operational inputs, personal configurations, environments, credentials,
generated outputs, historical references, and review evidence outside the
repository. Use small synthetic fixtures free of operational data and personal
paths. Ignore rules are a backup, not permission to store data in the checkout
or a substitute for reviewing the actual staged files.

Do not stage, commit, create or switch branches or worktrees, fetch, push, or
publish without explicit project-owner authorization. Do not discard unrelated
work or overwrite accepted reference artifacts. Stop at requested review
checkpoints. Track proposed work in the [improvement register](docs/improvement-register.md).
