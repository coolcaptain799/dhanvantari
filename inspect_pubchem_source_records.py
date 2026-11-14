from pprint import pprint

from engine.pubchem import (
    load_pubchem_adme_json,
    extract_pubchem_adme,
)

from engine.pubchem_mapper import map_pubchem_to_adme


raw = load_pubchem_adme_json(
    "pubchem_acetaminophen_adme.json"
)

if isinstance(raw, dict) and isinstance(raw.get("Record"), dict):
    raw = raw["Record"]

mapped = map_pubchem_to_adme(
    extract_pubchem_adme(raw)
)

targets = [
    ("FOOD EFFECT", "absorption", "food_effect"),
    (
        "PERCENT EXCRETED UNCHANGED",
        "elimination",
        "percent_excreted_unchanged",
    ),
]

for label, section, field in targets:
    print("\n" + "=" * 70)
    print(label)
    print("=" * 70)

    print("\nMAPPED VALUE:")
    pprint(mapped.get(section, {}).get(field))

    if section == "absorption":
        records = extract_pubchem_adme(raw).get("absorption", [])
    else:
        records = extract_pubchem_adme(raw).get(
            "route_of_elimination", []
        )

    print("\nORIGINAL SOURCE RECORDS:")
    pprint(records)