"""Verify the Python runtime and package pins used by the CI workflow."""

import importlib.metadata
import platform
from pathlib import Path
import struct
import sys


def read_pins(path: Path) -> dict[str, str]:
    pins = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        name, separator, version = line.partition("==")
        if not separator or not name or not version:
            raise ValueError(f"Expected an exact package pin in {path}: {line}")
        pins[name] = version
    return pins


def main() -> int:
    print(f"Python: {sys.version}")
    print(f"Implementation: {platform.python_implementation()}")
    print(f"Platform: {platform.platform()}")
    print(f"Architecture: {platform.machine()}, {struct.calcsize('P') * 8}-bit")
    print(f"pip: {importlib.metadata.version('pip')}")

    if (
        platform.system() != "Windows"
        or platform.python_implementation() != "CPython"
        or sys.version_info[:3] != (3, 13, 13)
        or struct.calcsize("P") != 8
        or platform.machine().lower() not in {"amd64", "x86_64"}
    ):
        raise SystemExit("CI requires Windows x64 with CPython 3.13.13.")

    mismatches = []
    for name, expected in read_pins(Path("constraints.txt")).items():
        try:
            actual = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            actual = "not installed"
        print(f"{name}=={actual} (expected {expected})")
        if actual != expected:
            mismatches.append(name)

    ruff_pins = read_pins(Path("requirements-dev.txt"))
    expected_ruff = ruff_pins.get("ruff")
    if expected_ruff is None:
        raise ValueError("requirements-dev.txt must pin Ruff.")
    actual_ruff = importlib.metadata.version("ruff")
    print(f"Ruff: {actual_ruff} (expected {expected_ruff})")
    if actual_ruff != expected_ruff:
        mismatches.append("ruff")

    if mismatches:
        raise SystemExit(f"Dependency version mismatch: {', '.join(mismatches)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
