#!/usr/bin/env python
from __future__ import annotations
import re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path.cwd()
AGG = ROOT / "engine" / "aggregator.py"
TEST = ROOT / "engine" / "test_cross_domain_evidence_integration.py"
BACKUP = ROOT / "engine" / "aggregator.py.before_cross_domain_evidence.bak"

ANCHOR = '''    section_map = {}

    for section in sections:

        if not isinstance(
            section,
            dict
        ):
            continue

        title = section.get(
            "title"
        )

        text = section.get(
            "text"
        )

        if title and text:

            section_map[
                title.strip().lower()
            ] = text
'''

HELPER = r'''
# Cross-domain DailyMed evidence bridge: section-level text + SPL provenance.
_DAILYMED_DOMAIN_RULES = (
    ("contraindications", ("contraindication",)),
    ("warnings_and_precautions", ("warning", "precaution", "boxed warning")),
    ("adverse_reactions", ("adverse reaction", "adverse event")),
    ("special_populations", ("pregnancy", "lactation", "nursing mothers",
        "pediatric use", "geriatric use", "renal impairment",
        "hepatic impairment", "use in specific populations")),
    ("toxicology", ("overdosage", "overdose", "toxicology", "toxicity")),
    ("dosage_and_administration", ("dosage and administration", "dosage")),
    ("indications", ("indications and usage", "indications")),
)


def _classify_dailymed_section_domain(title):
    if not isinstance(title, str) or not title.strip():
        return None, None
    normalized = " ".join(title.casefold().replace("_", " ").split())
    number_match = re.match(r"^\s*(\d+)(?:\.(\d+))?\s+", normalized)
    if number_match:
        major = int(number_match.group(1))
        minor = number_match.group(2)
        numbered_domains = {
            1: "indications",
            2: "dosage_and_administration",
            4: "contraindications",
            5: "warnings_and_precautions",
            6: "adverse_reactions",
            8: "special_populations",
            10: "toxicology",
        }
        if major in numbered_domains:
            domain = numbered_domains[major]
            detail = normalized if domain == "special_populations" else None
            return domain, detail

    heading = re.sub(r"^\s*\d+(?:\.\d+)*\s*", "", normalized).strip(" .:-")
    for domain, terms in _DAILYMED_DOMAIN_RULES:
        for term in terms:
            if heading == term or heading.startswith(term):
                detail = heading if domain == "special_populations" else None
                return domain, detail
    return None, None


def _build_dailymed_clinical_domain_evidence(sections_result):
    if not isinstance(sections_result, dict):
        return []
    sections = sections_result.get("sections")
    if not isinstance(sections, list):
        return []
    label_metadata = sections_result.get("label_metadata")
    if not isinstance(label_metadata, dict):
        label_metadata = {}
    product_metadata = sections_result.get("product_metadata")
    if not isinstance(product_metadata, dict):
        product_metadata = {}
    shared = {
        "set_id": sections_result.get("selected_setid") or label_metadata.get("set_id") or label_metadata.get("setid"),
        "spl_version": label_metadata.get("spl_version"),
        "effective_date": label_metadata.get("effective_date"),
        "document_id": label_metadata.get("document_id"),
        "product_name": product_metadata.get("product_name"),
    }
    shared = {k: v for k, v in shared.items() if v not in (None, "")}
    try:
        from engine.adme_evidence import create_evidence
    except ImportError:
        from adme_evidence import create_evidence

    output, seen = [], set()
    for section in sections:
        if not isinstance(section, dict):
            continue
        title, text = section.get("title"), section.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        domain, detail = _classify_dailymed_section_domain(title)
        if not domain:
            continue
        clean_text = text.strip()
        key = (str(title).strip().casefold(), clean_text)
        if key in seen:
            continue
        seen.add(key)
        metadata = {
            **shared,
            "domain": domain,
            "domain_detail": detail,
            "section": str(title).strip(),
            "source_section": str(title).strip(),
            "evidence_scope": "regulatory_label_section_narrative",
            "clinical_fact_extraction": "not_performed",
            "independence_status": "not_established",
        }
        output.append(create_evidence(
            value=clean_text, unit=None, source="DailyMed",
            source_priority=1, evidence_type="regulatory_label",
            evidence=metadata,
        ))
    return output


def _store_dailymed_clinical_domain_evidence(record, sections_result):
    records = _build_dailymed_clinical_domain_evidence(sections_result)
    if not records:
        return 0
    inventory = record.evidence.get("clinical_domain_records")
    if not isinstance(inventory, list):
        inventory = []
        record.evidence["clinical_domain_records"] = inventory
    added = 0
    for item in records:
        serialized = item.to_dict() if hasattr(item, "to_dict") else item
        if serialized not in inventory:
            inventory.append(serialized)
            added += 1
    return added

'''

TESTS = r'''import unittest
from database.drug_record import DrugRecord
from engine.aggregator import (
    _build_dailymed_clinical_domain_evidence,
    _classify_dailymed_section_domain,
    _store_dailymed_clinical_domain_evidence,
)
from engine.evidence_engine import build_evidence_report


class CrossDomainEvidenceIntegrationTests(unittest.TestCase):
    def test_numbered_headings_map_to_domains(self):
        cases = {
            "4 CONTRAINDICATIONS": "contraindications",
            "5.1 Serious Infections": "warnings_and_precautions",
            "6 ADVERSE REACTIONS": "adverse_reactions",
            "8.4 Pediatric Use": "special_populations",
            "10 OVERDOSAGE": "toxicology",
            "2 DOSAGE AND ADMINISTRATION": "dosage_and_administration",
        }
        for heading, expected in cases.items():
            with self.subTest(heading=heading):
                self.assertEqual(_classify_dailymed_section_domain(heading)[0], expected)
        for heading in ("7.1 Effects of Other Drugs", "12.1 Mechanism of Action", "12.3 Pharmacokinetics"):
            with self.subTest(structured_heading=heading):
                self.assertIsNone(_classify_dailymed_section_domain(heading)[0])

    def test_spl_provenance_is_preserved(self):
        items = _build_dailymed_clinical_domain_evidence({
            "selected_setid": "set-123",
            "label_metadata": {"spl_version": "9", "effective_date": "20260909", "document_id": "doc-456"},
            "sections": [{"title": "5.1 Serious Infections", "text": "Serious infections have been reported."}],
        })
        self.assertEqual(len(items), 1)
        item = items[0].to_dict()
        self.assertEqual(item["source"], "DailyMed")
        self.assertEqual(item["evidence_type"], "regulatory_label")
        self.assertEqual(item["evidence"]["domain"], "warnings_and_precautions")
        self.assertEqual(item["evidence"]["set_id"], "set-123")
        self.assertEqual(item["evidence"]["spl_version"], "9")

    def test_unrecognized_heading_is_not_guessed(self):
        items = _build_dailymed_clinical_domain_evidence({
            "sections": [{"title": "Unassigned section", "text": "A warning is mentioned here."}],
        })
        self.assertEqual(items, [])

    def test_existing_evidence_is_not_replaced(self):
        record = DrugRecord()
        existing = {"value": "Existing PK evidence", "unit": None, "source": "PubChem",
                    "source_priority": 2, "evidence_type": "curated",
                    "evidence": {"domain": "pharmacokinetics"}}
        record.evidence["clinical_domain_records"] = [existing]
        added = _store_dailymed_clinical_domain_evidence(record, {
            "sections": [{"title": "4 CONTRAINDICATIONS", "text": "Contraindicated in hypersensitivity."}],
        })
        self.assertEqual(added, 1)
        self.assertEqual(record.evidence["clinical_domain_records"][0], existing)
        self.assertEqual(len(record.evidence["clinical_domain_records"]), 2)

    def test_central_report_includes_all_added_domains(self):
        record = DrugRecord()
        _store_dailymed_clinical_domain_evidence(record, {
            "selected_setid": "set-123",
            "label_metadata": {"spl_version": "9"},
            "sections": [
                {"title": "4 CONTRAINDICATIONS", "text": "Do not use in hypersensitivity."},
                {"title": "6 ADVERSE REACTIONS", "text": "Nausea was reported."},
                {"title": "8.4 Pediatric Use", "text": "Pediatric safety information."},
            ],
        })
        report = build_evidence_report(record)
        self.assertEqual(report["evidence"]["total_records"], 3)
        domains = report["evidence"]["by_domain"]
        self.assertEqual(domains["contraindications"], 1)
        self.assertEqual(domains["adverse_reactions"], 1)
        self.assertEqual(domains["special_populations"], 1)
        facts = report["normalized_facts"]["facts"]
        self.assertEqual(len(facts), 3)
        self.assertTrue(all(x["normalization_status"] == "unclassified_review_required" for x in facts))
        self.assertIsNone(report["confidence"]["score"])


if __name__ == "__main__":
    unittest.main()
'''


def run_tests(args, label):
    print("\n" + "=" * 72 + "\n" + label + "\n" + "=" * 72, flush=True)
    return subprocess.run([sys.executable, "-m", "unittest", *args], cwd=str(ROOT)).returncode == 0


def main():
    if not AGG.is_file() or not (ROOT / "engine" / "evidence_engine.py").is_file():
        raise SystemExit("ERROR: run this script from the medicine_ai project root.")
    if BACKUP.exists() or TEST.exists():
        raise SystemExit("ERROR: backup or integration test already exists; inspect before retrying.")
    original = AGG.read_text(encoding="utf-8")
    if "_build_dailymed_clinical_domain_evidence" in original:
        raise SystemExit("ERROR: cross-domain bridge already exists.")
    if "from database.drug_record import DrugRecord" not in original or ANCHOR not in original:
        raise SystemExit("ERROR: expected source anchor not found; no changes made.")

    shutil.copy2(AGG, BACKUP)
    try:
        updated = original.replace(
            "from database.drug_record import DrugRecord",
            "from database.drug_record import DrugRecord\nimport re",
            1,
        )
        marker = "def _populate_dailymed(\n"
        if marker not in updated:
            raise RuntimeError("DailyMed mapper insertion point not found.")
        updated = updated.replace(marker, HELPER + "\n" + marker, 1)
        if ANCHOR not in updated:
            raise RuntimeError("DailyMed section-map anchor changed during patch.")
        updated = updated.replace(ANCHOR, ANCHOR + "\n    _store_dailymed_clinical_domain_evidence(record, sections_result)\n", 1)
        AGG.write_text(updated, encoding="utf-8")
        TEST.write_text(TESTS, encoding="utf-8")

        if not run_tests(["engine.test_cross_domain_evidence_integration"], "FOCUSED CROSS-DOMAIN TESTS"):
            raise RuntimeError("Focused tests failed.")
        if not run_tests(["discover", "-s", ".", "-p", "test*.py"], "FULL UNITTEST DISCOVERY"):
            raise RuntimeError("Full unittest discovery failed.")

        print("\nCROSS-DOMAIN EVIDENCE INTEGRATION: PASS")
        print("Updated: engine/aggregator.py")
        print("Added: engine/test_cross_domain_evidence_integration.py")
        print("Backup retained:", BACKUP.name)
        print("Clinical section text remains narrative evidence; no clinical conclusions inferred.")
    except Exception as exc:
        print("\nFAILED:", exc)
        shutil.copy2(BACKUP, AGG)
        if TEST.exists():
            TEST.unlink()
        print("ROLLBACK COMPLETE: aggregator.py restored; added test removed.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
