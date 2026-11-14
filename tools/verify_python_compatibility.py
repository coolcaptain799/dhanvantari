"""
Dhanvantari - Python compatibility audit
Read-only checks: does not modify project source files.
Run from the project root:
    py -3.15 tools\verify_python_compatibility.py
"""

from pathlib import Path
import importlib
import sys
import warnings

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
EXCLUDED_DIRS = {
    ".git", ".venv", ".venv_verify", "__pycache__",
    "venv", "env", "node_modules", ".pytest_cache"
}

# Core runtime modules and API adapters used by the current aggregation path.
IMPORT_TARGETS = [
    "database.drug_record",
    "engine.aggregator",
    "engine.identity_resolver",
    "engine.moa_aggregator",
    "engine.dailymed_selector",
    "engine.pharmacokinetics",
    "engine.dailymed_mapper",
    "engine.pubchem",
    "engine.pubchem_mapper",
    "engine.pubchem_evidence",
    "engine.dailymed_ddi",
    "engine.evidence_engine",
    "APIs.pubchem",
    "APIs.who",
    "APIs.rxclass",
    "APIs.chembl",
    "APIs.openfda",
    "APIs.dailymed",
    "APIs.rxnorm",
]

def python_files():
    for path in ROOT.rglob("*.py"):
        if any(part in EXCLUDED_DIRS for part in path.parts):
            continue
        yield path

def main():
    print("=" * 68)
    print("DHANVANTARI - PYTHON COMPATIBILITY AUDIT")
    print("=" * 68)
    print("Python:", sys.version.replace("\n", " "))
    print("Executable:", sys.executable)
    print("Project root:", ROOT)
    print()

    # 1. Interpreter baseline
    print("[1] INTERPRETER")
    if sys.version_info >= (3, 15):
        print("[PASS] Running on Python 3.15 or newer")
        interpreter_ok = True
    else:
        print("[WARN] This audit was intended for Python 3.15")
        interpreter_ok = False

    # 2. Syntax compilation without writing .pyc files
    print("\n[2] PROJECT SYNTAX COMPILATION")
    files = list(python_files())
    syntax_errors = []
    for path in files:
        try:
            source = path.read_text(encoding="utf-8-sig")
            compile(source, str(path), "exec")
        except Exception as exc:
            syntax_errors.append((path.relative_to(ROOT), exc))

    print("Python files scanned:", len(files))
    for path, exc in syntax_errors:
        print("[FAIL]", path, "-", type(exc).__name__ + ":", exc)
    if not syntax_errors:
        print("[PASS] All discovered Python files compile successfully")

    # 3. Import checks, recording deprecation warnings separately
    print("\n[3] CORE MODULE IMPORTS")
    import_failures = []
    deprecation_warnings = []

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", DeprecationWarning)
        for module_name in IMPORT_TARGETS:
            try:
                importlib.import_module(module_name)
                print("[PASS]", module_name)
            except Exception as exc:
                import_failures.append((module_name, exc))
                print("[FAIL]", module_name, "-", type(exc).__name__ + ":", exc)

        for item in caught:
            if issubclass(item.category, DeprecationWarning):
                deprecation_warnings.append(item)

    # 4. Final summary
    print("\n[4] SUMMARY")
    print("Python files scanned:", len(files))
    print("Syntax failures:", len(syntax_errors))
    print("Core modules checked:", len(IMPORT_TARGETS))
    print("Import failures:", len(import_failures))
    print("Deprecation warnings:", len(deprecation_warnings))

    if deprecation_warnings:
        print("\n[DEPRECATION WARNING DETAILS]")
        for item in deprecation_warnings:
            print(item.filename, "line", item.lineno, "-", item.message)

    if syntax_errors or import_failures or not interpreter_ok:
        print("\nFINAL STATUS: REVIEW")
        return 1

    print("\nFINAL STATUS: PASS")
    print("Scope: syntax and selected core imports only; this is not a")
    print("complete behavioral or third-party Python 3.15 certification.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
