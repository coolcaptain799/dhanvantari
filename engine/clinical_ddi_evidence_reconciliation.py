"""Conservative cross-source reconciliation for pair-specific clinical DDI evidence.

The engine preserves source records and reports agreement, disagreement, duplicate
content, chronology and scope limitations. It does not select a clinically
controlling label, calculate interaction risk, or infer that missing evidence means
safe coadministration.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from typing import Any


def _mapping(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _items(value: Any) -> list:
    return value if isinstance(value, list) else []


def _norm(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.casefold()).split())


def _evidence(record: Any) -> dict:
    data = _mapping(record)
    nested = _mapping(data.get("evidence"))
    return nested if nested else data


def _provenance(record: Any) -> dict:
    evidence = _evidence(record)
    return _mapping(evidence.get("source_provenance") or _mapping(record).get("source_provenance"))


def _source(record: Any) -> str:
    data = _mapping(record)
    evidence = _evidence(record)
    provenance = _provenance(record)
    value = provenance.get("source") or evidence.get("source") or data.get("source") or "unknown"
    return str(value).strip() or "unknown"


def _statement(record: Any) -> str:
    data, evidence = _mapping(record), _evidence(record)
    for value in (evidence.get("original_statement"), evidence.get("recommendation"),
                  evidence.get("statement"), data.get("original_statement"),
                  data.get("recommendation"), data.get("statement"), data.get("value")):
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _category(record: Any) -> str:
    data, evidence = _mapping(record), _evidence(record)
    value = (data.get("category") or evidence.get("category") or
             evidence.get("recommendation_type") or data.get("record_type") or "")
    return str(value).strip().casefold()


def _is_pair_specific(record: Any) -> bool:
    category = _category(record)
    if category in {"pair_specific_clinical_pk", "pair_specific_recommendation",
                    "avoid_concomitant_use", "dose_adjustment", "monitoring"}:
        return True
    data, evidence = _mapping(record), _evidence(record)
    return data.get("partner_name_match") is True or evidence.get("partner_name_match") is True


def _identity_gate(identity: Any) -> str:
    identity = _mapping(identity)
    if not identity:
        return "not_assessed"
    states = []
    for role in ("perpetrator", "affected"):
        item = _mapping(identity.get(role))
        if not item:
            return "not_assessed"
        molecular = _mapping(item.get("molecular_identity"))
        if item.get("status") == "identity_conflict" or molecular.get("status") == "mismatch":
            return "conflict"
        if item.get("ddi_identity_eligible") is not True:
            return "ineligible"
        states.append(molecular.get("status"))
    return "matched" if all(x == "matched" for x in states) else "inconclusive"


def _collect(dailymed: Any, recommendations: Any) -> list:
    dailymed, recommendations = _mapping(dailymed), _mapping(recommendations)
    records = []
    pk = _mapping(dailymed.get("clinical_pk_evidence"))
    records.extend(_items(pk.get("records")))
    attribution = _mapping(dailymed.get("evidence_attribution"))
    attributed_pk = _mapping(attribution.get("clinical_pk_evidence"))
    records.extend(_items(attributed_pk.get("evidence")))
    for category in ("avoid_concomitant_use", "dose_adjustment", "monitoring"):
        records.extend(_items(recommendations.get(category)))
    return records


def _semantic_kind(record: Any) -> str:
    statement = _statement(record)
    category = _category(record)
    if category == "avoid_concomitant_use" or re.search(
        r"\b(avoid|contraindicated|do not use|should not be coadministered|not recommended)\b", statement, re.I
    ):
        return "avoid_or_contraindicated"
    if re.search(
        r"\b(no dose adjustment (?:is )?necessary|does not require dose adjustment|may be coadministered|can be coadministered|may be used concomitantly)\b",
        statement, re.I
    ):
        return "explicit_permissive_or_no_adjustment"
    if category == "dose_adjustment" or re.search(r"\b(dose|dosage) adjustment\b", statement, re.I):
        return "dose_adjustment"
    if category == "monitoring" or re.search(r"\b(monitor|monitoring|measure|assess)\b", statement, re.I):
        return "monitoring"
    if category == "pair_specific_clinical_pk":
        return "pair_specific_pk_measurement"
    return "informational_or_unclassified"


def _date_value(record: Any) -> str | None:
    provenance = _provenance(record)
    value = (provenance.get("effective_date") or provenance.get("effective_time") or
             provenance.get("spl_effective_time") or provenance.get("version_date"))
    if not value:
        return None
    raw = str(value).strip()
    # openFDA effective_time commonly uses YYYYMMDD; retain raw value while
    # normalizing a valid calendar date for comparisons.
    candidate = raw[:10].replace("-", "")
    if len(candidate) >= 8 and candidate[:8].isdigit():
        try:
            return date(int(candidate[:4]), int(candidate[4:6]), int(candidate[6:8])).isoformat()
        except ValueError:
            return raw
    return raw


def _locator(record: Any) -> str | None:
    provenance = _provenance(record)
    for key in ("set_id", "spl_set_id", "document_id", "label_id", "source_url", "url"):
        value = provenance.get(key)
        if value:
            return str(value)
    return None


def _scope(record: Any) -> dict:
    evidence, provenance = _evidence(record), _provenance(record)
    return {
        "section": evidence.get("section") or provenance.get("section"),
        "dose_context": evidence.get("dose") or evidence.get("dosage") or evidence.get("dose_context"),
        "route": evidence.get("route") or evidence.get("route_of_administration"),
        "formulation": evidence.get("formulation") or evidence.get("dosage_form"),
        "population": evidence.get("population") or evidence.get("patient_population"),
        "indication": evidence.get("indication"),
    }


def _compare_scope(left: dict, right: dict) -> dict:
    """Compare only explicitly supplied scope dimensions; missing is unknown."""
    compared, different, matching = [], [], []
    for key in ("dose_context", "route", "formulation", "population", "indication"):
        a, b = left.get(key), right.get(key)
        if a in (None, "") or b in (None, ""):
            continue
        compared.append(key)
        if _norm(str(a)) == _norm(str(b)):
            matching.append(key)
        else:
            different.append(key)
    return {
        "status": "mismatch" if different else ("aligned_on_reported_dimensions" if compared else "unknown_or_incomplete"),
        "compared_dimensions": compared,
        "matching_dimensions": matching,
        "different_dimensions": different,
    }


def reconcile_clinical_ddi_evidence(identity_resolution: Any, dailymed_evidence: Any = None,
                                    clinical_recommendations: Any = None) -> dict:
    """Reconcile pair-specific DailyMed/openFDA records without choosing a winner."""
    gate = _identity_gate(identity_resolution)
    if gate in {"not_assessed", "ineligible", "conflict"}:
        return {
            "status": "blocked_by_identity_gate", "identity_status": gate,
            "record_count": 0, "records": [], "duplicate_groups": [],
            "disagreements": [], "chronology": [],
            "interpretation_limit": "Cross-source reconciliation was not performed because pair identity was unavailable, ineligible, or conflicting.",
        }

    all_records = _collect(dailymed_evidence, clinical_recommendations)
    pair_records = [record for record in all_records if _is_pair_specific(record)]
    normalized = []
    for index, record in enumerate(pair_records):
        provenance = _provenance(record)
        statement = _statement(record)
        normalized.append({
            "record_index": index,
            "source": _source(record),
            "source_locator": _locator(record),
            "version": provenance.get("version") or provenance.get("spl_version"),
            "effective_date": _date_value(record),
            "semantic_kind": _semantic_kind(record),
            "statement": statement or None,
            "statement_fingerprint": hashlib.sha256(_norm(statement).encode("utf-8")).hexdigest()[:16] if statement else None,
            "scope": _scope(record),
            "duplicate_group_id": _mapping(record).get("duplicate_group_id") or _evidence(record).get("duplicate_group_id"),
            "original_record": record,
        })

    # Exact normalized statement repeats are grouped, but never discarded.
    fingerprints: dict[str, list] = {}
    for item in normalized:
        fingerprint = item.get("statement_fingerprint")
        if fingerprint:
            fingerprints.setdefault(fingerprint, []).append(item)
    duplicate_groups = []
    for fingerprint, group in fingerprints.items():
        if len(group) < 2:
            continue
        duplicate_groups.append({
            "group_id": "ddi-content-dup-" + fingerprint,
            "record_indices": [item["record_index"] for item in group],
            "source_families": sorted({item["source"] for item in group}),
            "source_locators": sorted({item["source_locator"] for item in group if item["source_locator"]}),
            "independent_confirmation_count": 1,
            "handling": "Exact normalized statement repeated; records retained and not counted as independent confirmations without distinct underlying evidence review.",
        })

    # A true direct contradiction requires explicit avoid and explicit permissive
    # language. Monitoring or dose adjustment alone is management divergence.
    avoid = [x for x in normalized if x["semantic_kind"] == "avoid_or_contraindicated"]
    permissive = [x for x in normalized if x["semantic_kind"] == "explicit_permissive_or_no_adjustment"]
    disagreements = []
    if avoid and permissive:
        pair_comparisons = []
        for avoid_record in avoid:
            for permissive_record in permissive:
                same_locator = (
                    avoid_record["source"] == permissive_record["source"]
                    and avoid_record["source_locator"]
                    and avoid_record["source_locator"] == permissive_record["source_locator"]
                )
                scope_comparison = _compare_scope(avoid_record["scope"], permissive_record["scope"])
                dates = (avoid_record["effective_date"], permissive_record["effective_date"])
                temporal_relation = (
                    "same_effective_date" if dates[0] and dates[1] and dates[0] == dates[1]
                    else "different_effective_dates" if dates[0] and dates[1]
                    else "date_comparison_unavailable"
                )
                pair_comparisons.append({
                    "avoid_record_index": avoid_record["record_index"],
                    "permissive_record_index": permissive_record["record_index"],
                    "same_source_label_locator": bool(same_locator),
                    "scope_comparison": scope_comparison,
                    "temporal_relation": temporal_relation,
                })
        has_scope_mismatch = any(
            item["scope_comparison"]["status"] == "mismatch" for item in pair_comparisons
        )
        same_locator_conflict = any(item["same_source_label_locator"] for item in pair_comparisons)
        disagreements.append({
            "type": "direct_management_statement_conflict",
            "classification": (
                "scope_mismatch_requires_context_review" if has_scope_mismatch
                else "same_label_conflict" if same_locator_conflict
                else "cross_record_conflict"
            ),
            "avoid_record_indices": [x["record_index"] for x in avoid],
            "permissive_record_indices": [x["record_index"] for x in permissive],
            "pair_comparisons": pair_comparisons,
            "resolution": "unresolved",
            "interpretation_limit": "Explicit avoid-use and permissive/no-adjustment statements coexist. Review dose, route, formulation, population, indication, label version and source context; the engine does not select a controlling statement.",
        })

    management = [x for x in normalized if x["semantic_kind"] in {"monitoring", "dose_adjustment"}]
    management_divergence = []
    if avoid and management and not disagreements:
        management_divergence.append({
            "type": "management_strategy_difference",
            "classification": "not_automatically_a_contradiction",
            "avoid_record_indices": [x["record_index"] for x in avoid],
            "management_record_indices": [x["record_index"] for x in management],
            "interpretation_limit": "Avoidance and monitoring/dose-adjustment language may reflect different contexts or label scopes; manual source review is required before treating them as contradictory.",
        })

    dated = [x for x in normalized if x["effective_date"]]
    chronology = sorted(
        [{"record_index": x["record_index"], "source": x["source"], "source_locator": x["source_locator"],
          "effective_date": x["effective_date"], "version": x["version"]} for x in dated],
        key=lambda x: (x["effective_date"], x["source"], x["record_index"]),
    )
    date_spread = len({x["effective_date"] for x in chronology}) > 1
    if gate == "inconclusive":
        status = "identity_inconclusive"
    elif disagreements:
        status = "unresolved_disagreement"
    elif not normalized:
        status = "no_pair_specific_evidence"
    elif len({x["source"] for x in normalized}) > 1:
        status = "multi_source_evidence_reconciled_with_limits"
    else:
        status = "single_source_evidence_reviewed"

    return {
        "status": status,
        "identity_status": gate,
        "record_count": len(normalized),
        "source_families": sorted({x["source"] for x in normalized}),
        "records": normalized,
        "duplicate_groups": duplicate_groups,
        "disagreements": disagreements,
        "management_divergence": management_divergence,
        "chronology": chronology,
        "chronology_has_multiple_dates": date_spread,
        "scope_review_required": bool(disagreements or management_divergence or gate == "inconclusive"),
        "interpretation_limit": (
            "Reconciliation preserves pair-specific source statements and highlights exact text repeats, explicit management conflicts, management-strategy differences and label chronology. It does not establish clinical truth, source authority, DDI probability, severity, or patient-specific risk. Different source records may share an underlying label; source count is not proof of independent evidence."
        ),
    }


__all__ = ["reconcile_clinical_ddi_evidence"]
