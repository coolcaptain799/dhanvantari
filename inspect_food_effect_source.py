from engine.pubchem import (
    load_pubchem_adme_json,
    extract_pubchem_adme,
)

raw = load_pubchem_adme_json(
    "pubchem_acetaminophen_adme.json"
)

if isinstance(raw, dict) and isinstance(raw.get("Record"), dict):
    raw = raw["Record"]

result = extract_pubchem_adme(raw)

print("=" * 70)
print("FOOD EFFECT SOURCE SEARCH")
print("=" * 70)

records = result.get("supporting_information", [])

terms = [
    "food",
    "delay",
    "extended-release",
]

for index, item in enumerate(records):
    text = item if isinstance(item, str) else str(item)

    if any(term in text.lower() for term in terms):
        print("\nMATCH:", index)
        print(text[:3000])

print("\nTOTAL SUPPORTING RECORDS:", len(records))