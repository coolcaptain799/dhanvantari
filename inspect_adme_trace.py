from pprint import pprint
from engine.adme_integration_test import run_adme_integration

result = run_adme_integration(
    "pubchem_acetaminophen_adme.json",
    None
)

targets = [
    "tissue_distribution",
    "other_distribution_information",
    "half_life",
    "percent_excreted_unchanged",
]

stages = [
    "pubchem_evidence",
    "aggregated",
    "correlated",
    "final_adme",
]

def find_field(data, target):
    if isinstance(data, dict):
        if target in data:
            return data[target]

        for value in data.values():
            found = find_field(value, target)
            if found is not None:
                return found

    elif isinstance(data, list):
        for value in data:
            found = find_field(value, target)
            if found is not None:
                return found

    return None


for stage in stages:
    print("\n" + "=" * 70)
    print("STAGE:", stage.upper())
    print("=" * 70)

    data = result.get(stage)

    for field in targets:
        print("\nFIELD:", field)
        value = find_field(data, field)
        pprint(value)