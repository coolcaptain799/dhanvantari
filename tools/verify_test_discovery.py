
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"

def main():
    print("=" * 60)
    print("DHANVANTARI - LAYER 1 TEST VERIFICATION")
    print("=" * 60)

    if not ENGINE.is_dir():
        print("[FAIL] engine folder not found")
        return 1

    tests = list(ENGINE.glob("test_*.py"))
    root_scripts = list(ROOT.glob("test_*.py"))

    if not tests:
        print("[FAIL] No engine test modules found")
        return 1

    print(f"[PASS] Engine test modules: {len(tests)}")
    print(f"[PASS] Root-level scripts excluded: {len(root_scripts)}")

    command = [
        sys.executable, "-m", "unittest",
        "discover", "-s", str(ENGINE),
        "-p", "test_*.py", "-v"
    ]

    result = subprocess.run(command, cwd=ROOT)

    if result.returncode != 0:
        print("\nFINAL STATUS: FAIL")
        return result.returncode

    print("\nFINAL STATUS: PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
