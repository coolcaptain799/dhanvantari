from pathlib import Path
import hashlib, json, re, shutil, sys

ROOT = Path.cwd()
PLAN = ROOT / 'three_layers_plan.json'
AGG = ROOT / 'engine/aggregator.py'
TEST = ROOT / 'engine/test_three_layer_completion.py'
BACKUP = ROOT / 'engine/aggregator.py.before_three_layers.bak'

if not PLAN.is_file() or not AGG.is_file():
    print('APPLY FAILED: run prepare_three_layers.py first from the project root.')
    sys.exit(2)
plan = json.loads(PLAN.read_text(encoding='utf-8'))
for rel, expected in plan['targets'].items():
    p = ROOT / rel
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
        print('APPLY FAILED: source changed after preparation:', rel)
        print('Re-run prepare_three_layers.py and inspect the new plan first.')
        sys.exit(3)

source = AGG.read_text(encoding='utf-8')
if not re.search(r'^import re\s*$', source, flags=re.MULTILINE):
    source = 'import re\n' + source
old = '''        if title and text:\n\n            section_map[\n                title.strip().lower()\n            ] = text\n'''
new = '''        if title and text:\n\n            # Preserve the source heading verbatim (lower-cased), and also\n            # add a normalized alias for numbered FDA SPL headings such as\n            # "8.4 Pediatric Use" or "5 WARNINGS AND PRECAUTIONS".\n            original_heading = title.strip().lower()\n            section_map[original_heading] = text\n\n            normalized_heading = re.sub(\n                r"^\\s*\\d+(?:\\.\\d+)*\\s*",\n                "",\n                original_heading,\n            ).strip()\n            normalized_heading = re.sub(r"\\s+", " ", normalized_heading)\n            if normalized_heading:\n                section_map.setdefault(normalized_heading, text)\n\n            # FDA SPL commonly combines these topics under one heading.\n            # Keep the full original section text; do not fabricate a split.\n            if normalized_heading == "warnings and precautions":\n                section_map.setdefault("warnings", text)\n'''
if old not in source:
    print('APPLY FAILED: exact section-map insertion point not found; no source changed.')
    sys.exit(4)

# Avoid overwriting an earlier backup or a pre-existing user file.
if BACKUP.exists() or TEST.exists():
    print('APPLY FAILED: backup or test file already exists.')
    print('Inspect these files before proceeding:', BACKUP.name, TEST.name)
    sys.exit(5)

# Three-layer regression tests: MoA separation, evidence conservatism, and SPL safety headings.
test_text = r'''import unittest

from database.drug_record import DrugRecord
from engine.aggregator import _populate_dailymed
from engine.evidence_engine import build_evidence_report, classify_evidence_domains
from engine.moa_aggregator import build_moa_record


class TestMoALayer(unittest.TestCase):
    def test_moa_assembler_preserves_sources_and_does_not_promote_chembl_target_to_narrative(self):
        pubchem = {"status": "success", "record": {"Section": [{"TOCHeading": "Pharmacology and Biochemistry", "Section": [{"TOCHeading": "Mechanism of Action", "Information": [{"Value": {"StringWithMarkup": [{"String": "The compound inhibits target X."}]}}]}]}]}}
        dailymed = {"status": "success", "mechanism_of_action": "The drug selectively inhibits target X."}
        chembl = {"status": "success", "mechanisms": [{"mechanism_of_action": "Inhibitor of target X", "action_type": "inhibitor", "molecule_chembl_id": "CHEMBL123", "target_chembl_id": "T1"}], "targets": [{"target_chembl_id": "T1", "target": {"status": "success", "preferred_name": "target X", "target_type": "SINGLE PROTEIN", "organism": "Homo sapiens", "tax_id": 9606}}]}
        record, pd = build_moa_record(pubchem, dailymed, chembl)
        self.assertEqual(record["status"], "success")
        self.assertEqual({item.source for item in record["evidence"]}, {"PubChem", "DailyMed", "ChEMBL"})
        self.assertTrue(record["interpretation_policy"]["chembl_target_actions_are_not_clinical_confirmation"])
        self.assertEqual(pd["targets"][0]["preferred_name"], "target X")

    def test_moa_no_evidence_is_explicit(self):
        record, _ = build_moa_record({"status": "error"}, {"status": "no_evidence"}, {"status": "success", "mechanisms": [], "targets": []})
        self.assertEqual(record["status"], "no_evidence")
        self.assertEqual(record["evidence_count"], 0)


class TestEvidenceLayer(unittest.TestCase):
    def test_api_success_does_not_create_clinical_evidence_or_confidence(self):
        record = {"evidence": {"sources": [{"source": "DailyMed", "status": "success"}, {"source": "PubChem", "status": "success"}], "conflicts": []}}
        report = build_evidence_report(record)
        self.assertEqual(report["evidence"]["total_records"], 0)
        self.assertIsNone(report["confidence"]["score"])
        self.assertEqual(report["confidence"]["label"], "not_assigned")

    def test_explicit_safety_section_is_classified(self):
        item = {"value": "Avoid use in this condition", "source": "DailyMed", "evidence_type": "regulatory_label", "evidence": {"section": "8.4 Pediatric Use"}}
        self.assertIn("special_populations", classify_evidence_domains(item, ()))


class TestSafetyLayer(unittest.TestCase):
    def _map(self, sections):
        record = DrugRecord()
        _populate_dailymed(record, {"status": "success", "sections": [{"title": title, "text": text} for title, text in sections.items()]})
        return record

    def test_numbered_special_population_headings_are_mapped(self):
        record = self._map({"8.1 Pregnancy": "Pregnancy source text", "8.2 Lactation": "Lactation source text", "8.4 Pediatric Use": "Pediatric source text", "8.5 Geriatric Use": "Geriatric source text", "8.6 Renal Impairment": "Renal source text", "8.7 Hepatic Impairment": "Hepatic source text"})
        self.assertEqual(record.special_populations["pregnancy"], "Pregnancy source text")
        self.assertEqual(record.special_populations["lactation"], "Lactation source text")
        self.assertEqual(record.special_populations["pediatric"], "Pediatric source text")
        self.assertEqual(record.special_populations["geriatric"], "Geriatric source text")
        self.assertEqual(record.special_populations["renal"], "Renal source text")
        self.assertEqual(record.special_populations["hepatic"], "Hepatic source text")

    def test_numbered_overdose_and_boxed_warning_headings_are_mapped(self):
        record = self._map({"10 Overdosage": "Overdose source text", "5.1 Boxed Warning": "Boxed warning source text"})
        self.assertEqual(record.safety["overdose"], "Overdose source text")
        self.assertIn("Boxed warning source text", record.safety["important_warnings"])

    def test_combined_warnings_and_precautions_heading_is_preserved(self):
        record = self._map({"5 Warnings and Precautions": "Combined regulatory warning text"})
        self.assertEqual(record.clinical_information["warnings"], "Combined regulatory warning text")


if __name__ == "__main__":
    unittest.main(verbosity=2)
'''

# Validate generated test source before touching project files.
compile(test_text, str(TEST), 'exec')
shutil.copy2(AGG, BACKUP)
try:
    AGG.write_text(source.replace(old, new, 1), encoding='utf-8')
    TEST.write_text(test_text, encoding='utf-8')
except Exception:
    shutil.copy2(BACKUP, AGG)
    if TEST.exists(): TEST.unlink()
    raise

print('APPLY PASSED')
print('Updated: engine/aggregator.py (numbered DailyMed SPL heading aliases)')
print('Added: engine/test_three_layer_completion.py (7 focused regression tests)')
print('Backup retained:', BACKUP.name)
print('Next: run verify_three_layers.py; do not delete the backup until verification passes.')
