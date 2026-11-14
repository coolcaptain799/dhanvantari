from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT if (ROOT / "engine" / "moa_aggregator.py").is_file() else ROOT / "medicine_ai"

SOURCE = PROJECT / "engine" / "moa_aggregator.py"
TEST = PROJECT / "engine" / "test_pd_mechanism_metadata.py"
BACKUP = SOURCE.with_name(SOURCE.name + ".before_pd_mechanism_metadata.bak")

OLD_MECHANISM = '''        mechanisms.append({
            "mechanism_of_action": raw.get("mechanism_of_action"),
            "action_type": raw.get("action_type"),
            "molecule_chembl_id": raw.get("molecule_chembl_id"),
            "target": target,
            "source": "ChEMBL",
            "source_priority": 3,
            "evidence_type": "curated",
            "interpretation_scope": "target_action_record_not_clinical_mechanism_confirmation",
        })'''

NEW_MECHANISM = '''        mechanisms.append({
            "mechanism_of_action": raw.get("mechanism_of_action"),
            "action_type": raw.get("action_type"),
            "molecule_chembl_id": raw.get("molecule_chembl_id"),
            "direct_interaction": raw.get("direct_interaction"),
            "molecular_mechanism": raw.get("molecular_mechanism"),
            "disease_efficacy": raw.get("disease_efficacy"),
            "mechanism_comment": raw.get("mechanism_comment"),
            "selectivity_comment": raw.get("selectivity_comment"),
            "binding_site_comment": raw.get("binding_site_comment"),
            "mechanism_refs": raw.get("mechanism_refs", []),
            "target": target,
            "source": "ChEMBL",
            "source_priority": 3,
            "evidence_type": "curated",
            "interpretation_scope": "target_action_record_not_clinical_mechanism_confirmation",
        })'''

OLD_EVIDENCE = '''                "target_type": target.get("target_type"),
                "interpretation_scope": "target_action_record_not_clinical_mechanism_confirmation",
            },'''

NEW_EVIDENCE = '''                "target_type": target.get("target_type"),
                "direct_interaction": item.get("direct_interaction"),
                "molecular_mechanism": item.get("molecular_mechanism"),
                "disease_efficacy": item.get("disease_efficacy"),
                "mechanism_comment": item.get("mechanism_comment"),
                "selectivity_comment": item.get("selectivity_comment"),
                "binding_site_comment": item.get("binding_site_comment"),
                "mechanism_refs": item.get("mechanism_refs", []),
                "interpretation_scope": "target_action_record_not_clinical_mechanism_confirmation",
            },'''

TEST_SOURCE = r'''import unittest

from database.drug_record import DrugRecord
from engine.evidence_engine import collect_evidence_records, classify_evidence_domains
from engine.moa_aggregator import (
    _get_metadata,
    build_chembl_pharmacodynamics,
    build_moa_record,
)


class ChEMBLMechanismMetadataTests(unittest.TestCase):
    def setUp(self):
        self.raw = {
            "status": "success",
            "mechanisms": [{
                "molecule_chembl_id": "CHEMBL_M1",
                "target_chembl_id": "CHEMBL_T1",
                "action_type": "INHIBITOR",
                "mechanism_of_action": "Inhibits target 1",
                "direct_interaction": 1,
                "molecular_mechanism": "Competitive inhibition",
                "disease_efficacy": "Established in the source record",
                "mechanism_comment": "Source mechanism comment",
                "selectivity_comment": "Selective for target 1",
                "binding_site_comment": "Orthosteric binding site",
                "mechanism_refs": [{"ref_type": "PMID", "ref_id": "123456"}],
            }],
            "targets": [{
                "target_chembl_id": "CHEMBL_T1",
                "target": {
                    "status": "success",
                    "preferred_name": "Target 1",
                    "target_type": "SINGLE PROTEIN",
                    "organism": "Homo sapiens",
                    "tax_id": 9606,
                },
            }],
            "bioactivities": [],
            "bioactivity_retrieval": {"status": "success", "count": 0},
        }

    def test_normalized_pd_preserves_all_mechanism_metadata(self):
        pd = build_chembl_pharmacodynamics(self.raw)
        mechanism = pd["mechanisms"][0]
        for key in (
            "direct_interaction", "molecular_mechanism", "disease_efficacy",
            "mechanism_comment", "selectivity_comment",
            "binding_site_comment", "mechanism_refs",
        ):
            self.assertEqual(mechanism[key], self.raw["mechanisms"][0][key])

    def test_moa_evidence_preserves_mechanism_metadata(self):
        pd = build_chembl_pharmacodynamics(self.raw)
        moa, _ = build_moa_record(
            pubchem_pugview={"status": "error"},
            dailymed_pd={"status": "no_evidence"},
            normalized_chembl_pd=pd,
        )
        chembl_evidence = moa["target_mechanism_evidence"]
        self.assertEqual(len(chembl_evidence), 1)
        metadata = _get_metadata(chembl_evidence[0])
        self.assertEqual(metadata["selectivity_comment"], "Selective for target 1")
        self.assertEqual(metadata["binding_site_comment"], "Orthosteric binding site")
        self.assertEqual(
            metadata["mechanism_refs"],
            [{"ref_type": "PMID", "ref_id": "123456"}],
        )

    def test_record_evidence_inventory_retains_chembl_mechanism_provenance(self):
        pd = build_chembl_pharmacodynamics(self.raw)
        moa, _ = build_moa_record(
            pubchem_pugview={"status": "error"},
            dailymed_pd={"status": "no_evidence"},
            normalized_chembl_pd=pd,
        )
        record = DrugRecord()
        record.pharmacology["pharmacodynamics"]["chembl"] = pd
        record.pharmacology["mechanism_of_action"] = moa
        evidence = collect_evidence_records(record)
        chembl_items = [item for item in evidence if getattr(item, "source", None) == "ChEMBL"
                        or (isinstance(item, dict) and item.get("source") == "ChEMBL")]
        self.assertTrue(chembl_items)
        self.assertTrue(any(
            "mechanism_refs" in _get_metadata(item) for item in chembl_items
        ))
        self.assertTrue(any(
            "pharmacodynamics" in classify_evidence_domains(item)
            or "mechanism_of_action" in classify_evidence_domains(item)
            for item in chembl_items
        ))


if __name__ == "__main__":
    unittest.main()
'''

def replace_exact(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one matching code block, found {count}.")
    return text.replace(old, new, 1)


def main() -> int:
    if not SOURCE.is_file():
        print(f"ERROR: Cannot find {SOURCE}")
        return 2
    if TEST.exists():
        print(f"ERROR: Test already exists: {TEST.name}. No files changed.")
        return 2
    if BACKUP.exists():
        print(f"ERROR: Backup already exists: {BACKUP.name}. No files changed.")
        return 2

    original = SOURCE.read_text(encoding="utf-8")
    updated = replace_exact(original, OLD_MECHANISM, NEW_MECHANISM, "PD mechanism mapping")
    updated = replace_exact(updated, OLD_EVIDENCE, NEW_EVIDENCE, "MoA evidence metadata")

    # Syntax-check the proposed source before writing anything.
    compile(updated, str(SOURCE), "exec")
    compile(TEST_SOURCE, str(TEST), "exec")

    # Keep a byte-for-byte rollback copy before applying the change.
    BACKUP.write_bytes(SOURCE.read_bytes())
    try:
        SOURCE.write_text(updated, encoding="utf-8", newline="")
        TEST.write_text(TEST_SOURCE, encoding="utf-8", newline="\n")
    except Exception:
        SOURCE.write_bytes(BACKUP.read_bytes())
        if TEST.exists():
            TEST.unlink()
        raise

    print("SUCCESS: ChEMBL PD mechanism metadata patch applied.")
    print(f"Backup: {BACKUP.relative_to(PROJECT)}")
    print(f"Test added: {TEST.relative_to(PROJECT)}")
    print("Next command:")
    print(".venv_verify\\Scripts\\python.exe -m unittest engine.test_pd_mechanism_metadata -v")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
