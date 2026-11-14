from APIs.dailymed import compare_dailymed_structured_versions

SET_ID = "3f6d6fcd-e9f9-42c8-bfa2-bb2cfc9ed258"

result = compare_dailymed_structured_versions(
    SET_ID, "6", "9"
)

tables = result["structured_comparison"]["changed_tables"]

for table in tables:
    if table.get("section_title") == "12.3 Pharmacokinetics":
        print("\nPK TABLE FOUND")

        print("\nPREVIOUS ROWS:")
        for row in table.get("previous_rows", []):
            print(row)

        print("\nCURRENT ROWS:")
        for row in table.get("current_rows", []):
            print(row)

        print("\nCHANGE TYPE:")
        print(table.get("table_change_type"))

        print("\nCLINICAL RELEVANCE:")
        print(table.get("clinical_relevance"))