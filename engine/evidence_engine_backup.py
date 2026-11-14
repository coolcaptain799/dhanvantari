"""
Central evidence inventory and provenance assessment for Dhanvantari.

This module deliberately separates API retrieval success from clinical evidence.
It does not infer clinical truth, create conflicts from unmatched records, or
assign a scientific confidence score from source counts.
"""

from collections import Counter, defaultdict


def _get(value, key, default=None):
    if isinstance(value, dict):
        return value.get(key, default)
    return getattr(value, key, default)


def _as_list(value):
    return value if isinstance(value, list) else []


def _source_name(value):
    name = _get(value, "source")
    return str(name).strip() if name else None


def _is_evidence_record(value):
    """Recognize standardized ADMEEvidence-like objects or dictionaries."""
    source = _source_name(value)
    evidence_type = _get(value, "evidence_type")
    has_value = (
        (isinstance(value, dict) and "value" in value)
        or hasattr(value, "value")
    )
    return bool(source and evidence_type and has_value)


def _normalize_domain_text(value):
    if not isinstance(value, str):
        return ""
    return " ".join(value.lower().replace("_", " ").replace("-", " ").split())


def classify_evidence_domains(item, path=()):
    """
    Return all defensible domains for an evidence record.

    Classification uses explicit domain metadata first, then the structural
    DrugRecord path, then conservative label-section wording. It never guesses
    a domain from the drug name or source name alone.
    """
    metadata = _get(item, "evidence")
    if not isinstance(metadata, dict):
        metadata = {}

    explicit = _get(item, "domain") or metadata.get("domain")
    if isinstance(explicit, str) and explicit.strip():
        return [explicit.strip()]

    path_text = _normalize_domain_text(" ".join(str(part) for part in path))
    section_text = _normalize_domain_text(
        " ".join(str(metadata.get(key, "")) for key in
                 ("section", "title", "field", "heading", "subsection"))
    )
    combined = f"{path_text} {section_text}"

    rules = (
        ("pharmacokinetics", ("pharmacokinetic", "absorption", "distribution",
                              "metabolism", "elimination", "excretion", "adme")),
        ("mechanism_of_action", ("mechanism of action", "moa", "12.1 mechanism")),
        ("pharmacodynamics", ("pharmacodynamic", "12.2 pharmacodynamic")),
        ("drug_drug_interactions", ("drug drug", "drug interactions",
                                    "drug interaction", "cyp", "interacting drug")),
        ("drug_food_interactions", ("drug food", "food interaction",
                                    "food effect", "effect of food")),
        ("contraindications", ("contraindication",)),
        ("adverse_reactions", ("adverse reaction", "adverse event", "side effect")),
        ("warnings_and_precautions", ("warning", "precaution", "boxed warning")),
        ("special_populations", ("pregnancy", "lactation", "nursing mothers",
                                 "pediatric", "geriatric", "renal impairment",
                                 "hepatic impairment", "special population")),
        ("toxicology", ("overdosage", "overdose", "toxicity", "toxicology")),
        ("indications", ("indication", "clinical use", "therapeutic use")),
        ("dosage_and_administration", ("dosage", "administration")),
        ("identity_and_classification", ("identity", "classification", "atc")),
    )

    domains = []
    for domain, terms in rules:
        if any(term in combined for term in terms):
            domains.append(domain)

    return domains


def collect_evidence_records(record, include_paths=False):
    """
    Recursively collect standardized ADMEEvidence-like records.

    Repeated references are counted once. When include_paths=True, return
    (record, structural_path) pairs for domain classification.
    """
    if hasattr(record, "to_dict") and callable(record.to_dict):
        root = record.to_dict()
    else:
        root = record

    found = []
    visited = set()

    def walk(node, path):
        if node is None or isinstance(node, (str, int, float, bool)):
            return

        node_id = id(node)
        if node_id in visited:
            return
        visited.add(node_id)

        if _is_evidence_record(node):
            found.append((node, path))
            return

        if isinstance(node, dict):
            for key, child in node.items():
                walk(child, path + (key,))
        elif isinstance(node, (list, tuple, set)):
            for index, child in enumerate(node):
                walk(child, path + (index,))

    walk(root, ())
    if include_paths:
        return found
    return [item for item, _ in found]



# Provider/source lineage is descriptive metadata, NOT proof of evidence
# independence. Independence must ultimately be assessed for individual
# evidence records and their underlying studies, labels, or datasets.
_SOURCE_LINEAGE_REGISTRY = {
    "rxnorm / identity resolver": {
        "provider_lineage": "NLM",
        "lineage_category": "identity_and_normalization",
        "relationship_note": "NLM identity terminology service; shared institutional ecosystem does not establish shared clinical evidence.",
    },
    "rxclass": {
        "provider_lineage": "NLM",
        "lineage_category": "drug_classification",
        "relationship_note": "NLM drug-classification service; inspect the relation source (for example ATC) before interpreting classification overlap.",
    },
    "who atc/ddd index": {
        "provider_lineage": "WHO Collaborating Centre ATC/DDD",
        "lineage_category": "drug_classification",
        "relationship_note": "WHO ATC/DDD reference; may overlap conceptually or through mapped classifications with RxClass ATC results.",
    },
    "dailymed": {
        "provider_lineage": "NLM DailyMed / FDA SPL",
        "lineage_category": "regulatory_label",
        "relationship_note": "Official structured product labelling; label content may also be exposed through other FDA data services.",
    },
    "openfda": {
        "provider_lineage": "FDA openFDA",
        "lineage_category": "regulatory_data",
        "relationship_note": "FDA data API; drug-label content may originate from the same SPL documents available through DailyMed.",
    },
    "pubchem": {
        "provider_lineage": "NCBI PubChem",
        "lineage_category": "chemical_database",
        "relationship_note": "Chemical database provider; individual facts may still cite studies or records shared with other databases.",
    },
    "chembl": {
        "provider_lineage": "EMBL-EBI ChEMBL",
        "lineage_category": "bioactivity_database",
        "relationship_note": "Bioactivity database provider; individual records may derive from publications also indexed elsewhere.",
    },
}

_SOURCE_RELATIONSHIPS = (
    {
        "sources": ("DailyMed", "openFDA"),
        "relationship": "potential_shared_regulatory_label_content",
        "independence_interpretation": "Do not count as independent confirmation when both records derive from the same SPL document or label version.",
    },
    {
        "sources": ("RxClass", "WHO ATC/DDD Index"),
        "relationship": "potential_shared_or_mapped_ATC_classification",
        "independence_interpretation": "Classification agreement is not automatically independent clinical evidence; verify the underlying ATC relation and data lineage.",
    },
    {
        "sources": ("RxNorm / Identity Resolver", "RxClass"),
        "relationship": "shared_NLM_provider_ecosystem",
        "independence_interpretation": "A shared institutional ecosystem alone does not prove that evidence records share the same underlying data.",
    },
)


def classify_source_lineage(source):
    """Return conservative provider-lineage metadata for a source name.

    The result describes the source/provider, not the independence of any
    particular evidence record. Unknown names remain explicitly unknown.
    """
    key = str(source or "").strip().lower()
    entry = _SOURCE_LINEAGE_REGISTRY.get(key)
    if entry is None:
        return {
            "source": source,
            "provider_lineage": "unknown",
            "lineage_category": "unknown_lineage",
            "relationship_note": "No source-lineage mapping is registered.",
            "independence_status": "not_established",
        }
    return {
        "source": source,
        **entry,
        "independence_status": "not_established",
    }


def _build_source_lineage_report(source_names):
    """Summarize registered source lineage without asserting independence."""
    present = {str(name).strip() for name in source_names if name}
    source_lineage = [
        classify_source_lineage(name)
        for name in sorted(present, key=str.lower)
    ]
    relationships = [
        dict(item)
        for item in _SOURCE_RELATIONSHIPS
        if all(name in present for name in item["sources"])
    ]
    counts = Counter(item["lineage_category"] for item in source_lineage)
    return {
        "status": "descriptive_only",
        "source_count": len(source_lineage),
        "by_lineage_category": dict(sorted(counts.items())),
        "sources": source_lineage,
        "potential_relationships": relationships,
        "warning": (
            "Provider lineage and potential data overlap do not prove record-level "
            "duplication or independence. Verify document, study, dataset and "
            "version identifiers before counting independent confirmations."
        ),
    }



# Context-aware conflict eligibility. This layer only determines whether two
# records are sufficiently aligned to be compared; it does NOT decide that a
# conflict exists or alter the source evidence.
_FACT_IDENTITY_KEYS = (
    "normalized_fact", "fact_id", "normalized_field", "parameter",
    "field", "concept_id",
)
_CONTEXT_KEYS = (
    "population", "route", "formulation", "dose", "time_context",
    "study_context",
)


def _metadata_dict(item):
    metadata = _get(item, "evidence")
    return metadata if isinstance(metadata, dict) else {}


def _normalized_token(value):
    if value is None:
        return None
    return " ".join(str(value).strip().lower().replace("_", " ").replace("-", " ").split())


def _fact_identity(item):
    metadata = _metadata_dict(item)
    for key in _FACT_IDENTITY_KEYS:
        value = _get(item, key) or metadata.get(key)
        if value is not None and str(value).strip():
            return _normalized_token(value)
    return None


def _record_context(item):
    metadata = _metadata_dict(item)
    nested = metadata.get("context")
    nested = nested if isinstance(nested, dict) else {}
    context = {}
    for key in _CONTEXT_KEYS:
        value = _get(item, key)
        if value is None:
            value = metadata.get(key)
        if value is None:
            value = nested.get(key)
        if value is not None and str(value).strip():
            context[key] = _normalized_token(value)
    return context


def assess_conflict_eligibility(record_a, record_b):
    """Assess whether two evidence records are safe to compare.

    A positive result means only that the records pass basic comparability
    checks. It is not a finding of agreement or conflict. Missing context is
    reported explicitly; known context mismatches make a pair ineligible.
    """
    reasons = []
    gaps = []

    identity_a = _fact_identity(record_a)
    identity_b = _fact_identity(record_b)
    if not identity_a or not identity_b:
        reasons.append("missing_explicit_fact_identity")
    elif identity_a != identity_b:
        reasons.append("different_fact_identity")

    value_a = _get(record_a, "value")
    value_b = _get(record_b, "value")
    if value_a is None or value_b is None:
        reasons.append("missing_value")

    unit_a = _normalized_token(_get(record_a, "unit"))
    unit_b = _normalized_token(_get(record_b, "unit"))
    if unit_a != unit_b:
        reasons.append("incompatible_or_unspecified_units")

    context_a = _record_context(record_a)
    context_b = _record_context(record_b)
    for key in _CONTEXT_KEYS:
        left = context_a.get(key)
        right = context_b.get(key)
        if left is not None and right is not None and left != right:
            reasons.append("context_mismatch:" + key)
        elif left is None or right is None:
            gaps.append(key)

    eligible = not reasons
    return {
        "eligible": eligible,
        "status": "eligible_with_context_gaps" if eligible and gaps else (
            "eligible" if eligible else "ineligible"
        ),
        "fact_identity": identity_a if identity_a == identity_b else None,
        "reasons": reasons,
        "missing_context": gaps,
        "context_a": context_a,
        "context_b": context_b,
        "interpretation": (
            "Eligible for a subsequent value-comparison step only; this is not "
            "a conflict or agreement finding." if eligible else
            "Not comparable yet; retain both records without declaring a conflict."
        ),
    }


def _build_normalized_fact_report(evidence_records, subject=None):
    """
    Normalize evidence into a parallel, derived view.

    The original evidence inventory is never changed. Class-level DDI,
    structured target/action records and review-required narratives retain
    their separate normalization statuses.
    """
    try:
        from .evidence_fact_normalizer import normalize_evidence_records
    except ImportError:
        from evidence_fact_normalizer import normalize_evidence_records

    facts = normalize_evidence_records(evidence_records, subject=subject)
    counts = Counter(
        item.get("normalization_status", "unknown")
        for item in facts
    )
    normalized_count = sum(
        1 for item in facts
        if item.get("fact_id") is not None
    )
    review_count = len(facts) - normalized_count

    return {
        "status": "success",
        "scope": "derived_normalized_view_not_replacement_for_source_evidence",
        "total_records": len(evidence_records),
        "normalized_fact_count": normalized_count,
        "review_required_count": review_count,
        "by_status": dict(sorted(counts.items())),
        "facts": facts,
        "warning": (
            "Normalized facts are derived representations. Original evidence "
            "and provenance remain authoritative; normalization does not "
            "establish clinical truth, evidence independence, or a conflict."
        ),
    }


def _record_subject(root):
    """Return a medicine name only when explicitly present in the record."""
    for key in ("canonical_name", "name", "medicine_name", "drug_name"):
        value = root.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    identity = root.get("identity")
    if isinstance(identity, dict):
        for key in ("canonical_name", "normalized_name", "name"):
            value = identity.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def build_evidence_report(record):
    """
    Build a transparent inventory of source retrieval and evidence availability.

    `source_success_count` is a retrieval metric, not a confidence score.
    Independent confirmation is counted only when an independence_group
    is explicitly supplied in the source registry.
    """
    root = record.to_dict() if hasattr(record, "to_dict") else record
    if not isinstance(root, dict):
        raise TypeError("record must be a DrugRecord or dictionary")

    evidence_section = root.get("evidence", {})
    if not isinstance(evidence_section, dict):
        evidence_section = {}

    source_entries = _as_list(evidence_section.get("sources"))
    source_summary = []
    successful_sources = 0

    for entry in source_entries:
        if not isinstance(entry, dict):
            continue
        status = entry.get("status", "unknown")
        if status == "success":
            successful_sources += 1
        source_summary.append({
            "source": entry.get("source"),
            "status": status,
            "source_url": entry.get("source_url"),
            "independence_group": entry.get("independence_group"),
            "lineage": classify_source_lineage(entry.get("source")),
        })

    evidence_records = collect_evidence_records(root)
    by_source = Counter()
    by_type = Counter()
    by_domain = defaultdict(int)
    independent_groups = defaultdict(set)

    evidence_with_paths = collect_evidence_records(root, include_paths=True)
    unclassified_records = 0

    for item, item_path in evidence_with_paths:
        source = _source_name(item) or "Unknown"
        evidence_type = _get(item, "evidence_type") or "unknown"

        by_source[source] += 1
        by_type[str(evidence_type)] += 1

        domains = classify_evidence_domains(item, item_path)
        if not domains:
            unclassified_records += 1
        for domain in domains:
            by_domain[domain] += 1

    source_groups = {
        entry.get("source"): entry.get("independence_group")
        for entry in source_entries
        if isinstance(entry, dict)
        and entry.get("source")
        and entry.get("independence_group")
    }

    for source in by_source:
        group = source_groups.get(source)
        if group:
            independent_groups[group].add(source)

    known_independent_groups = {
        group: sorted(sources)
        for group, sources in independent_groups.items()
    }

    existing_conflicts = _as_list(evidence_section.get("conflicts"))

    return {
        "status": "success",
        "assessment_scope": "evidence_inventory_not_clinical_truth",
        "source_retrieval": {
            "registered_source_count": len(source_summary),
            "successful_source_count": successful_sources,
            "sources": source_summary,
        },
        "evidence": {
            "total_records": len(evidence_records),
            "by_source": dict(sorted(by_source.items())),
            "by_evidence_type": dict(sorted(by_type.items())),
            "by_domain": dict(sorted(by_domain.items())),
            "classified_record_count": len(evidence_with_paths) - unclassified_records,
            "unclassified_record_count": unclassified_records,
        },
        "independence": {
            "status": (
                "partially_documented"
                if known_independent_groups
                else "not_assessed"
            ),
            "declared_groups": known_independent_groups,
            "warning": (
                "Sources without an explicit independence_group are not "
                "assumed to be independent."
            ),
        },
        "source_lineage": _build_source_lineage_report(
            entry.get("source") for entry in source_entries
            if isinstance(entry, dict)
        ),
        "normalized_facts": _build_normalized_fact_report(
            evidence_records,
            subject=_record_subject(root),
        ),
        "conflicts": {
            "existing_conflict_count": len(existing_conflicts),
            "existing_conflicts": existing_conflicts,
            "automatic_conflict_detection": "not_performed",
            "eligibility_assessment": "available_as_standalone_function",
            "reason": (
                "Conflict detection requires field identity, comparable "
                "units, population, route, dose, formulation and time context. "
                "Unmatched evidence is not automatically a contradiction."
            ),
        },
        "confidence": {
            "score": None,
            "label": "not_assigned",
            "reason": (
                "A scientific confidence score cannot be justified from API "
                "success counts or raw evidence counts alone."
            ),
        },
    }


__all__ = [
    "collect_evidence_records",
    "classify_evidence_domains",
    "classify_source_lineage",
    "assess_conflict_eligibility",
    "build_evidence_report",
]
