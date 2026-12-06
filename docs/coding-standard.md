# IWFM Viewer Coding and Maintainability Standard

**Version:** 1.1

Version 1.1 adds the enduring technical documentation requirements and the
readability self-assessment for implementation reports to the approved
version 1.0.

This standard is intended for the diversion viewer, the land-use viewer, and
future IWFM viewers. Code should be understandable and independently
reviewable by scientists, engineers, and groundwater modelers who use
programming as a technical tool.

## General principles

- Prefer simple, explicit, readable implementations over clever or
  unnecessarily compact code.
- Use descriptive variable and function names, including relevant hydrologic,
  geographic, and IWFM terminology. Avoid unexplained abbreviations and
  single-letter names except in obvious, narrowly scoped mathematical or
  indexing contexts.
- Preserve established IWFM field names where they help trace code to model
  documentation. Explain their relationship to descriptive internal names.
- Add comments that explain technical rationale, assumptions, units,
  conversion factors, unusual input conventions, validation decisions, or
  nonobvious behavior. Avoid comments that merely repeat the code.
- Give modules and functions useful docstrings. Document inputs, outputs,
  units, and important side effects where relevant.
- Use type hints when they clarify interfaces and data structures; avoid
  unnecessary typing complexity.
- Use named constants for conversion factors and other nonobvious numerical
  values. Make consequential technical calculations explicit and independently
  reviewable.
- Give functions clear responsibilities. Keep module boundaries understandable
  and separate input parsing, technical processing, geographic processing,
  validation, presentation, and build orchestration where practical.
- Avoid unnecessary abstraction, classes, inheritance, frameworks,
  dependencies, and design patterns.
- Provide actionable errors that identify affected input records or fields
  where practical.
- Write readable automated tests with descriptive names and explicit expected
  technical results.
- Document temporary workarounds and reference relevant migration-register or
  upstream-feedback IDs. Keep comments and documentation consistent with the
  implementation.

## Python conventions

- Use PEP 8 as the general style foundation and Ruff as the intended formatter
  and linter, consistent with the land-use viewer. Ruff tooling setup is
  tracked separately; this standard does not by itself add a dependency or
  require a new toolchain.
- Use four spaces for indentation and prefer a maximum line length of 100
  characters. Longer lines require a readability-based justification.
- Use double-quoted strings by default, `snake_case` for functions and
  variables, `UPPER_SNAKE_CASE` for constants, and `PascalCase` for classes.
- Organize imports consistently: standard library, third-party packages, then
  local modules, separated into groups.
- Use UTF-8 source encoding and LF line endings.

For example, retain the model field name when reading a record, but use an
internal name that explains its purpose:

```python
# ICDVMAX is the IWFM field name; max_series_column is the viewer's meaning.
max_series_column = int(record["ICDVMAX"])
```

Document units and conversion factors beside a calculation's interface:

```python
METERS_PER_FOOT = 0.3048


def convert_elevation_feet_to_meters(elevation_ft: float) -> float:
    """Convert an elevation in feet to meters."""
    return elevation_ft * METERS_PER_FOOT
```

Keep parsing responsibilities clear from downstream processing:

```python
def read_node_records(path: Path) -> list[NodeRecord]:
    """Read node identifiers and raw coordinates from one IWFM input file."""
    ...


def transform_node_coordinates(
    node_records: list[NodeRecord], source_crs: str
) -> dict[int, GeographicCoordinate]:
    """Transform parsed coordinates to longitude and latitude."""
    ...
```

The examples illustrate naming and responsibility boundaries; adapt types and
behavior to the actual project and verified input format.

## Enduring technical documentation

Source-code comments, docstrings, and test documentation must remain useful
throughout the software's operational life, independently of its development
history.

- Explain the current implementation, technical rationale, assumptions, data
  conventions, and intended behavior.
- Avoid references to the original viewer, previous implementations,
  migration stages, development milestones, individual coding sessions, or
  review history unless they are essential to understanding a continuing
  compatibility requirement.
- Keep historical implementation comparisons and migration decisions in the
  architecture documentation, migration register, upstream feedback register,
  or Git commit history, as appropriate.
- Describe temporary workarounds in terms of the actual technical or
  dependency limitation. Reference relevant issue IDs when they help future
  maintainers understand when the workaround may be removed.
- Where authoritative technical rationale has not been established, clearly
  distinguish implemented behavior from verified IWFM requirements. Do not
  invent explanations simply to replace historical references.
- Write comments and docstrings that a future maintainer unfamiliar with the
  project's development history can understand.

For example, prefer:

```python
# Validate downstream stream-node references after processing all reaches
# because IDWN may reference a node in a subsequent reach.
# Only positive IDWN values are treated as stream-node identifiers.
```

instead of a comment that justifies the same check by referring to the
behavior of an earlier implementation.

## JavaScript, HTML, CSS, and configuration

- Format source consistently and keep indentation, nesting, and declarations
  easy to follow. Use descriptive names for functions, variables, CSS
  properties, selectors, and configuration keys.
- Break long expressions and markup into readable lines. Avoid dense,
  compressed, or generated-looking source when maintained by hand.
- Use comments to explain nonobvious technical or interaction behavior, not to
  restate markup or declarations.
- Keep shared presentation values centralized where practical; distinguish
  model-specific settings from common styling and technical processing.
- Keep configuration examples valid, minimal, documented, and free of private
  paths or model data.
- Do not add a frontend formatter, linter, build system, or other toolchain
  solely to satisfy this standard. Preserve standalone HTML distribution.

## Applying and reviewing the standard

Apply the standard to new and substantially modified code within the
authorized task scope. Do not expand an unrelated task into repository-wide
formatting, renaming, or refactoring. Review changes for readability and
maintainability in addition to technical correctness. Readability-only work
must preserve technical behavior and existing payload schemas, with
verification appropriate to the affected output.

Implementation reports must include a brief coding-standard and readability
self-assessment of newly written and substantially modified code. Review the
code from the perspective of a scientist or engineer who did not write it,
and identify and justify material deviations from this standard. Passing
tests alone are not sufficient evidence of maintainability.
