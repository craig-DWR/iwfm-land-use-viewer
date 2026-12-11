"""Path validation and recoverable publication for generated viewer artifacts."""

import hashlib
import json
import os
import shutil
import stat
import tempfile
import uuid
from pathlib import Path

OWNER_MARKER = ".iwfm-viewer-owner.json"
OWNER_SCHEMA_VERSION = 1


def file_identity(path: Path) -> dict[str, int | str]:
    """Return the measured size and SHA-256 identity of one file."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return {"size_bytes": path.stat().st_size, "sha256": digest.hexdigest()}


def _is_reparse_point(path: Path) -> bool:
    try:
        attributes = path.lstat().st_file_attributes
    except (AttributeError, OSError):
        return False
    return bool(attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _reject_linked_path(path: Path, setting: str) -> None:
    absolute = Path(os.path.abspath(path))
    for component in reversed((absolute, *absolute.parents)):
        if component.is_symlink() or _is_reparse_point(component):
            raise ValueError(
                f"{setting}: symbolic links and reparse points are not followed: {component}"
            )


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def validate_output_path(
    output: Path,
    protected_paths=(),
    *,
    setting: str = "output",
    allow_existing: bool = False,
    allow_empty_directory: bool = False,
    expected_kind: str | None = None,
) -> Path:
    """Reject linked destinations and aliases to protected input paths."""
    output = Path(os.path.abspath(output))
    _reject_linked_path(output, setting)
    resolved_output = output.resolve(strict=False)

    if output.exists():
        if output.is_dir():
            if expected_kind == "file":
                raise ValueError(
                    f"{setting}: expected a file destination, found directory: {output}"
                )
            if not allow_existing and not (allow_empty_directory and not any(output.iterdir())):
                raise ValueError(f"{setting}: destination already exists: {output}")
        elif not output.is_file():
            raise ValueError(f"{setting}: destination is not a regular file: {output}")
        elif expected_kind == "directory":
            raise ValueError(f"{setting}: expected a directory destination, found file: {output}")
        elif not allow_existing:
            raise ValueError(f"{setting}: destination already exists: {output}")

    for protected in protected_paths:
        if protected is None:
            continue
        protected = Path(os.path.abspath(protected))
        resolved_protected = protected.resolve(strict=False)
        conflict = resolved_output == resolved_protected
        if not conflict and output.exists() and protected.exists():
            try:
                conflict = os.path.samefile(output, protected)
            except OSError:
                pass
        if protected.is_dir():
            conflict = conflict or _is_within(resolved_output, resolved_protected)
        if output.is_dir() or expected_kind == "directory":
            conflict = conflict or _is_within(resolved_protected, resolved_output)
        if conflict:
            raise ValueError(
                f"{setting}: destination {output} aliases or overlaps protected path "
                f"{protected}; choose a separate output path"
            )
    return output


def validate_distinct_output_paths(destinations, *, setting: str = "output") -> tuple[Path, ...]:
    """Reject final output paths that are aliases, hard links, or ancestors."""
    normalized = tuple(Path(os.path.abspath(path)).resolve(strict=False) for path in destinations)
    for index, destination in enumerate(normalized):
        for previous in normalized[:index]:
            conflict = (
                destination == previous
                or _is_within(destination, previous)
                or _is_within(previous, destination)
            )
            if not conflict and destination.exists() and previous.exists():
                try:
                    conflict = os.path.samefile(destination, previous)
                except OSError:
                    pass
            if conflict:
                raise ValueError(
                    f"{setting}: output destinations conflict or overlap: "
                    f"{previous} and {destination}"
                )
    return normalized


def temporary_directory(parent: Path, prefix: str) -> Path:
    """Create a unique staging directory on the destination volume."""
    parent = Path(os.path.abspath(parent))
    parent.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=parent))


def _backup_path(path: Path) -> Path:
    return path.with_name(f".{path.name}.backup-{uuid.uuid4().hex}")


def _restore_files(backups: dict[Path, Path], published: dict[Path, tuple[int, int]]) -> list[str]:
    failures = []
    for destination, expected_hash in reversed(list(published.items())):
        try:
            if destination.exists():
                metadata = destination.stat()
                if (metadata.st_dev, metadata.st_ino) == expected_hash:
                    destination.unlink()
        except OSError as error:
            failures.append(f"could not remove new output {destination}: {error}")
    for destination, backup in backups.items():
        if backup.exists():
            try:
                os.replace(backup, destination)
            except OSError as error:
                failures.append(f"could not restore backup {backup} to {destination}: {error}")
    return failures


def publish_file_pair(
    staged_files: tuple[Path, ...],
    destinations: tuple[Path, ...],
    *,
    overwrite: bool,
    keep_backup: bool = False,
    protected_paths=(),
    setting: str = "output",
) -> tuple[Path, ...]:
    """Publish related files with no-clobber defaults and ordinary-failure rollback."""
    if not staged_files or len(staged_files) != len(destinations):
        raise ValueError("publication requires equally sized staged-file and destination lists")
    if keep_backup and not overwrite:
        raise ValueError(f"{setting}: backup retention requires explicit overwrite authorization")
    normalized = tuple(
        validate_output_path(
            destination,
            protected_paths,
            setting=setting,
            allow_existing=overwrite,
            expected_kind="file",
        )
        for destination in destinations
    )
    normalized = validate_distinct_output_paths(normalized, setting=setting)
    identities = [file_identity(Path(staged)) for staged in staged_files]
    for staged in staged_files:
        if not Path(staged).is_file() or Path(staged).is_symlink():
            raise ValueError(f"{setting}: staged artifact is unavailable or linked: {staged}")

    backups: dict[Path, Path] = {}
    published: dict[Path, tuple[int, int]] = {}
    try:
        if overwrite:
            for destination in normalized:
                if destination.exists():
                    backup = _backup_path(destination)
                    os.replace(destination, backup)
                    backups[destination] = backup
        for staged, destination, identity in zip(staged_files, normalized, identities, strict=True):
            if overwrite:
                os.replace(staged, destination)
            else:
                os.link(staged, destination)
            metadata = destination.stat()
            published[destination] = (metadata.st_dev, metadata.st_ino)
        for destination, identity in zip(normalized, identities, strict=True):
            if file_identity(destination) != identity:
                raise OSError(f"{setting}: published artifact verification failed: {destination}")
    except Exception as error:
        rollback_errors = _restore_files(backups, published)
        description = (
            "publication failed" if overwrite else "atomic no-overwrite publication failed"
        )
        detail = f"{setting}: {description}: {error}"
        if rollback_errors:
            detail += "; rollback issues: " + "; ".join(rollback_errors)
            detail += "; recoverable backups: " + ", ".join(
                str(path) for path in backups.values() if path.exists()
            )
        raise RuntimeError(detail) from error

    if keep_backup:
        return tuple(backups.values())
    cleanup_errors = []
    for backup in backups.values():
        try:
            backup.unlink()
        except OSError as error:
            cleanup_errors.append(f"{backup}: {error}")
    if cleanup_errors:
        raise RuntimeError(
            f"{setting}: outputs were published and verified, but backup cleanup failed: "
            + "; ".join(cleanup_errors)
        )
    return ()


def inventory_files(
    directory: Path, *, excluded: set[str] | None = None
) -> list[dict[str, int | str]]:
    """Inventory regular files by portable relative path, size, and SHA-256."""
    excluded = excluded or set()
    records = []
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory).as_posix()
        if relative in excluded:
            continue
        if path.is_symlink() or _is_reparse_point(path):
            raise ValueError(f"static output contains a linked path: {relative}")
        if path.is_file():
            records.append({"path": relative, **file_identity(path)})
    return records


def verify_inventory(
    directory: Path, expected: list[dict], *, excluded: set[str] | None = None
) -> None:
    """Require the directory's file inventory to exactly match its record."""
    actual = inventory_files(directory, excluded=excluded or {OWNER_MARKER})
    expected_by_path = {record["path"]: record for record in expected}
    actual_by_path = {record["path"]: record for record in actual}
    if actual_by_path != expected_by_path:
        raise ValueError("static output does not match its recorded artifact inventory")


def write_owner_marker(directory: Path) -> list[dict[str, int | str]]:
    """Record the exact viewer-owned static-site files, excluding this marker."""
    inventory = inventory_files(directory, excluded={OWNER_MARKER})
    marker = {
        "schema_version": OWNER_SCHEMA_VERSION,
        "owner": "iwfm-land-use-viewer",
        "artifacts": inventory,
    }
    (directory / OWNER_MARKER).write_text(
        json.dumps(marker, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return inventory


def verify_owner_marker(directory: Path) -> None:
    """Verify ownership and reject changed, missing, or unrelated static files."""
    marker_path = directory / OWNER_MARKER
    if marker_path.is_symlink() or _is_reparse_point(marker_path):
        raise ValueError(f"static output ownership marker is linked: {marker_path}")
    try:
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(
            f"static output is not a verified viewer-owned destination: {directory}"
        ) from error
    if (
        marker.get("schema_version") != OWNER_SCHEMA_VERSION
        or marker.get("owner") != "iwfm-land-use-viewer"
        or not isinstance(marker.get("artifacts"), list)
    ):
        raise ValueError(f"static output has an unsupported ownership record: {directory}")
    try:
        verify_inventory(directory, marker["artifacts"])
    except ValueError as error:
        raise ValueError(
            f"static output is not a verified viewer-owned destination: {error}"
        ) from error
    expected_directories = set()
    for record in marker["artifacts"]:
        parent = Path(record["path"]).parent
        while str(parent) != ".":
            expected_directories.add(parent.as_posix())
            parent = parent.parent
    actual_directories = {
        path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_dir()
    }
    if actual_directories != expected_directories:
        raise ValueError(
            "static output is not a verified viewer-owned destination: "
            "unexpected or missing directories"
        )


def publish_directory(
    staged: Path,
    destination: Path,
    *,
    overwrite: bool,
    protected_paths=(),
    setting: str = "output directory",
    verify_existing=None,
    verify_published=None,
    keep_backup: bool = False,
) -> tuple[Path, ...]:
    """Promote a complete staged directory and preserve recoverable old output."""
    if keep_backup and not overwrite:
        raise ValueError(f"{setting}: backup retention requires explicit overwrite authorization")
    destination = validate_output_path(
        destination,
        protected_paths,
        setting=setting,
        allow_existing=overwrite,
        allow_empty_directory=not overwrite,
        expected_kind="directory",
    )
    staged = Path(staged)
    if not staged.is_dir() or staged.is_symlink():
        raise ValueError(f"{setting}: staged directory is unavailable or linked: {staged}")
    if staged.parent.resolve() != destination.parent.resolve():
        raise ValueError(f"{setting}: staging and destination must share the same parent directory")
    inventory_files(staged, excluded={OWNER_MARKER})

    backup = None
    verify_backup = False
    promoted = False
    try:
        if destination.exists():
            is_empty = not any(destination.iterdir())
            if not is_empty:
                if not overwrite:
                    raise ValueError(f"{setting}: populated destination exists: {destination}")
                if verify_existing is None:
                    raise ValueError(f"{setting}: refusing to replace an unverified directory")
                verify_existing(destination)
                verify_backup = True
            backup = _backup_path(destination)
            os.replace(destination, backup)
        os.rename(staged, destination)
        promoted = True
        if verify_published is not None:
            verify_published(destination)
    except Exception as error:
        recovery_errors = []
        if promoted and destination.exists():
            recovery = _backup_path(destination)
            try:
                os.replace(destination, recovery)
            except OSError as recovery_error:
                recovery_errors.append(
                    f"could not preserve failed publication at {destination}: {recovery_error}"
                )
            else:
                recovery_errors.append(f"failed publication preserved at {recovery}")
        if backup is not None and backup.exists():
            try:
                os.replace(backup, destination)
            except OSError as restore_error:
                recovery_errors.append(
                    f"could not restore backup {backup} to {destination}: {restore_error}"
                )
        message = f"{setting}: publication failed: {error}"
        if recovery_errors:
            message += "; recovery details: " + "; ".join(recovery_errors)
        if backup is not None and backup.exists():
            message += f"; recoverable backup: {backup}"
        raise RuntimeError(message) from error

    if backup is not None:
        try:
            if verify_backup and verify_existing is not None:
                verify_existing(backup)
            if keep_backup:
                return (backup,)
            shutil.rmtree(backup)
        except OSError as error:
            raise RuntimeError(
                f"{setting}: publication succeeded and verified, but backup cleanup failed at "
                f"{backup}: {error}"
            ) from error
        except ValueError as error:
            raise RuntimeError(
                f"{setting}: publication succeeded, but the prior backup changed and was "
                f"preserved at {backup}: {error}"
            ) from error
    return ()
