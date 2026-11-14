import difflib

from APIs.dailymed import compare_dailymed_structured_versions

SET_ID = "3f6d6fcd-e9f9-42c8-bfa2-bb2cfc9ed258"

result = compare_dailymed_structured_versions(
    SET_ID,
    "6",
    "9"
)

sections = result.get("changed_sections", [])

for section in sections:
    title = section.get("title", "")

    if "12.3" not in title:
        continue

    old_text = section.get("previous_text", "")
    new_text = section.get("current_text", "")

    old_lines = old_text.split()
    new_lines = new_text.split()

    differences = list(difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile="SPL_V6",
        tofile="SPL_V9",
        lineterm=""
    ))

    print("\nPK SECTION:", title)
    print("Previous word count:", len(old_lines))
    print("Current word count:", len(new_lines))
    print("Difference lines:", len(differences))

    for line in differences[:100]:
        print(line)

    if not differences:
        print("No textual differences detected.")