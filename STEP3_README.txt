Dhanvantari — PubChem Aggregator Identity Gates (Step 3)

Files in this patch:
  engine/aggregator.py
  test_pubchem_aggregator_identity_gates.py

Apply:
1. Back up your current engine/aggregator.py.
2. Extract this ZIP into the project root, preserving folders, and replace files when prompted.
3. Run the verification command below from the activated project environment.

Verification command:
py -m unittest test_pubchem_record_enrichment test_product_identity_aggregation test_physicochemical_pubchem_integration test_pubchem_aggregator_identity_gates -v

Policy implemented:
- Explicit identity_status is fail-closed: only "validated_name_match" is eligible.
- "unverified", "ambiguous", "inconclusive", null, and unknown explicit statuses cannot populate PubChem chemistry/descriptors or supply a PUG-View CID.
- Legacy PubChem responses with no identity_status key remain accepted for backward compatibility.

This patch does not establish independent structure-based identity verification. That is a separate later milestone.

Local verification performed by the patch author in an extracted copy of the supplied project archive, with the previously supplied Step 1 and Step 2 patches applied:
22 targeted tests passed.
Your own working project still requires local verification after applying this patch.
