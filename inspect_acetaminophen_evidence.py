from pprint import pprint
from engine.adme_integration_test import run_adme_integration

result = run_adme_integration(
    "pubchem_acetaminophen_adme.json",
    None
)

print("=== PUBCHEM EVIDENCE DETAILS ===")

for field, items in result["pubchem_evidence"].items():
    print("\nFIELD:", field)

    if not isinstance(items, list):
        items = [items]

    for item in items:
        if hasattr(item, "to_dict"):
            pprint(item.to_dict())
        elif hasattr(item, "__dict__"):
            pprint(vars(item))
        else:
            pprint(item)