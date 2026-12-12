"""Validate declared dataset identity separately from verified snapshot facts."""

import json
from pathlib import Path

DATASET_SCHEMA_VERSION = 1
DATASET_STATUSES = frozenset({"development", "release", "historical-reference", "unspecified"})
_DATASET_FIELDS = {
    "model": 120,
    "dataset_id": 180,
    "version_label": 120,
}


def validate_dataset_configuration(value: object) -> dict[str, object]:
    """Validate a version-1 dataset declaration without treating it as verified."""
    if not isinstance(value, dict):
        raise ValueError("dataset configuration must be a JSON object")
    required = {"version", "model", "dataset_id", "version_label", "status"}
    optional = {"status_note", "figure_note", "geographic_qualification"}
    missing = required - set(value)
    unknown = set(value) - required - optional
    if missing or unknown:
        raise ValueError(
            f"dataset configuration has missing fields {sorted(missing)} "
            f"or unsupported fields {sorted(unknown)}"
        )
    if type(value["version"]) is not int or value["version"] != DATASET_SCHEMA_VERSION:
        raise ValueError(f"dataset version must be {DATASET_SCHEMA_VERSION}")

    declaration: dict[str, object] = {"version": DATASET_SCHEMA_VERSION}
    for field, maximum_length in _DATASET_FIELDS.items():
        declaration[field] = _validate_text(value[field], field, maximum_length)
    status = value["status"]
    if not isinstance(status, str) or status not in DATASET_STATUSES:
        allowed = ", ".join(sorted(DATASET_STATUSES))
        raise ValueError(f"dataset status must be one of: {allowed}")
    declaration["status"] = status
    if "status_note" in value:
        declaration["status_note"] = _validate_text(value["status_note"], "status_note", 500)
    if "figure_note" in value:
        declaration["figure_note"] = _validate_text(value["figure_note"], "figure_note", 500)
    if "geographic_qualification" in value:
        qualification = value["geographic_qualification"]
        if not isinstance(qualification, dict):
            raise ValueError("dataset geographic_qualification must be an object")
        required_qualification = {"about", "legend"}
        optional_qualification = {"figure"}
        missing_qualification = required_qualification - set(qualification)
        unknown_qualification = set(qualification) - required_qualification - optional_qualification
        if missing_qualification or unknown_qualification:
            raise ValueError(
                "dataset geographic_qualification has missing fields "
                f"{sorted(missing_qualification)} or unsupported fields "
                f"{sorted(unknown_qualification)}"
            )
        declaration["geographic_qualification"] = {
            field: _validate_text(
                qualification[field],
                f"geographic_qualification.{field}",
                2000 if field == "about" else 500,
            )
            for field in ("about", "legend", "figure")
            if field in qualification
        }
    return declaration


def load_dataset_configuration(path: Path) -> dict[str, object]:
    """Read and validate a version-1 dataset declaration from JSON."""
    try:
        value = json.loads(
            path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_json_object
        )
    except UnicodeDecodeError as error:
        raise ValueError(f"{path.name}: dataset configuration must be UTF-8: {error}") from None
    except json.JSONDecodeError as error:
        raise ValueError(
            f"{path.name}: invalid JSON at line {error.lineno}, column {error.colno}: {error.msg}"
        ) from None
    except ValueError as error:
        raise ValueError(f"{path.name}: {error}") from None
    except OSError as error:
        raise ValueError(f"{path.name}: cannot read dataset configuration: {error}") from None
    return validate_dataset_configuration(value)


def _validate_text(value: object, field: str, maximum_length: int) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > maximum_length
        or any(ord(character) < 32 and character not in "\n\t" for character in value)
    ):
        raise ValueError(
            f"dataset {field} must be nonempty text of at most {maximum_length} characters"
        )
    return value


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result
