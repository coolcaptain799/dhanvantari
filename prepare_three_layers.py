from pathlib import Path
import hashlib, json, sys

ROOT = Path.cwd()
TARGETS = [
    'engine/aggregator.py',
    'engine/moa_aggregator.py',
    'engine/evidence_engine.py',
    'database/drug_record.py',
]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

missing = [name for name in TARGETS if not (ROOT / name).is_file()]
if missing:
    print('PREPARE FAILED: run this from the medicine_ai project root.')
    print('Missing:', ', '.join(missing))
    sys.exit(2)

agg = (ROOT / 'engine/aggregator.py').read_text(encoding='utf-8')
required = [
    'def _populate_dailymed(',
    'safety_section_mapping = {',
    'record.special_populations["pregnancy"]',
    'record.safety["important_warnings"]',
]
absent = [item for item in required if item not in agg]
if absent:
    print('PREPARE FAILED: expected DailyMed safety mapping structure not found.')
    print('Missing anchors:', absent)
    sys.exit(3)

plan = {
    'project_root': str(ROOT.resolve()),
    'targets': {name: sha(ROOT / name) for name in TARGETS},
    'existing_tests': sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob('test*.py') if '.venv' not in str(p)),
    'planned_change': 'Add conservative normalization aliases for numbered DailyMed SPL headings while preserving original section keys and text.',
    'moa_layer': 'Existing multi-source PubChem/DailyMed/ChEMBL assembler detected; add regression coverage, do not rewrite.',
    'evidence_layer': 'Existing evidence inventory, domain classifier, lineage and conflict eligibility detected; add regression coverage, do not rewrite.',
    'safety_layer': 'Strengthen DailyMed numbered-heading matching for pediatric, geriatric, renal, hepatic, overdose and warnings/precautions sections.',
}
(ROOT / 'three_layers_plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
print('PREPARE PASSED')
print('Project root:', ROOT.resolve())
print('Source files inspected:', len(TARGETS))
print('Existing test files:', len(plan['existing_tests']))
print('Plan written: three_layers_plan.json')
print('No source files changed.')
