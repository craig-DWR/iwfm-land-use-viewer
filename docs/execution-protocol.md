# Development Execution Protocol

This protocol applies to work in this repository only. It supports authorized
implementation; it does not grant unrestricted authority to change or publish
this repository or another repository.

## Scope and autonomy

Confirm the approved scope and repository state before substantive work, as
required by [AGENTS.md](../AGENTS.md). Within that boundary, Copilot may carry
out routine implementation, testing, debugging, and self-correction without
separate approval for each edit or test. Keep packages coherent and
proportionate rather than splitting related work into unnecessary increments.

Escalate for owner direction before consequential changes to scientific
calculations or interpretation, supported inputs or output semantics,
architecture, dependencies or maintained CI infrastructure, configuration
semantics, shared coding or interface standards, or approved scope. Licensing,
release, and external-distribution decisions also require owner direction.

## Verification and review

Use focused checks during development and run the complete maintained test
suite when a substantive package is ready for acceptance. Verify against
accepted references where relevant, and record actual results and limitations.
Operational viewers require selective owner review of representative outputs;
do not rebuild operational inputs merely to repeat already accepted evidence.

Use one consolidated independent review per package. A minor correction after
conditional acceptance may be verified with focused evidence; do not repeat a
full review or create a new comprehensive archive unless it adds meaningful
assurance. Preserve evidence traceability and accepted reference artifacts.
Keep operational data, personal configurations, environments, credentials,
and generated outputs outside the repository.

## Git and hosted CI

After explicit or conditional acceptance, Copilot may commit and push the
accepted changes when authorized by the task or project owner. Review the
exact staged paths, use normal Git hooks and non-force pushes, and verify the
resulting commit and working-tree state. Do not fetch, switch branches, rebase,
merge, or publish beyond the authorized destination.

Where authorized hosted access is available, verify CI for the exact accepted
commit, including required jobs and relevant test and formatting results.
Otherwise, provide the commit and workflow information for manual owner
confirmation. A successful workflow is not evidence for checks that its logs
do not show.

## Authority limits

This protocol does not authorize implementation beyond the approved package,
changes to either repository's shared standards without approval, or decisions
about licensing, releases, external distribution, or another repository.
Record proposed work in the [improvement register](improvement-register.md)
and stop at the applicable acceptance boundary.
