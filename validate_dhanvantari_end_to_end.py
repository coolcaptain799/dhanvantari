
"""
Dhanvantari live end-to-end ADME integration validation.

Runs the real aggregator once for acetaminophen, then checks:
- canonical identity resolution
- live source retrieval
- coexistence of DailyMed and PubChem PK evidence
- required evidence provenance fields
- duplicate evidence records
- DailyMed product-level route and dosage form metadata

This is an integration/data-lineage check, not proof of clinical accuracy.
"""

from collections import Counter
import json
import sys

from engine.aggregator import aggregate_medicine


MEDICINE = "acetaminophen"

REQUIRED_SOURCES = {
    "RxNorm / Identity Resolver",
    "PubChem",
    "DailyMed",
}


def route_of(record):
    """Return a route only when explicit wording exists in value/provenance."""
    value = record.get("value", "")
    provenance = record.get("evidence", "")
    text = f"{value} {provenance}".lower()

    if any(term in text for term in (
        "intravenous",
        " iv infusion",
        "iv administration",
        "intravenous infusion",
    )):
        return "IV"

    if any(term in text for term in (
        "oral",
        "orally",
        "by mouth",
        "oral administration",
    )):
        return "ORAL"

    return "UNSPECIFIED"


def dailymed_pk_coverage_exhaustively_unavailable(source_entry):
    """True only when DailyMed retrieval succeeded and candidate search was exhaustive."""
    if not isinstance(source_entry, dict):
        return False

    return (
        source_entry.get("status") == "success"
        and source_entry.get("pk_coverage_status")
        == "not_available_in_candidate_set"
        and source_entry.get("candidate_search_complete") is True
    )


def main():
    print("=" * 72)
    print("DHANVANTARI LIVE END-TO-END VALIDATION")
    print("Medicine:", MEDICINE)
    print("=" * 72)

    # One real aggregator call.
    record = aggregate_medicine(MEDICINE)
    data = record.to_dict()

    identity = data.get("identity", {})
    source_entries = data.get("evidence", {}).get("sources", [])

    source_status = {
        item.get("source"): item.get("status")
        for item in source_entries
        if isinstance(item, dict)
    }

    print("\n[1] IDENTITY")
    print("Generic name:", identity.get("generic_name"))
    print("RxNorm ID:", identity.get("rxnorm_id"))

    print("\n[2] LIVE SOURCE RETRIEVAL")

    for name in sorted(source_status):
        print(f"{name}: {source_status[name]}")

    dailymed_source_entry = next(
        (
            item for item in source_entries
            if isinstance(item, dict)
            and item.get("source") == "DailyMed"
        ),
        None,
    )

    if dailymed_source_entry:
        print(
            "DailyMed PK coverage:",
            dailymed_source_entry.get(
                "pk_coverage_status",
                "not_reported",
            ),
        )
        print(
            "DailyMed candidate search complete:",
            dailymed_source_entry.get(
                "candidate_search_complete",
                False,
            ),
        )

    pk = data.get("pharmacology", {}).get(
        "pharmacokinetics",
        {},
    )

    evidence_map = pk.get("evidence", {})

    if not isinstance(evidence_map, dict):
        evidence_map = {}

    records = []

    for field, items in evidence_map.items():
        if not isinstance(items, list):
            continue

        for item in items:
            if isinstance(item, dict):
                records.append((field, item))

    by_source = Counter(
        item.get("source", "UNKNOWN")
        for _, item in records
    )

    by_domain = Counter(
        field.split(".", 1)[0]
        for field, _ in records
    )

    route_counts = Counter(
        route_of(item)
        for _, item in records
    )

    print("\n[3] ADME EVIDENCE INVENTORY")
    print("Total PK evidence records:", len(records))
    print("Evidence by source:", dict(by_source))
    print("Evidence by ADME domain:", dict(by_domain))
    print("Explicit route context:", dict(route_counts))

    print("\n[4] SOURCE-SPECIFIC EVIDENCE SAMPLES")

    for desired_source in ("DailyMed", "PubChem"):
        matches = [
            (field, item)
            for field, item in records
            if item.get("source") == desired_source
        ]

        print(f"\n{desired_source}: {len(matches)} records")

        for field, item in matches[:3]:
            value = str(item.get("value", "")).replace("\n", " ")

            print(" Field:", field)
            print(" Value:", value[:260])
            print(" Route:", route_of(item))
            print(" Evidence type:", item.get("evidence_type"))
            print(" Source priority:", item.get("source_priority"))

            provenance = item.get("evidence")

            if provenance is not None:
                print(
                    " Provenance:",
                    str(provenance).replace("\n", " ")[:220],
                )

    # Exact duplicate detection.
    seen = set()
    duplicates = []

    for field, item in records:
        key = (
            field,
            json.dumps(item, sort_keys=True, default=str),
        )

        if key in seen:
            duplicates.append(field)

        seen.add(key)

    print("\n[5] DUPLICATE CHECK")
    print("Exact duplicate evidence records:", len(duplicates))

    if duplicates:
        print("Duplicate fields:", duplicates)

    # Evidence assessment.
    assessment = data.get("evidence", {}).get(
        "assessment",
        {},
    )

    if isinstance(assessment, dict):
        print("\n[6] EVIDENCE ASSESSMENT")

        for key in (
            "source_success_count",
            "evidence_record_count",
            "by_source",
            "by_domain",
            "unclassified_record_count",
        ):
            if key in assessment:
                print(f"{key}:", assessment[key])

    failures = []

    # Identity validation.
    if not identity.get("generic_name"):
        failures.append(
            "canonical identity was not populated"
        )

    # Required source validation.
    for source in REQUIRED_SOURCES:
        if source_status.get(source) != "success":
            failures.append(
                f"required source did not return success: {source} "
                f"(status={source_status.get(source)!r})"
            )

    # DailyMed evidence validation.
    if by_source.get("DailyMed", 0) == 0:
        if dailymed_pk_coverage_exhaustively_unavailable(
            dailymed_source_entry
        ):
            print(
                "DailyMed PK coverage: UNAVAILABLE after exhaustive "
                "candidate search; recorded as a source-coverage "
                "limitation, not an integration failure."
            )
        else:
            failures.append(
                "no DailyMed PK evidence records stored and "
                "exhaustive unavailability was not established"
            )

    # PubChem evidence validation.
    if by_source.get("PubChem", 0) == 0:
        failures.append(
            "no PK evidence records stored for PubChem"
        )

    if not records:
        failures.append(
            "no PK evidence records were stored"
        )

    # Provenance validation.
    missing_provenance = [
        field
        for field, item in records
        if not item.get("source")
        or "value" not in item
        or not item.get("evidence_type")
        or item.get("source_priority") is None
    ]

    if missing_provenance:
        failures.append(
            "evidence records missing required provenance fields: "
            f"{missing_provenance[:10]}"
        )

    # Duplicate validation.
    if duplicates:
        failures.append(
            "exact duplicate PK evidence records detected"
        )

    # Report explicit route wording in PK evidence for diagnostics only.
    # This is NOT a pass/fail requirement because product route and
    # individual PK observation route are different data concepts.
    dailymed_iv = [
        (field, item)
        for field, item in records
        if item.get("source") == "DailyMed"
        and route_of(item) == "IV"
    ]

    print(
        "\nDailyMed PK evidence with explicit IV context:",
        len(dailymed_iv),
    )

    # Validate selected DailyMed product-level metadata.
    product_metadata = identity.get(
        "dailymed_product_metadata",
        {},
    )

    if not isinstance(product_metadata, dict):
        product_metadata = {}

    routes = product_metadata.get("routes", [])
    dosage_forms = product_metadata.get("dosage_forms", [])

    route_names = [
        str(item.get("display_name", "")).strip().upper()
        for item in routes
        if isinstance(item, dict)
    ]

    dosage_form_names = [
        str(item.get("display_name", "")).strip().upper()
        for item in dosage_forms
        if isinstance(item, dict)
    ]

    print("\n[7] DAILYMED PRODUCT METADATA")
    print("Metadata status:", product_metadata.get("status"))
    print("Product routes:", route_names)
    print("Dosage forms:", dosage_form_names)

    if product_metadata.get("status") != "success":
        failures.append(
            "DailyMed product metadata extraction was unsuccessful"
        )

    if "INTRAVENOUS" not in route_names:
        failures.append(
            "Selected DailyMed product did not retain the expected IV route"
        )

    if "INJECTION, SOLUTION" not in dosage_form_names:
        failures.append(
            "Selected DailyMed product did not retain injection dosage form"
        )

    # Final result.
    print("\n" + "=" * 72)

    if failures:
        print("VALIDATION STATUS: FAIL")

        for failure in failures:
            print(" -", failure)

        print("=" * 72)
        return 1

    print("VALIDATION STATUS: PASS")
    print("Live integration and PK evidence lineage checks passed.")
    print(
        "This does not establish clinical correctness "
        "or broad drug coverage."
    )
    print("=" * 72)

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("\nVALIDATION STATUS: ERROR")
        print(type(exc).__name__ + ":", exc)
        raise
