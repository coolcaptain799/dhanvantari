from pprint import pprint
from engine.adme_integration_test import run_adme_integration

result = run_adme_integration(
    "pubchem_acetaminophen_adme.json",
    None
)

targets = [
    "distribution.tissue_distribution",
    "distribution.other_distribution_information",
    "elimination.half_life",
    "elimination.percent_excreted_unchanged",
    "absorption.food_effect",
]

for field in targets:
    print("\n" + "=" * 70)
    print("FIELD:", field)
    print("=" * 70)

    evidence = result["pubchem_evidence"].get(field)

    if evidence is None:
        print("NO EVIDENCE")
    else:
        print("VALUE:")
        print(evidence.value)

        print("\nEVIDENCE METADATA:")
        pprint(evidence.evidence)