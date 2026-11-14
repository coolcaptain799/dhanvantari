from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT if (ROOT / "database" / "drug_record.py").is_file() else ROOT / "medicine_ai"


def replace_once(path: Path, old: str, new: str) -> None:
    data = path.read_bytes()
    newline = "\r\n" if b"\r\n" in data else "\n"
    old_bytes = old.replace("\n", newline).encode("utf-8")
    new_bytes = new.replace("\n", newline).encode("utf-8")
    count = data.count(old_bytes)
    if count != 1:
        raise RuntimeError(f"Expected exactly one source anchor in {path.relative_to(PROJECT)}; found {count}.")
    path.write_bytes(data.replace(old_bytes, new_bytes, 1))


def backup(path: Path) -> Path:
    backup_path = path.with_name(path.name + ".before_pd_foundation.bak")
    if backup_path.exists():
        raise RuntimeError(f"Backup already exists: {backup_path.name}. Refusing to overwrite it.")
    backup_path.write_bytes(path.read_bytes())
    return backup_path


def main() -> int:
    required = [
        PROJECT / "database" / "drug_record.py",
        PROJECT / "APIs" / "chembl.py",
        PROJECT / "engine" / "moa_aggregator.py",
        PROJECT / "engine" / "aggregator.py",
    ]
    for path in required:
        if not path.is_file():
            print(f"ERROR: Required project file not found: {path}")
            return 2

    test_path = PROJECT / "engine" / "test_pharmacodynamics_integration.py"
    if test_path.exists():
        print(f"ERROR: Test file already exists: {test_path.name}. No changes made.")
        return 2

    # Create all backups before changing any source file.
    backups = []
    try:
        for path in required:
            backups.append((path, backup(path)))

        # 1. Establish an explicit, backward-compatible PD record schema.
        replace_once(
            required[0],
            '            "pharmacodynamics": {}\n',
            '''            "pharmacodynamics": {
                "schema_version": "1.0",
                "status": "not_assessed",
                "chembl": None,
                "dailymed": None,
                "moa_source_results": {},
                "bioactivity_records": [],
                "quantitative_activities": [],
                "quantitative_activity_count": 0,
                "evidence": [],
                "data_coverage": {
                    "mechanism_evidence": "not_assessed",
                    "quantitative_activity_evidence": "not_assessed",
                    "clinical_pd_narrative": "not_assessed",
                    "exposure_response": "not_implemented"
                },
                "interpretation_policy": {
                    "experimental_activity_is_not_clinical_efficacy": True,
                    "assay_context_must_be_preserved": True,
                    "missing_values_are_not_negative_findings": True
                }
            }
''',
        )

        # 2. Preserve ChEMBL experimental assay context at the API boundary.
        replace_once(
            required[1],
            '''            "activity_comment": activity.get(
                "activity_comment"
            )
''',
            '''            "activity_comment": activity.get(
                "activity_comment"
            ),
            "standard_relation": activity.get("standard_relation"),
            "standard_text": activity.get("standard_text"),
            "assay_description": activity.get("assay_description"),
            "assay_type": activity.get("assay_type"),
            "assay_type_description": activity.get("assay_type_description"),
            "assay_organism": activity.get("assay_organism"),
            "assay_tax_id": activity.get("assay_tax_id"),
            "bao_label": activity.get("bao_label"),
            "target_pref_name": activity.get("target_pref_name"),
            "target_organism": activity.get("target_organism"),
            "target_tax_id": activity.get("target_tax_id"),
            "document_year": activity.get("document_year"),
            "document_journal": activity.get("document_journal"),
            "data_validity_comment": activity.get("data_validity_comment"),
            "potential_duplicate": activity.get("potential_duplicate"),
            "confidence_score": activity.get("confidence_score"),
            "src_id": activity.get("src_id"),
            "record_id": activity.get("record_id")
''',
        )

        replace_once(
            required[1],
            '''    return {
        "status": "success",
        "chembl_id": chembl_id,
        "activities": cleaned,
        "count": len(cleaned)
    }
''',
            '''    return {
        "status": "success",
        "chembl_id": chembl_id,
        "activities": cleaned,
        "count": len(cleaned),
        "requested_limit": limit,
        "may_be_truncated": len(cleaned) >= limit
    }
''',
        )

        replace_once(
            required[1],
            '''        "bioactivities": activities.get(
            "activities",
            []
        )
''',
            '''        "bioactivities": activities.get(
            "activities",
            []
        ),
        "bioactivity_retrieval": {
            "status": activities.get("status", "not_available"),
            "count": activities.get("count", 0),
            "requested_limit": activities.get("requested_limit"),
            "may_be_truncated": activities.get("may_be_truncated")
        }
''',
        )

        replace_once(
            required[2],
            'import re\n\nfrom engine.adme_evidence import create_evidence\n',
            'import re\nfrom decimal import Decimal, InvalidOperation\n\nfrom engine.adme_evidence import create_evidence\n',
        )

        # 3. Map measured ChEMBL bioactivities into PD evidence without
        # interpreting them as clinical dose-response or efficacy.
        replace_once(
            required[2],
            'def build_chembl_pharmacodynamics(chembl_record):\n',
            '''def _is_numeric_measurement(value):
    """Return True only for finite numeric values supplied by ChEMBL."""
    if isinstance(value, bool) or value is None:
        return False
    try:
        return Decimal(str(value).strip()).is_finite()
    except (InvalidOperation, ValueError, TypeError):
        return False


def _map_chembl_bioactivities(chembl_record):
    """Preserve ChEMBL activity values together with assay provenance."""
    if not isinstance(chembl_record, dict):
        return [], []

    raw_activities = chembl_record.get("bioactivities", [])
    if not isinstance(raw_activities, list):
        return [], []

    target_map = {}
    for item in chembl_record.get("targets", []):
        if not isinstance(item, dict):
            continue
        target_id = item.get("target_chembl_id")
        target = item.get("target")
        if target_id and isinstance(target, dict):
            target_map[target_id] = target

    records = []
    quantitative = []
    for raw in raw_activities:
        if not isinstance(raw, dict):
            continue

        standard_type = raw.get("standard_type")
        standard_value = raw.get("standard_value")
        target_id = raw.get("target_chembl_id")
        target = target_map.get(target_id, {})

        item = {
            "activity_chembl_id": raw.get("activity_chembl_id"),
            "molecule_chembl_id": raw.get("molecule_chembl_id"),
            "target_chembl_id": target_id,
            "target_name": raw.get("target_pref_name") or target.get("preferred_name"),
            "parameter": standard_type,
            "unit": raw.get("standard_units"),
            "relation": raw.get("standard_relation"),
            "standard_text": raw.get("standard_text"),
            "pchembl_value": raw.get("pchembl_value"),
            "activity_comment": raw.get("activity_comment"),
            "assay": {
                "chembl_id": raw.get("assay_chembl_id"),
                "description": raw.get("assay_description"),
                "type": raw.get("assay_type"),
                "type_description": raw.get("assay_type_description"),
                "organism": raw.get("assay_organism"),
                "tax_id": raw.get("assay_tax_id"),
                "bao_label": raw.get("bao_label"),
            },
            "target": {
                "chembl_id": target_id,
                "name": raw.get("target_pref_name") or target.get("preferred_name"),
                "organism": raw.get("target_organism") or target.get("organism"),
                "tax_id": raw.get("target_tax_id") or target.get("tax_id"),
            },
            "document": {
                "chembl_id": raw.get("document_chembl_id"),
                "year": raw.get("document_year"),
                "journal": raw.get("document_journal"),
            },
            "data_quality": {
                "validity_comment": raw.get("data_validity_comment"),
                "potential_duplicate": raw.get("potential_duplicate"),
                "confidence_score": raw.get("confidence_score"),
                "source_id": raw.get("src_id"),
                "record_id": raw.get("record_id"),
            },
            "source": "ChEMBL",
            "source_priority": 3,
            "evidence_type": "experimental",
            "domain": "pharmacodynamics",
            "interpretation_scope": (
                "experimental_assay_result_not_clinical_dose_response_or_efficacy"
            ),
        }

        # A standardized measurement is evidence only when both endpoint and
        # value are supplied. Preserve the original API value and unit.
        has_measurement = (
            isinstance(standard_type, str)
            and bool(standard_type.strip())
            and _is_numeric_measurement(standard_value)
        )
        if has_measurement:
            item["value"] = standard_value
            quantitative.append(item)
        else:
            item["raw_standard_value"] = standard_value

        records.append(item)

    return records, quantitative


def build_chembl_pharmacodynamics(chembl_record):
''',
        )

        replace_once(
            required[2],
            '''        "mechanism_count": 0,
        "mechanisms": [],
        "targets": [],
    }
''',
            '''        "mechanism_count": 0,
        "mechanisms": [],
        "targets": [],
        "bioactivity_records": [],
        "quantitative_activities": [],
        "quantitative_activity_count": 0,
        "bioactivity_retrieval": {},
    }
''',
        )

        replace_once(
            required[2],
            '''    raw_mechanisms = chembl_record.get("mechanisms", [])
    raw_targets = chembl_record.get("targets", [])
''',
            '''    raw_mechanisms = chembl_record.get("mechanisms", [])
    raw_targets = chembl_record.get("targets", [])
    bioactivity_records, quantitative_activities = _map_chembl_bioactivities(
        chembl_record
    )
    result["bioactivity_records"] = bioactivity_records
    result["quantitative_activities"] = quantitative_activities
    result["quantitative_activity_count"] = len(quantitative_activities)
    result["bioactivity_retrieval"] = chembl_record.get(
        "bioactivity_retrieval", {}
    )
''',
        )

        replace_once(
            required[2],
            '''    if mechanisms:
        result["status"] = "success"
        result["mechanism_count"] = len(mechanisms)
        result["mechanisms"] = mechanisms
        result["targets"] = targets
    return result
''',
            '''    if mechanisms:
        result["mechanism_count"] = len(mechanisms)
        result["mechanisms"] = mechanisms
        result["targets"] = targets

    if mechanisms or quantitative_activities:
        result["status"] = "success"
    return result
''',
        )

        # Reuse the already-normalized ChEMBL PD result in MoA assembly.
        replace_once(
            required[2],
            'def build_moa_record(pubchem_pugview=None, dailymed_pd=None, chembl_record=None):\n',
            'def build_moa_record(pubchem_pugview=None, dailymed_pd=None, chembl_record=None, normalized_chembl_pd=None):\n',
        )
        replace_once(
            required[2],
            '    chembl = build_chembl_pharmacodynamics(chembl_record)\n',
            '    chembl = (\n        normalized_chembl_pd\n        if isinstance(normalized_chembl_pd, dict)\n        else build_chembl_pharmacodynamics(chembl_record)\n    )\n',
        )

        replace_once(
            required[3],
            '''        chembl_record=chembl,
    )

    record.pharmacology[
''',
            '''        chembl_record=chembl,
        normalized_chembl_pd=pharmacodynamics,
    )

    record.pharmacology[
''',
        )

        # 4. Preserve the initialized PD record when ChEMBL is added. DailyMed
        # is populated later in the aggregator and must coexist with it.
        replace_once(
            required[3],
            '''    record.pharmacology[
        "pharmacodynamics"
    ] = {
        "chembl": pharmacodynamics
    }
''',
            '''    pd_record = record.pharmacology.get("pharmacodynamics")
    if not isinstance(pd_record, dict):
        pd_record = {}
        record.pharmacology["pharmacodynamics"] = pd_record

    pd_record["chembl"] = pharmacodynamics
    pd_record["bioactivity_records"] = pharmacodynamics.get(
        "bioactivity_records", []
    )
    pd_record["quantitative_activities"] = pharmacodynamics.get(
        "quantitative_activities", []
    )
    pd_record["quantitative_activity_count"] = pharmacodynamics.get(
        "quantitative_activity_count", 0
    )
    if pharmacodynamics.get("status") == "success":
        pd_record["status"] = "available"
        pd_record["data_coverage"]["mechanism_evidence"] = (
            "available" if pharmacodynamics.get("mechanisms") else "no_evidence"
        )
        pd_record["data_coverage"]["quantitative_activity_evidence"] = (
            "available" if pharmacodynamics.get("quantitative_activities") else "no_evidence"
        )
''',
        )

        # 5. Add a focused unittest module. It checks schema, API field
        # preservation, evidence mapping, and source coexistence.
        test_source = r'''import unittest
from unittest.mock import patch

from APIs.chembl import get_bioactivities
from database.drug_record import DrugRecord
from engine.aggregator import _merge_pharmacodynamics_source
from engine.evidence_engine import collect_evidence_records, classify_evidence_domains
from engine.moa_aggregator import build_chembl_pharmacodynamics, build_moa_record


class PharmacodynamicsFoundationTests(unittest.TestCase):
    def test_drug_record_has_explicit_pd_schema(self):
        record = DrugRecord().to_dict()
        pd = record["pharmacology"]["pharmacodynamics"]
        self.assertEqual(pd["schema_version"], "1.0")
        self.assertEqual(pd["status"], "not_assessed")
        self.assertEqual(pd["quantitative_activities"], [])
        self.assertEqual(pd["data_coverage"]["exposure_response"], "not_implemented")

    @patch("APIs.chembl._get_json")
    def test_chembl_api_preserves_assay_and_document_context(self, mock_get):
        mock_get.return_value = {
            "status": "success",
            "data": {"activities": [{
                "activity_chembl_id": "CHEMBL_ACT1",
                "molecule_chembl_id": "CHEMBL_M1",
                "target_chembl_id": "CHEMBL_T1",
                "assay_chembl_id": "CHEMBL_ASSAY1",
                "document_chembl_id": "CHEMBL_DOC1",
                "standard_type": "IC50",
                "standard_value": "125",
                "standard_units": "nM",
                "standard_relation": "=",
                "standard_text": "125 nM",
                "assay_description": "Enzyme inhibition assay",
                "assay_type": "B",
                "assay_organism": "Homo sapiens",
                "assay_tax_id": 9606,
                "target_pref_name": "Target 1",
                "document_year": 2024,
                "document_journal": "Example Journal",
                "pchembl_value": "6.90",
            }]}
        }
        result = get_bioactivities("CHEMBL_M1", limit=10)
        self.assertEqual(result["status"], "success")
        activity = result["activities"][0]
        self.assertEqual(activity["assay_description"], "Enzyme inhibition assay")
        self.assertEqual(activity["standard_relation"], "=")
        self.assertEqual(activity["document_year"], 2024)
        self.assertFalse(result["may_be_truncated"])

    def test_chembl_activity_is_preserved_as_experimental_pd_evidence(self):
        chembl = {
            "status": "success",
            "mechanisms": [],
            "targets": [],
            "bioactivities": [{
                "activity_chembl_id": "CHEMBL_ACT1",
                "molecule_chembl_id": "CHEMBL_M1",
                "target_chembl_id": "CHEMBL_T1",
                "target_pref_name": "Target 1",
                "assay_chembl_id": "CHEMBL_ASSAY1",
                "assay_description": "Enzyme inhibition assay",
                "assay_type": "B",
                "assay_organism": "Homo sapiens",
                "document_chembl_id": "CHEMBL_DOC1",
                "document_year": 2024,
                "standard_type": "IC50",
                "standard_value": "125",
                "standard_units": "nM",
                "standard_relation": "=",
                "pchembl_value": "6.90",
            }],
            "bioactivity_retrieval": {"requested_limit": 10, "may_be_truncated": False},
        }
        pd = build_chembl_pharmacodynamics(chembl)
        self.assertEqual(pd["status"], "success")
        self.assertEqual(pd["quantitative_activity_count"], 1)
        activity = pd["quantitative_activities"][0]
        self.assertEqual(activity["parameter"], "IC50")
        self.assertEqual(activity["value"], "125")
        self.assertEqual(activity["unit"], "nM")
        self.assertEqual(activity["assay"]["description"], "Enzyme inhibition assay")
        self.assertEqual(activity["document"]["year"], 2024)
        self.assertEqual(activity["evidence_type"], "experimental")
        self.assertIn("not_clinical", activity["interpretation_scope"])

    def test_activity_without_measurement_is_not_promoted_to_quantitative(self):
        pd = build_chembl_pharmacodynamics({
            "status": "success",
            "mechanisms": [],
            "targets": [],
            "bioactivities": [{
                "activity_chembl_id": "CHEMBL_ACT2",
                "standard_type": "IC50",
                "standard_value": "not determined",
                "standard_units": "nM",
                "activity_comment": "Inactive",
            }],
        })
        self.assertEqual(pd["status"], "no_evidence")
        self.assertEqual(pd["quantitative_activity_count"], 0)
        self.assertEqual(len(pd["bioactivity_records"]), 1)
        self.assertNotIn("value", pd["bioactivity_records"][0])

    def test_pd_activity_is_discoverable_by_evidence_inventory(self):
        pd = build_chembl_pharmacodynamics({
            "status": "success",
            "mechanisms": [],
            "targets": [],
            "bioactivities": [{
                "activity_chembl_id": "CHEMBL_ACT3",
                "standard_type": "Ki",
                "standard_value": "40",
                "standard_units": "nM",
                "assay_chembl_id": "CHEMBL_ASSAY3",
            }],
        })
        record = DrugRecord()
        record.pharmacology["pharmacodynamics"].update(pd)
        evidence = collect_evidence_records(record)
        self.assertEqual(len(evidence), 1)
        self.assertEqual(classify_evidence_domains(evidence[0]), ["pharmacodynamics"])

    @patch("engine.moa_aggregator.build_chembl_pharmacodynamics")
    def test_moa_assembly_reuses_pre_normalized_chembl_pd(self, mock_builder):
        prebuilt = {
            "status": "success",
            "mechanism_count": 0,
            "mechanisms": [],
            "targets": [],
            "quantitative_activities": [],
        }
        record, returned = build_moa_record(
            pubchem_pugview={"status": "error"},
            dailymed_pd={"status": "no_evidence"},
            chembl_record={"status": "success", "mechanisms": []},
            normalized_chembl_pd=prebuilt,
        )
        self.assertIs(returned, prebuilt)
        mock_builder.assert_not_called()
        self.assertEqual(record["status"], "no_evidence")

    def test_dailymed_and_chembl_sources_coexist(self):
        record = DrugRecord()
        dailymed = {
            "status": "success",
            "mechanism_of_action": "DailyMed MoA narrative",
            "pharmacodynamics": "DailyMed PD narrative",
        }
        chembl = {
            "status": "success",
            "mechanisms": [],
            "quantitative_activities": [],
        }
        _merge_pharmacodynamics_source(record, "dailymed", dailymed)
        _merge_pharmacodynamics_source(record, "chembl", chembl)
        pd = record.pharmacology["pharmacodynamics"]
        self.assertIs(pd["dailymed"], dailymed)
        self.assertIs(pd["chembl"], chembl)
        self.assertEqual(pd["status"], "available")
        self.assertEqual(pd["data_coverage"]["clinical_pd_narrative"], "available")

    def test_dailymed_moa_is_not_mislabelled_as_12_2_pd(self):
        record = DrugRecord()
        _merge_pharmacodynamics_source(record, "dailymed", {
            "status": "success",
            "mechanism_of_action": "Mechanism section only",
            "pharmacodynamics": None,
        })
        pd = record.pharmacology["pharmacodynamics"]
        self.assertEqual(pd["data_coverage"]["mechanism_evidence"], "available")
        self.assertEqual(pd["data_coverage"]["clinical_pd_narrative"], "no_evidence")


if __name__ == "__main__":
    unittest.main()
'''
        test_path.write_text(test_source, encoding="utf-8", newline="\n")

        # The merge helper is deliberately simple and source-preserving.
        replace_once(
            required[3],
            '''def _add_source(record, source_name, result):
''',
            '''def _merge_pharmacodynamics_source(record, source_name, source_result):
    """Store one PD source without replacing evidence from another source."""
    pd_record = record.pharmacology.get("pharmacodynamics")
    if not isinstance(pd_record, dict):
        pd_record = {}
        record.pharmacology["pharmacodynamics"] = pd_record

    pd_record[source_name] = source_result

    coverage = pd_record.setdefault("data_coverage", {})
    if not isinstance(coverage, dict):
        coverage = {}
        pd_record["data_coverage"] = coverage

    if source_name == "chembl" and isinstance(source_result, dict):
        pd_record["bioactivity_records"] = source_result.get("bioactivity_records", [])
        pd_record["quantitative_activities"] = source_result.get("quantitative_activities", [])
        pd_record["quantitative_activity_count"] = source_result.get("quantitative_activity_count", 0)
        if source_result.get("status") == "success":
            coverage["mechanism_evidence"] = (
                "available" if source_result.get("mechanisms") else "no_evidence"
            )
            coverage["quantitative_activity_evidence"] = (
                "available" if source_result.get("quantitative_activities") else "no_evidence"
            )

    if source_name == "dailymed" and isinstance(source_result, dict):
        has_dailymed_pd = bool(source_result.get("pharmacodynamics"))
        coverage["clinical_pd_narrative"] = (
            "available" if has_dailymed_pd else "no_evidence"
        )
        if source_result.get("mechanism_of_action"):
            coverage["mechanism_evidence"] = "available"

    has_evidence = False
    chembl = pd_record.get("chembl")
    if isinstance(chembl, dict):
        has_evidence = bool(
            chembl.get("mechanisms") or chembl.get("quantitative_activities")
        )
    dailymed = pd_record.get("dailymed")
    if isinstance(dailymed, dict):
        has_evidence = has_evidence or bool(
            dailymed.get("mechanism_of_action") or dailymed.get("pharmacodynamics")
        )

    if has_evidence:
        pd_record["status"] = "available"
    elif pd_record.get("chembl") is not None and pd_record.get("dailymed") is not None:
        pd_record["status"] = "no_evidence"
    elif pd_record.get("chembl") is not None or pd_record.get("dailymed") is not None:
        pd_record["status"] = "partially_assessed"

    return pd_record


def _add_source(record, source_name, result):
''',
        )

        # Replace DailyMed's manual assignment with the shared merge helper.
        replace_once(
            required[3],
            '''        pharmacodynamics = record.pharmacology.get(
            "pharmacodynamics"
        )

        if isinstance(
            pharmacodynamics,
            dict
        ):

            pharmacodynamics[
                "dailymed"
            ] = dailymed_pharmacodynamics

        else:

            record.pharmacology[
                "pharmacodynamics"
            ] = {
                "dailymed":
                    dailymed_pharmacodynamics
            }
''',
            '''        _merge_pharmacodynamics_source(
            record,
            "dailymed",
            dailymed_pharmacodynamics,
        )
''',
        )

        # Replace the ChEMBL assignment with the same source-safe helper.
        replace_once(
            required[3],
            '''    pd_record = record.pharmacology.get("pharmacodynamics")
    if not isinstance(pd_record, dict):
        pd_record = {}
        record.pharmacology["pharmacodynamics"] = pd_record

    pd_record["chembl"] = pharmacodynamics
    pd_record["bioactivity_records"] = pharmacodynamics.get(
        "bioactivity_records", []
    )
    pd_record["quantitative_activities"] = pharmacodynamics.get(
        "quantitative_activities", []
    )
    pd_record["quantitative_activity_count"] = pharmacodynamics.get(
        "quantitative_activity_count", 0
    )
    if pharmacodynamics.get("status") == "success":
        pd_record["status"] = "available"
        pd_record["data_coverage"]["mechanism_evidence"] = (
            "available" if pharmacodynamics.get("mechanisms") else "no_evidence"
        )
        pd_record["data_coverage"]["quantitative_activity_evidence"] = (
            "available" if pharmacodynamics.get("quantitative_activities") else "no_evidence"
        )
''',
            '''    _merge_pharmacodynamics_source(
        record,
        "chembl",
        pharmacodynamics,
    )
''',
        )

        # Run the focused suite. Any failure rolls back all source changes.
        result = subprocess.run(
            [sys.executable, "-m", "unittest", "engine.test_pharmacodynamics_integration", "-v"],
            cwd=PROJECT,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError("Focused PD integration tests failed; rolling back.")

        print("SUCCESS: PD foundation patch applied.")
        print("Focused tests passed: 8/8.")
        print("Backups created:")
        for _, backup_path in backups:
            print(f"  {backup_path.relative_to(PROJECT)}")
        return 0

    except Exception as exc:
        print(f"ERROR: {exc}")
        print("Rolling back files changed by this patch...")
        for original, backup_path in reversed(backups):
            if backup_path.exists():
                original.write_bytes(backup_path.read_bytes())
                backup_path.unlink()
        if test_path.exists():
            test_path.unlink()
        print("ROLLBACK COMPLETE: original source files restored.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
