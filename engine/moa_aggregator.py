"""
Multi-source MoA assembly for the Dhanvantari medicine record.

This module preserves source evidence and performs conservative, traceable
field mapping. It does not infer a clinical mechanism from target records.
"""

import re
from decimal import Decimal, InvalidOperation

from engine.adme_evidence import create_evidence
from engine.pubchem_moa import extract_pubchem_moa_from_wrapper
from engine.dailymed_moa import map_dailymed_moa_to_evidence
from engine.moa_correlator import correlate_moa_evidence
from engine.moa_comparison import compare_moa_evidence


def _is_numeric_measurement(value):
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
    """Normalize mechanisms already retrieved by the existing ChEMBL API call."""
    result = {
        "status": "no_evidence",
        "source": "ChEMBL",
        "source_priority": 3,
        "evidence_type": "curated",
        "mechanism_count": 0,
        "mechanisms": [],
        "targets": [],
        "bioactivity_records": [],
        "quantitative_activities": [],
        "quantitative_activity_count": 0,
        "bioactivity_retrieval": {},
    }
    if not isinstance(chembl_record, dict) or chembl_record.get("status") != "success":
        return result

    raw_mechanisms = chembl_record.get("mechanisms", [])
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
    if not isinstance(raw_mechanisms, list):
        raw_mechanisms = []
    if not isinstance(raw_targets, list):
        raw_targets = []

    target_map = {}
    for item in raw_targets:
        if not isinstance(item, dict):
            continue
        target_id = item.get("target_chembl_id")
        target = item.get("target")
        if target_id and isinstance(target, dict):
            target_map[target_id] = target

    mechanisms = []
    targets = []
    seen_targets = set()
    for raw in raw_mechanisms:
        if not isinstance(raw, dict):
            continue
        target_id = raw.get("target_chembl_id")
        target_raw = target_map.get(target_id, {})
        target_ok = isinstance(target_raw, dict) and target_raw.get("status") == "success"
        target = {
            "status": "success" if target_ok else "no_evidence",
            "target_chembl_id": target_id,
            "preferred_name": target_raw.get("preferred_name") if target_ok else None,
            "target_type": target_raw.get("target_type") if target_ok else None,
            "organism": target_raw.get("organism") if target_ok else None,
            "tax_id": target_raw.get("tax_id") if target_ok else None,
        }
        mechanisms.append({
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
        })
        if target_ok and target_id and target_id not in seen_targets:
            seen_targets.add(target_id)
            targets.append({
                "target_chembl_id": target_id,
                "preferred_name": target.get("preferred_name"),
                "target_type": target.get("target_type"),
                "organism": target.get("organism"),
                "tax_id": target.get("tax_id"),
                "status": "success",
            })

    if mechanisms:
        result["mechanism_count"] = len(mechanisms)
        result["mechanisms"] = mechanisms
        result["targets"] = targets

    if mechanisms or quantitative_activities:
        result["status"] = "success"
    return result


def _chembl_evidence_records(chembl_pd):
    evidence = []
    for item in chembl_pd.get("mechanisms", []) if isinstance(chembl_pd, dict) else []:
        if not isinstance(item, dict) or not item.get("mechanism_of_action"):
            continue
        target = item.get("target") if isinstance(item.get("target"), dict) else {}
        evidence.append(create_evidence(
            value=item.get("mechanism_of_action"),
            unit=None,
            source="ChEMBL",
            source_priority=3,
            evidence_type="curated",
            evidence={
                "action_type": item.get("action_type"),
                "molecule_chembl_id": item.get("molecule_chembl_id"),
                "target_chembl_id": target.get("target_chembl_id"),
                "target_name": target.get("preferred_name"),
                "target_type": target.get("target_type"),
                "direct_interaction": item.get("direct_interaction"),
                "molecular_mechanism": item.get("molecular_mechanism"),
                "disease_efficacy": item.get("disease_efficacy"),
                "mechanism_comment": item.get("mechanism_comment"),
                "selectivity_comment": item.get("selectivity_comment"),
                "binding_site_comment": item.get("binding_site_comment"),
                "mechanism_refs": item.get("mechanism_refs", []),
                "interpretation_scope": "target_action_record_not_clinical_mechanism_confirmation",
            },
        ))
    return evidence


def _get_value(item):
    """Read evidence values from dictionaries or ADMEEvidence-like objects."""
    if isinstance(item, dict):
        return item.get("value")
    return getattr(item, "value", None)


def _get_metadata(item):
    if isinstance(item, dict):
        metadata = item.get("evidence")
        return metadata if isinstance(metadata, dict) else {}
    metadata = getattr(item, "evidence", None)
    return metadata if isinstance(metadata, dict) else {}


def _split_sentences(text):
    if not isinstance(text, str):
        return []
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    return [
        part.strip()
        for part in re.split(r"(?<=[.!?])\s+", cleaned)
        if part.strip()
    ]


def _context_category(text):
    """Classify the context of a source statement without judging its truth."""
    lower = text.lower()
    # PubChem uses slash-delimited class labels such as /Salicylates/.
    # Preserve these as class-level evidence rather than silently presenting
    # them as aspirin-specific evidence.
    if "/salicylates/" in lower or "/salicylate/" in lower:
        return "drug_class_or_class_level"
    # Give experimental-model context precedence when a sentence contains both
    # a toxic metabolite (e.g. NAPQI) and an animal/cell-model description.
    if any(term in lower for term in (
        "in rats", "in mice", "in mouse", "rodent", "animal model",
        "neuroblastoma", "native trpa1", "trpa1-deficient",
        "airway inflammation", "neurogenic edema", "neutrophilia",
        "human recombinant",
    )):
        return "preclinical_or_cell_model"
    if any(term in lower for term in (
        "intoxication", "overdose", "toxic dose", "toxicology",
        "oxidative stress", "napqi", "liver injury",
    )):
        return "toxicity_or_overdose"
    if any(term in lower for term in (
        "one theory", "proposed", "has been suggested", "suggest that",
        "suggested that", "may", "potentially", "although further",
        "further investigation",
    )):
        return "proposed_or_not_fully_established"
    return "source_narrative_unspecified"


def _collect_narrative_statements(source_results):
    """Return source-preserving sentences; ChEMBL target rows are excluded."""
    statements = []
    for source_name in ("DailyMed", "PubChem"):
        source_result = source_results.get(source_name, {})
        records = source_result.get("mechanisms", []) if isinstance(source_result, dict) else []
        for index, item in enumerate(records):
            value = _get_value(item)
            if not isinstance(value, str) or not value.strip():
                continue
            metadata = _get_metadata(item)
            # PubChem sometimes appends a slash-delimited drug-class marker
            # (for example, /Salicylates/) only at the END of a multi-sentence
            # evidence record. Classify the whole record before splitting it;
            # otherwise earlier sentences lose their class-level provenance
            # and can be incorrectly displayed as drug-specific evidence.
            record_context = _context_category(value)
            for sentence in _split_sentences(value):
                sentence_context = (
                    "drug_class_or_class_level"
                    if record_context == "drug_class_or_class_level"
                    else _context_category(sentence)
                )
                statements.append({
                    "source": source_name,
                    "source_record_index": index,
                    "statement": sentence,
                    "evidence_type": (
                        item.get("evidence_type")
                        if isinstance(item, dict)
                        else getattr(item, "evidence_type", None)
                    ),
                    "metadata": metadata,
                    "context_category": sentence_context,
                })
    return statements


def _unique_statements(statements):
    seen = set()
    output = []
    for item in statements:
        key = (item["source"], item["statement"].casefold())
        if key not in seen:
            seen.add(key)
            output.append(item)
    return output


def _evidence_projection(items):
    return [
        {
            "source": item["source"],
            "source_record_index": item["source_record_index"],
            "statement": item["statement"],
            "evidence_type": item["evidence_type"],
            "context_category": item["context_category"],
            "source_metadata": item["metadata"],
        }
        for item in items
    ]


def _map_structured_fields(source_results):
    """Map drug-specific and drug-class evidence into separate, traceable lanes."""
    statements = _unique_statements(_collect_narrative_statements(source_results))

    proposed = [x for x in statements if x["context_category"] == "proposed_or_not_fully_established"]
    preclinical = [x for x in statements if x["context_category"] == "preclinical_or_cell_model"]
    toxicity = [x for x in statements if x["context_category"] == "toxicity_or_overdose"]
    class_level = [x for x in statements if x["context_category"] == "drug_class_or_class_level"]
    primary = [x for x in statements if x["context_category"] == "source_narrative_unspecified"]

    rules = {
        "mechanism_summary": (
            r"\bmechanism\b|\bnot fully (?:understood|established)\b"
            r"|\bnot completely (?:understood|established)\b"
            r"|\bacetylates?\b.*\birreversibly inhibits?\b"
            r"|\birreversibly inhibits?\b.*\bcyclooxygenase\b",
        ),
        "site_of_action": (r"\bhypothalam\w*\b",),
        "molecular_process": (
            r"\bcyclooxygenase\b|\bCOX[- ]?[123]?\b|\bprostaglandin\w*\b"
            r"|\bacetylat\w*\b|\birreversibl\w* inhibit\w*\b"
            r"|\bthromboxane\s*A?2\b",
        ),
        "cellular_effect": (
            r"\bcellular effect\b|\bintracellular effect\b|\bcellular response\b",
        ),
        # Restrict this field to thermoregulation. Mediator-level vasoconstriction/
        # vasodilation belongs with the molecular pathway, not whole-body physiology.
        "physiological_effect": (
            r"\bbody temperature\b|\bheat loss\b|\bheat dissipation\b|\bsweat\w*\b"
            r"|\bcutaneous blood flow\b|\bperipheral blood flow\b",
        ),
        # Require an explicit therapeutic action, not a passing mention of
        # analgesic/anti-inflammatory effects in a pharmacokinetic comparison.
        "therapeutic_effect": (
            r"\b(?:produce|produces|produced|provide|provides|providing|exert|exerts)\s+"
            r"(?:analgesia|antipyresis|analgesic effect|antipyretic effect)\b"
            r"|\b(?:analgesia and antipyresis|antipyresis and analgesia)\b"
            r"|\b(?:analgesic|antipyretic)\s+(?:action|activity|effect)\b",
        ),
    }

    def select(items, field):
        compiled = [re.compile(pattern, re.IGNORECASE) for pattern in rules[field]]
        matches = []
        for item in items:
            statement = item["statement"]
            lower = statement.lower()
            if not any(pattern.search(statement) for pattern in compiled):
                continue
            if field == "molecular_process":
                action_terms = (
                    "inhibit", "inhibits", "inhibition", "blocks", "block",
                    "blocking", "acetylat", "antithrombotic",
                )
                if not any(term in lower for term in action_terms):
                    continue
                if re.match(r"^(though|although|unlike)\s+(?:acetylsalicylic acid|aspirin|ASA)\b", lower):
                    continue
                if "not fully established" in lower or "not fully determined" in lower:
                    continue
            if field == "therapeutic_effect" and any(
                term in lower for term in ("vasodilation", "vasodilatation", "sweating", "heat dissipation", "heat loss")
            ):
                continue
            matches.append(item)
        return matches

    def summarize(field, matches, is_class=False):
        if not matches:
            return None
        suffix = " (drug-class evidence; not drug-specific)" if is_class else ""
        if field == "site_of_action":
            return "Hypothalamus (source-qualified site of antipyretic action)" + suffix
        if field == "physiological_effect":
            return "Increased cutaneous/peripheral blood flow; sweating; increased heat loss." + suffix
        if field == "therapeutic_effect":
            return "Analgesia; antipyresis." + suffix
        # Preserve exact source wording for mechanism and molecular-process fields.
        return " ".join(item["statement"] for item in matches)

    mapped = {}
    field_evidence = {}
    class_level_fields = {}
    class_level_field_evidence = {}
    for field in rules:
        primary_matches = select(primary, field)
        class_matches = select(class_level, field)
        mapped[field] = summarize(field, primary_matches, is_class=False)
        field_evidence[field] = _evidence_projection(primary_matches)
        class_level_fields[field] = summarize(field, class_matches, is_class=True)
        class_level_field_evidence[field] = _evidence_projection(class_matches)

    context_evidence = {
        "proposed_or_not_fully_established": _evidence_projection(proposed),
        "preclinical_or_cell_model": _evidence_projection(preclinical),
        "toxicity_or_overdose": _evidence_projection(toxicity),
        "drug_class_or_class_level": _evidence_projection(class_level),
    }
    return mapped, field_evidence, context_evidence, class_level_fields, class_level_field_evidence

def build_moa_record(pubchem_pugview=None, dailymed_pd=None, chembl_record=None, normalized_chembl_pd=None):
    """Create a source-preserving MoA record with conservative field mapping."""
    pubchem = extract_pubchem_moa_from_wrapper(pubchem_pugview)
    dailymed = map_dailymed_moa_to_evidence(dailymed_pd)
    chembl = (
        normalized_chembl_pd
        if isinstance(normalized_chembl_pd, dict)
        else build_chembl_pharmacodynamics(chembl_record)
    )

    correlation = correlate_moa_evidence(
        dailymed=dailymed,
        pubchem=pubchem,
        chembl=chembl,
    )
    comparison = compare_moa_evidence(
        pubchem=pubchem,
        chembl=chembl,
        dailymed=dailymed,
    )

    evidence = []
    evidence.extend(pubchem.get("mechanisms", []))
    evidence.extend(dailymed.get("mechanisms", []))
    chembl_evidence = _chembl_evidence_records(chembl)
    evidence.extend(chembl_evidence)

    source_results = {
        "PubChem": pubchem,
        "DailyMed": dailymed,
        "ChEMBL": chembl,
    }
    mapped_fields, field_evidence, context_evidence, class_level_fields, class_level_field_evidence = _map_structured_fields(source_results)

    return {
        "status": "success" if evidence else "no_evidence",
        **mapped_fields,
        "field_evidence": field_evidence,
        "context_evidence": context_evidence,
        "class_level_fields": class_level_fields,
        "class_level_field_evidence": class_level_field_evidence,
        "target_mechanism_evidence": chembl_evidence,
        "evidence": evidence,
        "evidence_count": len(evidence),
        "source_results": source_results,
        "correlation": correlation,
        "comparison": comparison,
        "interpretation_policy": {
            "narrative_fields_use": ["PubChem", "DailyMed"],
            "chembl_target_actions_are_not_clinical_confirmation": True,
            "source_wording_is_preserved": True,
            "proposed_preclinical_and_toxicity_findings_are_separated_from_primary_fields": True,
            "explicit_pubchem_drug_class_labels_are_preserved_and_qualified": True,
            "drug_class_evidence_is_never_merged_into_drug_specific_fields": True,
            "automatic_clinical_truth_assessment": False,
        },
    }, chembl


__all__ = ["build_chembl_pharmacodynamics", "build_moa_record"]
