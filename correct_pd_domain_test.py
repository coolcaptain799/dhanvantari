from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT if (ROOT / "engine" / "test_pd_mechanism_metadata.py").is_file() else ROOT / "medicine_ai"
TEST = PROJECT / "engine" / "test_pd_mechanism_metadata.py"
BACKUP = TEST.with_name(TEST.name + ".before_domain_test_correction.bak")

OLD = '''        self.assertTrue(any(
            "pharmacodynamics" in classify_evidence_domains(item)
            or "mechanism_of_action" in classify_evidence_domains(item)
            for item in chembl_items
        ))'''

NEW = '''        evidence_with_paths = collect_evidence_records(record, include_paths=True)
        chembl_with_paths = [
            (item, path)
            for item, path in evidence_with_paths
            if getattr(item, "source", None) == "ChEMBL"
            or (isinstance(item, dict) and item.get("source") == "ChEMBL")
        ]
        self.assertTrue(any(
            "pharmacodynamics" in classify_evidence_domains(item, path)
            or "mechanism_of_action" in classify_evidence_domains(item, path)
            for item, path in chembl_with_paths
        ))'''

def main():
    if not TEST.is_file():
        raise SystemExit(f"ERROR: Test file not found: {TEST}")
    if BACKUP.exists():
        raise SystemExit(f"ERROR: Backup already exists: {BACKUP.name}; no changes made.")

    text = TEST.read_text(encoding="utf-8")
    count = text.count(OLD)
    if count != 1:
        raise SystemExit(
            f"ERROR: Expected exactly one old assertion block, found {count}; no changes made."
        )

    updated = text.replace(OLD, NEW, 1)
    compile(updated, str(TEST), "exec")
    BACKUP.write_bytes(TEST.read_bytes())
    TEST.write_text(updated, encoding="utf-8", newline="")
    print("SUCCESS: Corrected the test to pass structural paths into domain classification.")
    print(f"Backup: {BACKUP.relative_to(PROJECT)}")
    print("Run:")
    print(".venv_verify\\Scripts\\python.exe -m unittest engine.test_pd_mechanism_metadata -v")

if __name__ == "__main__":
    main()
