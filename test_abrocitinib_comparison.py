from APIs.dailymed import (
    compare_dailymed_structured_versions,
    build_compact_spl_change_report,
)

SET_ID = "3f6d6fcd-e9f9-42c8-bfa2-bb2cfc9ed258"

print("\nTesting Abrocitinib SPL version 6 vs 9")
print("=" * 65)

result = compare_dailymed_structured_versions(
    set_id=SET_ID,
    previous_version="6",
    current_version="9",
)

if not result:
    raise RuntimeError("Comparison returned no result.")

print("\nCOMPARISON KEYS:")
print(list(result.keys()))

print("\nCOMPACT REPORT:")
report = build_compact_spl_change_report(result, max_items=50)
print(report)

print("\nNARRATIVE CHANGE SUMMARY:")

narrative = result.get("narrative_comparison", {})

print("Added phrases:")
for item in narrative.get("added_phrases", []):
    print(item)

print("\nRemoved phrases:")
for item in narrative.get("removed_phrases", []):
    print(item)

print("\nCLINICAL REVIEW FLAGS:")
for item in result.get("clinical_review_flags", []):
    print(item)

print("\nTEST COMPLETED")