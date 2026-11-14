
"""Dhanvantari Layer 2: Safety verification."""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from database.drug_record import DrugRecord
from engine.aggregator import _populate_dailymed
from APIs.dailymed import _extract_sections_from_root

CHECKS = [
    ("Contraindications", "clinical_information", "contraindications", "Contraindications"),
    ("Warnings", "clinical_information", "warnings", "Warnings"),
    ("Precautions", "clinical_information", "precautions", "Precautions"),
    ("Adverse reactions", "clinical_information", "adverse_reactions", "Adverse Reactions"),
    ("Pregnancy", "special_populations", "pregnancy", "Pregnancy"),
    ("Lactation", "special_populations", "lactation", "Lactation"),
    ("Pediatric", "special_populations", "pediatric", "Pediatric Use"),
    ("Geriatric", "special_populations", "geriatric", "Geriatric Use"),
    ("Renal impairment", "special_populations", "renal", "Renal Impairment"),
    ("Hepatic impairment", "special_populations", "hepatic", "Hepatic Impairment"),
    ("Overdose", "safety", "overdose", "Overdosage"),
    ("Toxicity", "safety", "toxicity", "Toxicity"),
    ("Boxed/important warnings", "safety", "important_warnings", "Boxed Warning"),
]


def has_value(value):
    return value is not None and value != "" and value != [] and value != {}


def main():
    passed = 0
    failed = 0

    print("=" * 65)
    print("DHANVANTARI - LAYER 2 SAFETY VERIFICATION")
    print("=" * 65)

    # 1. Synthetic mapping tests
    print("\n[1] SYNTHETIC MAPPING TESTS")

    for label, group, field, heading in CHECKS:
        record = DrugRecord()
        bucket = getattr(record, group)

        fixture = {
            "status": "success",
            "sections": [{
                "title": heading,
                "text": f"Verification fixture for {label}."
            }]
        }

        _populate_dailymed(record, fixture)

        if field in bucket and has_value(bucket.get(field)):
            print(f"[PASS] {label}")
            passed += 1
        else:
            print(f"[FAIL] {label}")
            failed += 1

    # 2. Real DailyMed XML extraction
    print("\n[2] REAL DAILYMED XML EXTRACTION")

    xml_path = ROOT / "dailymed_abrocitinib_spl.xml"

    if not xml_path.exists():
        print("[FAIL] XML fixture missing")
        failed += 1
    else:
        try:
            root = ET.parse(xml_path).getroot()
            sections = _extract_sections_from_root(root)

            print(f"[PASS] XML parsed: {len(sections)} sections")
            passed += 1

            headings = [
                item["title"].strip().lower()
                for item in sections
                if item.get("title")
            ]

            expected = [
                "contraindications",
                "warnings and precautions",
                "adverse reactions",
                "pregnancy",
                "lactation",
                "pediatric use",
                "geriatric use",
                "renal impairment",
                "hepatic impairment",
                "overdosage",
                "nonclinical toxicology",
            ]

            for heading in expected:
                found = any(heading in actual for actual in headings)

                if found:
                    print(f"[PASS] Real heading: {heading}")
                    passed += 1
                else:
                    print(f"[FAIL] Real heading: {heading}")
                    failed += 1

            # 3. Real-label aggregator mapping
            print("\n[3] REAL-LABEL AGGREGATOR MAPPING")

            record = DrugRecord()
            _populate_dailymed(
                record,
                {"status": "success", "sections": sections}
            )

            real_checks = [
                ("Pregnancy", record.special_populations.get("pregnancy")),
                ("Lactation", record.special_populations.get("lactation")),
            ]

            for label, value in real_checks:
                if has_value(value):
                    print(f"[PASS] Real mapping: {label}")
                    passed += 1
                else:
                    print(f"[FAIL] Real mapping: {label}")
                    failed += 1

        except Exception as exc:
            print(f"[FAIL] Real XML verification: {exc}")
            failed += 1

    print("\n" + "-" * 65)
    print(f"Total checks: {passed + failed}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print("Real-label checks are extraction checks, not full clinical validation.")
    print(f"FINAL STATUS: {'PASS' if failed == 0 else 'FAIL'}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
