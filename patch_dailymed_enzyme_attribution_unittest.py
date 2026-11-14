# Dhanvantari DailyMed enzyme attribution patch
# Run from C:\Users\jayan\medicine_ai using:
# .venv_verify\Scripts\python.exe patch_dailymed_enzyme_attribution_unittest.py

from pathlib import Path
import subprocess
import sys

mapper = Path("engine/dailymed_mapper.py")
test_file = Path("engine/test_dailymed_enzyme_attribution.py")

if not mapper.is_file():
    raise SystemExit("STOP: Run this script from the medicine_ai project root.")
if test_file.exists():
    raise SystemExit("STOP: The new test file already exists. No files were changed.")

original = mapper.read_text(encoding="utf-8")
start_marker = "def _get_single_enzyme_evidence_text("
end_marker = "\ndef _append_evidence("
start = original.find(start_marker)
end = original.find(end_marker, start + 1)
if start < 0 or end < 0:
    raise SystemExit("STOP: Expected mapper function boundaries were not found.")

replacement = r'''def _get_single_enzyme_evidence_text(enzyme, sections=None):
    # Return source sentences explicitly linking one enzyme to drug metabolism.
    import re

    enzyme_text = " ".join(str(enzyme or "").lower().split())
    if not enzyme_text:
        return None

    source_text = None
    if sections:
        candidates = []
        for section in sections:
            if not isinstance(section, dict):
                continue
            title = str(section.get("title", "")).strip().lower()
            text = section.get("text")
            if not isinstance(text, str) or not text.strip():
                continue
            if title == "pharmacokinetics":
                candidates.insert(0, text)
            elif "clinical pharmacology" in title:
                candidates.append(text)
        if candidates:
            source_text = candidates[0]

    sentences = _split_evidence_sentences(source_text)
    if not sentences:
        return None

    # Require an exact enzyme identifier; generic CYP wording cannot support
    # a named isozyme.
    cyp_match = re.fullmatch(r"cyp\s*[- ]?\s*([1-9][a-z]\d{1,2})", enzyme_text, re.I)
    if cyp_match:
        identifier = re.escape(cyp_match.group(1))
        enzyme_pattern = re.compile(
            rf"(?<![A-Z0-9])CYP\s*[- ]?\s*{identifier}(?![A-Z0-9])",
            re.IGNORECASE,
        )
    else:
        generic_patterns = {
            "cytochrome p450": (
                r"\bcytochrome\s+P-?450\b",
                r"\bCYP\s*[- ]?\s*450\b",
                r"\bCYP\s+enzyme\s+system\b",
                r"\bCYP\s+isozymes?\b",
            ),
            "cyp450": (
                r"\bcytochrome\s+P-?450\b",
                r"\bCYP\s*[- ]?\s*450\b",
                r"\bCYP\s+enzyme\s+system\b",
                r"\bCYP\s+isozymes?\b",
            ),
            "cyp": (
                r"\bcytochrome\s+P-?450\b",
                r"\bCYP\s*[- ]?\s*450\b",
                r"\bCYP\s+enzyme\s+system\b",
                r"\bCYP\s+isozymes?\b",
            ),
        }
        patterns = generic_patterns.get(enzyme_text)
        if patterns:
            enzyme_pattern = re.compile("|".join(patterns), re.IGNORECASE)
        else:
            enzyme_pattern = re.compile(
                rf"(?<!\w){re.escape(enzyme_text)}(?!\w)",
                re.IGNORECASE,
            )

    # The same sentence must explicitly describe metabolism, not merely
    # mention an enzyme in an inhibitor/inducer/DDI context.
    metabolism_patterns = (
        r"\bmetabolism\s+of\b.{0,140}\b(?:is|are)\s+mediated\s+by\b",
        r"\b(?:is|are)\s+(?:extensively\s+|primarily\s+|mainly\s+)?metabolized\s+(?:primarily\s+|mainly\s+)?(?:by|via)\b",
        r"\bmetabolizing\s+enzymes?\s+(?:include|are|is)\b",
        r"\b(?:is|are)\s+involved\s+in\b.{0,120}\bmetabolism\b",
        r"\b(?:is|are)\s+responsible\s+for\b.{0,120}\bmetabolism\b",
        r"\b(?:contributes?|contributing)\s+to\b.{0,120}\bmetabolism\b",
        r"\bmetabolizes\b",
    )
    metabolism_pattern = re.compile(
        "|".join("(?:%s)" % pattern for pattern in metabolism_patterns),
        re.IGNORECASE,
    )

    matched = [
        sentence for sentence in sentences
        if enzyme_pattern.search(sentence) and metabolism_pattern.search(sentence)
    ]
    if not matched:
        return None

    unique = []
    for sentence in matched:
        if sentence not in unique:
            unique.append(sentence)
    return " ".join(unique[:4])
'''

new_content = original[:start] + replacement + original[end:]

test_source = r'''import unittest

from engine.dailymed_mapper import map_dailymed_to_evidence


class TestDailyMedEnzymeEvidenceAttribution(unittest.TestCase):

    def _enzyme_evidence(self, enzyme, text):
        adme = {"metabolism": {"metabolizing_enzymes": [enzyme]}}
        sections = [{"title": "Pharmacokinetics", "text": text}]
        evidence = map_dailymed_to_evidence(adme, sections)
        return evidence.get("metabolism.metabolizing_enzymes", [])

    def test_cyp_inhibitor_only_sentence_is_not_metabolism_evidence(self):
        records = self._enzyme_evidence(
            "CYP2C19",
            "CYP2C19 inhibitors may increase exposure to concomitant substrates."
        )
        self.assertEqual(records, [])

    def test_cyp_inducer_only_sentence_is_not_metabolism_evidence(self):
        records = self._enzyme_evidence(
            "CYP3A4",
            "CYP3A4 inducers may decrease the plasma concentration of the drug."
        )
        self.assertEqual(records, [])

    def test_omeprazole_specific_metabolism_sentence_is_attributed(self):
        sentence = "CYP2C19 is involved in omeprazole metabolism."
        records = self._enzyme_evidence("CYP2C19", sentence)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].evidence, sentence)

    def test_omeprazole_generic_cyp_sentence_is_attributed(self):
        sentence = (
            "Omeprazole is extensively metabolized by the "
            "cytochrome P450 enzyme system."
        )
        records = self._enzyme_evidence("cytochrome P450", sentence)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].evidence, sentence)

    def test_abrocitinib_metabolism_sentence_supports_each_explicit_isozyme(self):
        sentence = (
            "The metabolism of abrocitinib is mediated by multiple CYP enzymes, "
            "CYP2C19 (~53%), CYP2C9 (~30%), CYP3A4 (~11%) and CYP2B6 (~6%)."
        )
        adme = {
            "metabolism": {
                "metabolizing_enzymes": [
                    "CYP2C19", "CYP2C9", "CYP3A4", "CYP2B6"
                ]
            }
        }
        sections = [{"title": "Pharmacokinetics", "text": sentence}]
        evidence = map_dailymed_to_evidence(adme, sections)
        records = evidence["metabolism.metabolizing_enzymes"]
        self.assertEqual(len(records), 4)
        self.assertEqual(
            {record.value for record in records},
            {"CYP2C19", "CYP2C9", "CYP3A4", "CYP2B6"},
        )
        self.assertTrue(all(record.evidence == sentence for record in records))

    def test_ddi_sentence_does_not_leak_when_metabolism_sentence_exists(self):
        metabolism_sentence = "Omeprazole is metabolized by CYP2C19."
        ddi_sentence = "CYP2C19 inhibitors may increase omeprazole exposure."
        records = self._enzyme_evidence(
            "CYP2C19",
            metabolism_sentence + " " + ddi_sentence,
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].evidence, metabolism_sentence)


if __name__ == "__main__":
    unittest.main()
'''

backup = mapper.with_name(mapper.name + ".pre_enzyme_attribution.bak")
if backup.exists():
    raise SystemExit("STOP: Existing backup found. Inspect it before proceeding.")

backup.write_text(original, encoding="utf-8")
mapper.write_text(new_content, encoding="utf-8")
test_file.write_text(test_source, encoding="utf-8")

def rollback():
    mapper.write_text(backup.read_text(encoding="utf-8"), encoding="utf-8")
    backup.unlink()
    if test_file.exists():
        test_file.unlink()

print("Python interpreter:", sys.version.split()[0])
print("Patch applied; pytest is NOT required.")
print("Running targeted tests with built-in unittest...")

targeted = subprocess.run([
    sys.executable, "-m", "unittest",
    "engine.test_dailymed_enzyme_attribution",
    "engine.test_dailymed_adme_evidence",
    "engine.test_dailymed_clinical_ddi_pk",
    "-v"
])
if targeted.returncode != 0:
    rollback()
    raise SystemExit("TARGETED TESTS FAILED. Original mapper restored.")

print("\nRunning complete project unittest discovery...")
full = subprocess.run([
    sys.executable, "-m", "unittest",
    "discover", "-s", ".", "-p", "test_*.py", "-v"
])
if full.returncode != 0:
    rollback()
    raise SystemExit("FULL REGRESSION FAILED. Original mapper restored.")

backup.unlink()
print("\nSUCCESS: targeted tests and full unittest discovery passed.")
print("Patch retained; backup removed after successful verification.")
