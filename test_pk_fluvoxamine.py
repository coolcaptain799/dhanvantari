from APIs.dailymed import compare_dailymed_structured_versions

SET_ID = "3f6d6fcd-e9f9-42c8-bfa2-bb2cfc9ed258"

result = compare_dailymed_structured_versions(
    SET_ID, "6", "9"
)

for section in result.get("changed_sections", []):
    if "12.3" not in section.get("title", ""):
        continue

    old = section.get("previous_text", "")
    new = section.get("current_text", "")

    for label, text in [
        ("VERSION 6", old),
        ("VERSION 9", new),
    ]:
        print(f"\n--- {label}: FLUVOXAMINE ---")

        position = text.lower().find("fluvoxamine")

        if position == -1:
            print("Not found")
        else:
            print(text[max(0, position - 500):position + 1200])