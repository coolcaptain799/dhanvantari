
from APIs.dailymed import _build_spl_narrative_changes


def run_test(name, previous_text, current_text, expected_added, expected_removed):
    base = {
        "changed_sections": [{
            "title": "TEST SECTION",
            "previous_text": previous_text,
            "current_text": current_text,
        }],
        "added_sections": [],
        "removed_sections": [],
    }

    result = _build_spl_narrative_changes(base)
    change = result["changes"][0]

    added = change["added_phrases"]
    removed = change["removed_phrases"]

    passed = (
        len(added) == expected_added
        and len(removed) == expected_removed
    )

    print(f"\n{'PASS' if passed else 'FAIL'}: {name}")
    print("Added:", added)
    print("Removed:", removed)

    return passed


tests = []

# Test 1: Sentence reordering
tests.append(run_test(
    "Sentence reordering",
    "Abrocitinib inhibits JAK1. Treatment reduces inflammation.",
    "Treatment reduces inflammation. Abrocitinib inhibits JAK1.",
    0, 0
))

# Test 2: Hyphenation normalization
tests.append(run_test(
    "Child-Pugh hyphenation",
    "Dose adjustment is required in Child-Pugh impairment.",
    "Dose adjustment is required in Child Pugh impairment.",
    0, 0
))

# Test 3: Genuine CYP2C19 addition
tests.append(run_test(
    "CYP2C19 addition",
    "Abrocitinib exposure is unchanged.",
    "Abrocitinib exposure is unchanged. CYP2C19 poor metabolizers may have increased exposure.",
    1, 0
))

# Test 4: Genuine dosage modification
tests.append(run_test(
    "Dosage modification",
    "The recommended dose is 100 mg once daily.",
    "The recommended dose is 50 mg once daily.",
    1, 1
))

# Test 5: Duplicate sentence removal
tests.append(run_test(
    "Duplicate sentence removal",
    "Abrocitinib inhibits JAK1. Abrocitinib inhibits JAK1.",
    "Abrocitinib inhibits JAK1.",
    0, 1
))

print("\n" + "=" * 50)
print(f"RESULT: {sum(tests)}/{len(tests)} tests passed")
print("=" * 50)
