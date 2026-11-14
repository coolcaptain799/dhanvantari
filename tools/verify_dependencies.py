"""Dhanvantari Layer 3: Dependency reproducibility verification.

Checks dependency manifests, installed packages, and version pinning.
Uses only the Python standard library.
"""

import importlib.metadata
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MANIFEST_NAMES = (
    "requirements.txt",
    "requirements-dev.txt",
    "requirements-test.txt",
    "pyproject.toml",
    "Pipfile",
)

NAME_PATTERN = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)"
)
PIN_PATTERN = re.compile(r"^\s*[A-Za-z0-9][A-Za-z0-9._-]*\s*==\s*[^=<>!~\s]+")


def normalize_name(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def read_requirement_lines(path):
    """Read simple requirements.txt entries; ignore options and comments."""
    entries = []

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()

        if not line or line.startswith(("-", "git+", "http:", "https:")):
            continue

        # Remove environment markers; package presence is still checked.
        line = line.split(";", 1)[0].strip()

        match = NAME_PATTERN.match(line)
        if not match:
            continue

        name = match.group(1)
        pinned = bool(PIN_PATTERN.match(line))
        entries.append((name, pinned, raw_line.strip()))

    return entries


def main():
    print("=" * 68)
    print("DHANVANTARI - LAYER 3 DEPENDENCY REPRODUCIBILITY")
    print("=" * 68)
    print("Python:", sys.version.split()[0])
    print("Executable:", sys.executable)

    manifests = [
        ROOT / name
        for name in MANIFEST_NAMES
        if (ROOT / name).is_file()
    ]

    if not manifests:
        print("\n[FAIL] No supported dependency manifest found.")
        print("Expected one of:", ", ".join(MANIFEST_NAMES))
        print("Create requirements.txt before claiming reproducibility.")
        print("\nFINAL STATUS: FAIL")
        return 1

    print("\n[1] DEPENDENCY MANIFESTS")
    for path in manifests:
        print(f"[PASS] Found {path.name}")

    requirements_file = ROOT / "requirements.txt"
    if not requirements_file.is_file():
        print("\n[FAIL] requirements.txt is missing.")
        print("Other manifests were found, but this audit currently")
        print("requires requirements.txt for package-by-package checks.")
        print("\nFINAL STATUS: FAIL")
        return 1

    entries = read_requirement_lines(requirements_file)

    if not entries:
        print("\n[FAIL] requirements.txt contains no readable package entries.")
        print("\nFINAL STATUS: FAIL")
        return 1

    print("\n[2] INSTALLED DEPENDENCY CHECK")
    missing = []
    installed_count = 0
    unpinned = []

    installed_distributions = {
        normalize_name(dist.metadata["Name"]): dist.version
        for dist in importlib.metadata.distributions()
        if dist.metadata.get("Name")
    }

    for name, pinned, original in entries:
        normalized = normalize_name(name)
        version = installed_distributions.get(normalized)

        if version is None:
            print(f"[FAIL] {name}: not installed")
            missing.append(name)
        else:
            print(f"[PASS] {name}: installed ({version})")
            installed_count += 1

        if not pinned:
            unpinned.append(name)

    print("\n[3] VERSION REPRODUCIBILITY")
    if unpinned:
        for name in unpinned:
            print(f"[WARN] {name}: no exact == version pin")
    else:
        print("[PASS] All requirements use exact == version pins")

    failed = bool(missing)
    if unpinned:
        failed = True

    print("\n" + "-" * 68)
    print(f"Manifest entries: {len(entries)}")
    print(f"Installed: {installed_count}")
    print(f"Missing: {len(missing)}")
    print(f"Unpinned: {len(unpinned)}")
    print("Note: This checks package presence and exact pins, not dependency")
    print("conflicts, hashes, platform-specific wheels, or clean-install success.")
    print(f"FINAL STATUS: {'PASS' if not failed else 'FAIL'}")

    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
