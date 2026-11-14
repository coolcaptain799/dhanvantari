from pprint import pprint
from engine.adme_integration_test import run_adme_integration

result = run_adme_integration(
    "pubchem_acetaminophen_adme.json",
    None
)

final_adme = result["final_adme"]

for domain, fields in final_adme.items():
    print("\n==========", domain.upper(), "==========")

    for field, data in fields.items():
        print("\nFIELD:", field)

        if isinstance(data, dict):
            print("PRIMARY:")
            pprint(data.get("primary"))

            print("SUPPORTING:")
            pprint(data.get("supporting"))

            print("CORRELATION STATUS:")
            pprint(data.get("correlation_status"))
        else:
            pprint(data)