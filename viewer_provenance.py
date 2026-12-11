"""Versioned, privacy-conscious provenance for snapshot builds and viewer exports."""

import json
import platform
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from viewer_publication import file_identity

SNAPSHOT_PROVENANCE_SCHEMA_VERSION = 1
EXPORT_PROVENANCE_SCHEMA_VERSION = 1
PORTABLE_METADATA_SCHEMA_VERSION = 1
SNAPSHOT_PROVENANCE_FILENAME = "snapshot-provenance.json"
EXPORT_PROVENANCE_FILENAME = "export-provenance.json"
APPLICATION_NAME = "IWFM Land Use Viewer"
RELEVANT_DISTRIBUTIONS = ("iwfm-io", "numpy", "pandas")


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def utc_timestamp() -> str:
    """Return a timezone-aware UTC timestamp suitable for provenance."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def source_revision(repository: Path) -> dict:
    """Report Git revision and dirty state only when measured in this checkout."""
    try:
        root = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=repository,
            capture_output=True,
            check=True,
            text=True,
        ).stdout.strip()
        if Path(root).resolve() != Path(repository).resolve():
            return {"status": "unavailable", "revision": None, "dirty": None}
        revision = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            cwd=repository,
            capture_output=True,
            check=True,
            text=True,
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain", "--untracked-files=normal"],
                cwd=repository,
                capture_output=True,
                check=True,
                text=True,
            ).stdout
        )
    except (OSError, subprocess.CalledProcessError):
        return {"status": "unavailable", "revision": None, "dirty": None}
    return {"status": "available", "revision": revision, "dirty": dirty}


def package_versions() -> dict[str, str | None]:
    """Return installed versions for dependencies that affect input builds."""
    versions = {}
    for distribution in RELEVANT_DISTRIBUTIONS:
        try:
            versions[distribution] = version(distribution)
        except PackageNotFoundError:
            versions[distribution] = None
    return versions


def _safe_path(path: Path, model_root: Path | None) -> str | None:
    if model_root is None:
        return None
    try:
        return path.resolve().relative_to(model_root.resolve()).as_posix()
    except ValueError:
        return None


def input_identity(
    role: str,
    path: Path,
    *,
    model_root: Path | None = None,
    known_sha256: str | None = None,
) -> dict:
    """Identify one consumed input without recording a machine-specific path."""
    identity = (
        file_identity(path)
        if known_sha256 is None
        else {
            "size_bytes": path.stat().st_size,
            "sha256": known_sha256,
        }
    )
    return {
        "role": role,
        "filename": path.name,
        "model_relative_path": _safe_path(path, model_root),
        "path_status": (
            "relative_to_model_root"
            if _safe_path(path, model_root) is not None
            else "outside_or_unavailable"
        ),
        **identity,
    }


def configuration_identity(role: str, path: Path | None) -> dict:
    """Identify an applicable configuration file without disclosing its path."""
    if path is None:
        return {"role": role, "status": "not_supplied"}
    return {"role": role, "status": "verified", **file_identity(path)}


def template_identities(repository: Path, design_tokens: Path | None = None) -> list[dict]:
    """Hash the renderer and maintained assets used to produce viewer HTML."""
    assets = [
        ("renderer", repository / "viewer_renderer.py"),
        ("shared_template", repository / "viewer_assets" / "base.html"),
        ("panel_layout", repository / "viewer_assets" / "panel_layout.html"),
        ("imagery_fragments", repository / "viewer_assets" / "imagery.json"),
        ("about_markup", repository / "viewer_assets" / "about_panel.html"),
        ("about_script", repository / "viewer_assets" / "about_panel.js"),
        ("canvas_theme", repository / "viewer_assets" / "canvas_theme.js"),
        ("interactions", repository / "viewer_assets" / "l43_interactions.js"),
    ]
    if design_tokens is not None:
        assets.append(("design_tokens", design_tokens))
    return [
        {
            "role": role,
            "filename": path.name,
            "status": "verified" if path.is_file() else "unavailable",
            **(file_identity(path) if path.is_file() else {}),
        }
        for role, path in assets
    ]


def portable_metadata(
    *,
    build_record: dict | None,
    export_revision: dict | None = None,
    serving_revision: dict | None = None,
) -> dict:
    """Return compact revision identities without paths, hashes, or execution details."""
    build_revision = (
        build_record.get("verified", {}).get("source_revision", {})
        if build_record
        else {"status": "unavailable", "revision": None, "dirty": None}
    )
    current_revision = export_revision or {
        "status": "unavailable",
        "revision": None,
        "dirty": None,
    }

    def compact(revision):
        commit = revision.get("revision")
        return {
            "status": revision.get("status", "unavailable"),
            "revision": commit[:12] if isinstance(commit, str) else None,
            "dirty": revision.get("dirty"),
        }

    return {
        "schema_version": PORTABLE_METADATA_SCHEMA_VERSION,
        "software_name": APPLICATION_NAME,
        "build_revision": compact(build_revision),
        "export_revision": compact(current_revision),
        "serving_revision": compact(
            serving_revision or {"status": "unavailable", "revision": None, "dirty": None}
        ),
        "snapshot_build_provenance": "available" if build_record else "unavailable",
    }


def snapshot_software_metadata(build_record: dict | None) -> dict:
    """Describe the software recorded by a verified snapshot-build record."""
    software = (
        build_record.get("verified", {}).get("software", {})
        if isinstance(build_record, dict)
        else {}
    )
    revision = (
        build_record.get("verified", {}).get("source_revision", {})
        if isinstance(build_record, dict)
        else {}
    )
    commit = revision.get("revision")
    return {
        "name": software.get("name"),
        "version": software.get("version"),
        "build_revision": (
            commit[:12]
            if revision.get("status") == "available" and isinstance(commit, str)
            else None
        ),
    }


def build_snapshot_provenance(
    *,
    manifest: dict,
    args,
    source_paths: dict[str, Path],
    model_root: Path | None,
    configuration_paths: dict[str, Path | None],
    repository: Path,
    artifact_directory: Path,
    design_tokens_path: Path | None,
    imagery: str,
    source_revision_record: dict | None = None,
    zone_definition_source: Path | None = None,
) -> dict:
    """Create the version-1 provenance record for a completed staged snapshot."""
    declared = {"dataset": manifest.get("dataset")}
    inputs = []
    for role, path in sorted(source_paths.items()):
        record = manifest.get("sources", {}).get(role, {})
        if role == "subbasins" and zone_definition_source is not None:
            configured_identity = input_identity(
                "zone_definition",
                zone_definition_source,
                model_root=model_root,
            )
            consumed_copy_identity = file_identity(path)
            if (
                configured_identity["sha256"] != consumed_copy_identity["sha256"]
                or record.get("sha256") != consumed_copy_identity["sha256"]
            ):
                raise ValueError(
                    "Configured zone definition and consumed build copy have different identities"
                )
            configured_identity["manifest_source_role"] = role
            configured_identity["consumed_copy"] = {
                "status": "temporary_copy",
                "filename": path.name,
                **consumed_copy_identity,
            }
            inputs.append(configured_identity)
            continue
        inputs.append(
            input_identity(
                role,
                path,
                model_root=model_root,
                known_sha256=record.get("sha256"),
            )
        )
    settings = {
        "start_year": args.start_year,
        "utm_zone": args.utm_zone,
        "imagery": imagery,
        "project_schema_version": getattr(args, "project_schema_version", None),
        "model_configuration": manifest.get("model_configuration"),
        "viewer_presentation": manifest.get("viewer_presentation"),
    }
    artifacts = {
        name: file_identity(artifact_directory / name)
        for name in ("landuse.sqlite", "manifest.json", "index.html")
    }
    reader = manifest.get("input_reader") or {}
    verified = {
        "built_at_utc": utc_timestamp(),
        "software": {
            "name": APPLICATION_NAME,
            "version": None,
            "version_status": "not_independently_versioned",
        },
        "source_revision": source_revision_record or source_revision(repository),
        "python_version": platform.python_version(),
        "dependencies": package_versions(),
        "input_reader": reader,
        "authoritative_coverage": {
            "start": reader.get("coverage_start"),
            "evidence": reader.get("coverage_start_evidence"),
            "sources": {
                source: {
                    "original_endpoints": metadata.get("original_endpoints"),
                    "input_unit": metadata.get("input_unit"),
                    "input_factor": metadata.get("input_factor"),
                }
                for source, metadata in reader.get("sources", {}).items()
            },
        },
        "inputs": inputs,
        "configuration": {
            "effective": settings,
            "files": [
                configuration_identity(role, path)
                for role, path in sorted(configuration_paths.items())
            ],
        },
        "template_assets": template_identities(repository, design_tokens_path),
        "validation": {
            "database_integrity_check": "passed",
            "manifest_reconciliation": "passed",
            "required_snapshot_artifacts": "passed",
        },
        "warnings": [],
        "artifacts": artifacts,
    }
    return {
        "schema_version": SNAPSHOT_PROVENANCE_SCHEMA_VERSION,
        "record_type": "snapshot-build",
        "declared": declared,
        "verified": verified,
    }


def read_snapshot_provenance(snapshot_directory: Path) -> tuple[str, dict | None]:
    """Validate existing build provenance against the exact snapshot artifacts."""
    path = snapshot_directory / SNAPSHOT_PROVENANCE_FILENAME
    if path.is_symlink():
        raise ValueError("snapshot provenance must be a regular file, not a symbolic link")
    if not path.exists():
        return "unavailable", None
    try:
        record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_json_object)
    except (OSError, ValueError) as error:
        raise ValueError(f"snapshot provenance is invalid: {error}") from error
    if not isinstance(record, dict):
        raise ValueError("snapshot provenance is invalid: expected a JSON object")
    schema = record.get("schema_version")
    if type(schema) is not int or schema != SNAPSHOT_PROVENANCE_SCHEMA_VERSION:
        raise ValueError(f"snapshot provenance schema is unsupported: {schema!r}")
    if record.get("record_type") != "snapshot-build":
        raise ValueError("snapshot provenance is invalid: expected record_type 'snapshot-build'")
    if "declared" in record and not isinstance(record["declared"], dict):
        raise ValueError("snapshot provenance is invalid: declared facts must be an object")
    verified = record.get("verified")
    if not isinstance(verified, dict):
        raise ValueError("snapshot provenance is invalid: verified facts are missing")
    source_revision_record = verified.get("source_revision")
    if source_revision_record is not None:
        if not isinstance(source_revision_record, dict):
            raise ValueError("snapshot provenance is invalid: source revision must be an object")
        if source_revision_record.get("status") not in ("available", "unavailable"):
            raise ValueError(
                "snapshot provenance is invalid: source revision status is unsupported"
            )
        if source_revision_record.get("revision") is not None and not isinstance(
            source_revision_record["revision"], str
        ):
            raise ValueError("snapshot provenance is invalid: source revision must be text or null")
        if (
            source_revision_record.get("dirty") is not None
            and type(source_revision_record["dirty"]) is not bool
        ):
            raise ValueError("snapshot provenance is invalid: dirty state must be boolean or null")
    if "inputs" in verified and not isinstance(verified["inputs"], list):
        raise ValueError("snapshot provenance is invalid: inputs must be a list")
    if "input_reader" in verified and not isinstance(verified["input_reader"], dict):
        raise ValueError("snapshot provenance is invalid: input reader must be an object")
    artifacts = verified.get("artifacts")
    if not isinstance(artifacts, dict):
        raise ValueError("snapshot provenance is invalid: artifact identities are missing")
    for name in ("landuse.sqlite", "manifest.json", "index.html"):
        expected = artifacts.get(name)
        artifact = snapshot_directory / name
        if not isinstance(expected, dict) or not artifact.is_file():
            raise ValueError(f"snapshot provenance is inconsistent: missing identity for {name}")
        actual = file_identity(artifact)
        if actual != expected:
            raise ValueError(f"snapshot provenance does not match the consumed {name}")
    return "verified", record


def validate_snapshot_payload(snapshot_directory: Path, manifest: dict) -> None:
    """Verify SQLite integrity and exact source endpoints before an export."""
    database = snapshot_directory / "landuse.sqlite"
    if not database.is_file():
        raise ValueError(f"snapshot database is unavailable: {database.name}")
    try:
        connection = sqlite3.connect(f"file:{database.resolve()}?mode=ro", uri=True)
    except sqlite3.Error as error:
        raise ValueError(f"snapshot database cannot be opened: {error}") from error
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        if integrity != ("ok",):
            raise ValueError(f"snapshot database integrity check failed: {integrity}")
        count = connection.execute("SELECT COUNT(*) FROM elements").fetchone()[0]
        if count != manifest.get("count"):
            raise ValueError(
                f"snapshot geometry has {count} elements; manifest records {manifest.get('count')}"
            )
        for source, expected_endpoints in manifest.get("dates", {}).items():
            endpoints = [
                row[0]
                for row in connection.execute(
                    "SELECT DISTINCT effective FROM areas WHERE source=? ORDER BY effective",
                    (source,),
                )
            ]
            if endpoints != expected_endpoints:
                raise ValueError(f"snapshot manifest and database dates disagree for {source}")
            for endpoint in endpoints:
                records = connection.execute(
                    "SELECT COUNT(*) FROM areas WHERE source=? AND effective=?",
                    (source, endpoint),
                ).fetchone()[0]
                if records != count:
                    raise ValueError(
                        f"snapshot {source} {endpoint} has {records} element records; expected {count}"
                    )
    except sqlite3.Error as error:
        raise ValueError(f"snapshot database validation failed: {error}") from error
    finally:
        connection.close()


def build_export_provenance(
    *,
    manifest: dict,
    snapshot_directory: Path,
    snapshot_provenance_status: str,
    snapshot_provenance: dict | None,
    repository: Path,
    design_tokens_path: Path | None,
    design_tokens_origin: str,
    configuration_paths: dict[str, Path | None],
    imagery: str,
    export_html: Path | None = None,
    static_inventory: list[dict] | None = None,
    viewer_revision: dict | None = None,
) -> dict:
    """Create independent provenance for a standalone or static viewer export."""
    if design_tokens_origin == "snapshot_manifest":
        presentation = manifest.get("viewer_presentation")
        design_tokens_sha256 = (
            presentation.get("design_tokens_sha256") if isinstance(presentation, dict) else None
        )
        if design_tokens_path is not None or not isinstance(design_tokens_sha256, str):
            raise ValueError("inherited design-token provenance is inconsistent")
        presentation_token_origin = {
            "source": "snapshot_manifest",
            "status": "inherited",
            "design_tokens_sha256": design_tokens_sha256,
            "effective_values": "verified.presentation.design_tokens",
            "original_asset_reverified": False,
        }
    elif design_tokens_origin in ("explicit_override", "repository_default"):
        if design_tokens_path is None:
            raise ValueError("design-token file provenance is missing its source file")
        presentation_token_origin = {
            "source": design_tokens_origin,
            "status": "verified",
            **file_identity(design_tokens_path),
        }
    else:
        raise ValueError(f"unsupported design-token provenance source: {design_tokens_origin!r}")

    database = snapshot_directory / "landuse.sqlite"
    snapshot_manifest = snapshot_directory / "manifest.json"
    snapshot_artifacts = {
        "snapshot_sqlite": file_identity(database),
        "snapshot_manifest": file_identity(snapshot_manifest),
    }
    build_provenance_path = snapshot_directory / SNAPSHOT_PROVENANCE_FILENAME
    build_provenance_identity = (
        file_identity(build_provenance_path) if snapshot_provenance is not None else None
    )
    exported_artifacts = {}
    if export_html is not None:
        exported_artifacts["standalone_html"] = file_identity(export_html)
    if static_inventory is not None:
        exported_artifacts["static_files"] = static_inventory
    export_coverage = manifest.get("export_coverage") or {}
    return {
        "schema_version": EXPORT_PROVENANCE_SCHEMA_VERSION,
        "record_type": "viewer-export",
        "declared": {"dataset_declaration": manifest.get("dataset")},
        "verified": {
            "exported_at_utc": utc_timestamp(),
            "software": {
                "name": APPLICATION_NAME,
                "version": None,
                "version_status": "not_independently_versioned",
                "source_revision": viewer_revision or source_revision(repository),
            },
            "python_version": platform.python_version(),
            "dependencies": package_versions(),
            "source_snapshot": snapshot_artifacts,
            "exported_artifacts": exported_artifacts,
            "snapshot_build_provenance": {
                "status": (
                    "verified_against_snapshot"
                    if snapshot_provenance_status == "verified"
                    else "unavailable"
                ),
                "identity": build_provenance_identity,
                "snapshot_artifacts": (
                    snapshot_provenance["verified"]["artifacts"]
                    if snapshot_provenance is not None
                    else None
                ),
            },
            "coverage": {
                "snapshot": manifest.get("snapshot_coverage"),
                "effective_export": export_coverage,
                "map_display_years": {
                    "start_year": manifest.get("start_year"),
                    "end_year": manifest.get("last_year"),
                },
            },
            "imagery": imagery,
            "presentation": manifest.get("viewer_presentation"),
            "presentation_token_origin": presentation_token_origin,
            "configuration_files": [
                configuration_identity(role, path)
                for role, path in sorted(configuration_paths.items())
            ],
            "template_assets": template_identities(repository, design_tokens_path),
            "validation": {
                "snapshot_files_hashed": "passed",
                "snapshot_database_integrity_check": "passed",
                "snapshot_manifest_endpoint_consistency": "passed",
                "snapshot_build_provenance": (
                    "verified_against_snapshot"
                    if snapshot_provenance_status == "verified"
                    else "unavailable"
                ),
            },
            "warnings": [
                "Original IWFM input files were not reverified during this snapshot-only export.",
                *(
                    ["Snapshot-build provenance is unavailable."]
                    if snapshot_provenance_status == "unavailable"
                    else []
                ),
            ],
        },
    }
