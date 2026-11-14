"""Dhanvantari Layer 4: live API integration smoke test."""

import sys
import traceback
from pathlib import Path

# When this file is run from tools\, Python otherwise places tools\ rather
# than the project root on sys.path. Add the project root explicitly.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

EXPECTED_SOURCES = [
    "RxNorm / Identity Resolver",
    "PubChem",
    "ChEMBL",
    "RxClass",
    "WHO ATC/DDD Index",
    "openFDA",
    "DailyMed",
]


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def main():
    print("=" * 68)
    print("DHANVANTARI - LAYER 4 LIVE API INTEGRATION")
    print("=" * 68)
    print("Python:", sys.version.split()[0])
    print("Project root:", PROJECT_ROOT)
    print("Medicine: acetaminophen")
    print("Pipeline: engine.aggregator.aggregate_medicine_dict")
    print()

    if not (PROJECT_ROOT / "engine").is_dir():
        print("[FAIL] Project root does not contain an engine folder.")
        print("Expected:", PROJECT_ROOT / "engine")
        print("\nFINAL STATUS: FAIL")
        return 1

    try:
        from engine.aggregator import aggregate_medicine_dict
    except Exception as exc:
        print("[FAIL] Could not import aggregation pipeline.")
        print(type(exc).__name__ + ":", exc)
        traceback.print_exc()
        print("\nFINAL STATUS: FAIL")
        return 1

    try:
        result = aggregate_medicine_dict("acetaminophen")
    except Exception as exc:
        print("[FAIL] Aggregation pipeline raised an exception.")
        print(type(exc).__name__ + ":", exc)
        traceback.print_exc()
        print("\nFINAL STATUS: FAIL")
        return 1

    if not isinstance(result, dict):
        print("[FAIL] Aggregation did not return a dictionary.")
        print("Returned type:", type(result).__name__)
        print("\nFINAL STATUS: FAIL")
        return 1

    print("[PASS] Aggregation pipeline returned a record.")
    print("[INFO] Top-level keys:", ", ".join(sorted(result.keys())))

    # DrugRecord.to_dict() nests source records under evidence.sources.
    # Keep the top-level fallback for compatibility with older result shapes.
    evidence = result.get("evidence", {})
    if isinstance(evidence, dict):
        source_records = evidence.get("sources", [])
    else:
        source_records = []

    if not isinstance(source_records, list):
        source_records = result.get("sources", [])

    if not isinstance(source_records, list):
        source_records = []

    matches = {}
    for item in source_records:
        if isinstance(item, dict):
            name = item.get("source")
            if isinstance(name, str):
                matches.setdefault(name, item)

    print("\n[1] LIVE SOURCE RETRIEVAL")
    successful = 0
    failed = 0
    unavailable = 0

    for source in EXPECTED_SOURCES:
        item = matches.get(source)
        if item is None:
            print(f"[WARN] {source}: source record not found")
            unavailable += 1
            continue

        status = str(item.get("status", "status_not_provided")).lower()
        if status == "success":
            print(f"[PASS] {source}: success")
            successful += 1
        elif status in ("no_evidence", "not_found", "empty"):
            print(f"[WARN] {source}: {status}")
            unavailable += 1
        else:
            detail = item.get("error") or item.get("message") or ""
            print(f"[FAIL] {source}: {status} {detail}".rstrip())
            failed += 1

    print("\n[2] SUMMARY")
    print("Successful sources:", successful)
    print("No evidence / unavailable:", unavailable)
    print("Failed sources:", failed)
    print("Expected sources:", len(EXPECTED_SOURCES))
    print("\nNote: Retrieval success does not establish clinical accuracy,")
    print("evidence completeness, or independent source confirmation.")

    if failed:
        print("FINAL STATUS: FAIL")
        return 1

    if successful == 0 or unavailable:
        print("FINAL STATUS: REVIEW")
        return 2

    print("FINAL STATUS: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
