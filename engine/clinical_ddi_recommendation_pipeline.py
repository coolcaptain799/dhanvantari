"""Pair-level openFDA clinical recommendation retrieval and validation.

This module connects the existing recommendation extractors to validated
single-ingredient openFDA labels. It preserves label provenance and applies
the same conservative pair-identity gate used by the DDI correlator.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

from APIs.openfda import get_fda_label_by_generic_name
from engine.clinical_ddi_correlator import correlate_clinical_ddi_evidence
from engine.openfda_clinical_ddi import extract_openfda_clinical_ddi_evidence
from engine.openfda_clinical_ddi_dose_adjustment import (
    extract_openfda_dose_adjustment_evidence,
)
from engine.openfda_clinical_ddi_monitoring import (
    extract_openfda_monitoring_evidence,
)
from engine.openfda_clinical_ddi_recommendations import (
    extract_openfda_clinical_recommendations,
)
from engine.adme_evidence import evidence_to_dict


def _resolved_name(identity: Any, fallback: str) -> str:
    """Use the RxNorm-normalized name when available; otherwise retain input."""
    if isinstance(identity, dict):
        rxnorm = identity.get("rxnorm")
        if isinstance(rxnorm, dict):
            value = rxnorm.get("normalized_name")
            if isinstance(value, str) and value.strip():
                return value.strip()
    return fallback.strip()


def _single_generic_name(raw_record: Any) -> str | None:
    if not isinstance(raw_record, dict):
        return None
    openfda = raw_record.get("openfda")
    if not isinstance(openfda, dict):
        return None
    names = openfda.get("generic_name")
    if isinstance(names, str):
        names = [names]
    if not isinstance(names, list):
        return None
    cleaned = [str(x).strip() for x in names if x and str(x).strip()]
    if len(cleaned) != 1:
        return None
    return cleaned[0]


def _norm(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.casefold()).split())


def _attach_provenance(records: Any, raw_record: dict, label_index: int) -> list:
    """Attach source-label identifiers to every extracted recommendation."""
    if not isinstance(records, list):
        return []
    openfda = raw_record.get("openfda")
    openfda = openfda if isinstance(openfda, dict) else {}
    def first(value):
        if isinstance(value, (list, tuple)):
            return value[0] if value else None
        return value

    provenance = {
        "source": "openFDA",
        "set_id": raw_record.get("set_id") or first(openfda.get("spl_set_id")),
        "effective_time": raw_record.get("effective_time"),
        "version": raw_record.get("version"),
        "label_id": raw_record.get("id"),
        "application_number": first(openfda.get("application_number")),
        "label_generic_name": _single_generic_name(raw_record),
        "label_index": label_index,
    }
    attached = []
    for record in records:
        evidence = getattr(record, "evidence", None)
        if not isinstance(evidence, dict):
            continue
        evidence["source_provenance"] = dict(provenance)
        attached.append(record)
    return attached


def _annotate_duplicates(records_by_type: dict) -> None:
    """Retain duplicate source records while marking repeated recommendations."""
    grouped = {}
    for category, records in records_by_type.items():
        for record in records:
            evidence = getattr(record, "evidence", None)
            if not isinstance(evidence, dict):
                continue
            signature = "|".join((
                category,
                _norm(evidence.get("perpetrator_drug")),
                _norm(evidence.get("affected_drug") or evidence.get("source_query_drug_context")),
                _norm(evidence.get("recommendation")),
                _norm(evidence.get("original_statement")),
            ))
            if signature.strip("|"):
                grouped.setdefault(signature, []).append(evidence)
    for signature, evidence_items in grouped.items():
        if len(evidence_items) < 2:
            continue
        group_id = "openfda-rec-dup-" + hashlib.sha256(
            signature.encode("utf-8")
        ).hexdigest()[:12]
        for evidence in evidence_items:
            evidence["duplicate_group_id"] = group_id
            evidence["duplicate_record_count"] = len(evidence_items)
            evidence["duplicate_handling"] = (
                "source_records_retained; matching recommendation text found "
                "in multiple openFDA label records"
            )


def _serialize(records: list) -> list:
    serialized = []
    for record in records:
        item = evidence_to_dict(record)
        if isinstance(item, dict):
            serialized.append(item)
    return serialized


def _extractor_coverage() -> dict:
    """Expose the deliberately narrow phrase coverage of current extractors."""
    return {
        "avoid_concomitant_use": "Explicit 'Avoid concomitant use of A with B' statements.",
        "dose_adjustment": "Explicit 'Dose/Dosage adjustment of B may be necessary' statements; numeric dose schedules are not inferred.",
        "monitoring": "Currently limited to the implemented fluconazole plus named drug-class monitoring sentence pattern.",
    }


def retrieve_pair_openfda_recommendations(
    identity_resolution: Any,
    perpetrator_drug: str,
    affected_drug: str,
    *,
    label_result: dict | None = None,
) -> dict:
    """Retrieve and pair-validate avoid, dose-adjustment and monitoring evidence.

    ``label_result`` is an injectable source response for deterministic
    integration tests. Production calls retrieve labels from openFDA.
    """
    empty = {
        "avoid_concomitant_use": [],
        "dose_adjustment": [],
        "monitoring": [],
    }
    if not isinstance(identity_resolution, dict):
        return {
            "status": "identity_unavailable",
            "source": "openFDA",
            **empty,
            "evidence_count": 0,
            "extractor_coverage": _extractor_coverage(),
            "interpretation_limit": "No recommendation evidence was accepted because pair identity was unavailable.",
        }

    perpetrator_identity = identity_resolution.get("perpetrator")
    affected_identity = identity_resolution.get("affected")
    if not all(
        isinstance(item, dict) and item.get("ddi_identity_eligible") is True
        for item in (perpetrator_identity, affected_identity)
    ):
        return {
            "status": "blocked_by_identity_gate",
            "source": "openFDA",
            **empty,
            "evidence_count": 0,
            "extractor_coverage": _extractor_coverage(),
            "interpretation_limit": "Recommendation retrieval was skipped because one or both partners failed the DDI identity eligibility gate.",
        }

    canonical_perpetrator = _resolved_name(perpetrator_identity, perpetrator_drug)
    canonical_affected = _resolved_name(affected_identity, affected_drug)

    if label_result is None:
        try:
            label_result = get_fda_label_by_generic_name(
                canonical_perpetrator,
                limit=20,
            )
        except Exception as exc:
            # Provider exceptions may embed request URLs, tokens or response
            # fragments. Keep only the exception class in server-side logs.
            print(f"[Dhanvantari] openFDA recommendation retrieval failed: {type(exc).__name__}")
            label_result = {"status": "error"}

    if not isinstance(label_result, dict) or label_result.get("status") != "success":
        return {
            "status": "source_error",
            "source": "openFDA",
            **empty,
            "evidence_count": 0,
            "extractor_coverage": _extractor_coverage(),
            "source_message": "openFDA label retrieval failed; provider diagnostics were withheld.",
            "interpretation_limit": "No negative interaction conclusion can be drawn from a failed source retrieval.",
        }

    labels = label_result.get("labels")
    if not isinstance(labels, list):
        return {
            "status": "retrieval_incomplete",
            "source": "openFDA",
            **empty,
            "evidence_count": 0,
            "extractor_coverage": _extractor_coverage(),
            "validated_label_count": 0,
            "rejected_label_count": 0,
            "interpretation_limit": "The source response did not contain a valid labels collection; no negative interaction conclusion can be drawn.",
        }

    all_records = {
        "avoid_concomitant_use": [],
        "dose_adjustment": [],
        "monitoring": [],
    }
    validated_label_count = 0
    rejected_label_count = 0

    for label_index, label in enumerate(labels):
        if not isinstance(label, dict):
            rejected_label_count += 1
            continue
        raw_record = label.get("raw_record")
        if not isinstance(raw_record, dict):
            raw_record = label
        label_generic = _single_generic_name(raw_record)
        if not label_generic or _norm(label_generic) != _norm(canonical_perpetrator):
            rejected_label_count += 1
            continue

        validated_label_count += 1
        source_result = extract_openfda_clinical_ddi_evidence(
            raw_record,
            canonical_affected,
        )
        source_records = source_result.get("individual_interactions", [])
        if not isinstance(source_records, list):
            source_records = []

        # The source-entry extractor performs a broad text-presence prefilter.
        # Pair-specific extractors below enforce the exact requested identities.
        avoid = extract_openfda_clinical_recommendations(source_records)
        dose = extract_openfda_dose_adjustment_evidence(source_records)
        monitoring = extract_openfda_monitoring_evidence(source_records)

        all_records["avoid_concomitant_use"].extend(
            _attach_provenance(avoid.get("individual_interactions"), raw_record, label_index)
        )
        all_records["dose_adjustment"].extend(
            _attach_provenance(dose.get("individual_interactions"), raw_record, label_index)
        )
        all_records["monitoring"].extend(
            _attach_provenance(monitoring.get("individual_interactions"), raw_record, label_index)
        )

    if validated_label_count == 0:
        return {
            "status": "no_validated_label",
            "source": "openFDA",
            **empty,
            "extractor_coverage": _extractor_coverage(),
            "validated_label_count": 0,
            "rejected_label_count": rejected_label_count,
            "evidence_count": 0,
            "interpretation_limit": "No validated single-ingredient label was available; this is not evidence that the combination is safe.",
        }

    _annotate_duplicates(all_records)

    # Apply the canonical pair correlator as a final fail-closed check. This
    # prevents a source extractor's broad text match from entering the API.
    correlated = correlate_clinical_ddi_evidence(
        perpetrator_drug=canonical_perpetrator,
        affected_drug=canonical_affected,
        source_result={"individual_interactions": []},
        avoid_result={"individual_interactions": all_records["avoid_concomitant_use"]},
        dose_adjustment_result={"individual_interactions": all_records["dose_adjustment"]},
        monitoring_result={"individual_interactions": all_records["monitoring"]},
        perpetrator_identity=perpetrator_identity,
        affected_identity=affected_identity,
    )

    if correlated.get("status") in {"identity_conflict", "identity_unresolved"}:
        accepted = empty
        status = "blocked_by_identity_gate"
    else:
        accepted = {
            "avoid_concomitant_use": _serialize(
                correlated.get("evidence", {}).get("avoid_concomitant_use", [])
            ),
            "dose_adjustment": _serialize(
                correlated.get("evidence", {}).get("dose_adjustment", [])
            ),
            "monitoring": _serialize(
                correlated.get("evidence", {}).get("monitoring", [])
            ),
        }
        total = sum(len(items) for items in accepted.values())
        status = "recommendations_found" if total else "no_recommendations_identified"

    total = sum(len(items) for items in accepted.values())
    return {
        "status": status,
        "source": "openFDA",
        **accepted,
        "extractor_coverage": _extractor_coverage(),
        "validated_label_count": validated_label_count,
        "rejected_label_count": rejected_label_count,
        "evidence_count": total,
        "identity_status": correlated.get("identity_status"),
        "identity_assessments": correlated.get("identity_assessments"),
        "counts": {
            key: len(value) for key, value in accepted.items()
        },
        "interpretation_limit": (
            "These are explicit statements extracted from validated openFDA label text. "
            "They are source-attributed recommendations, not individualized prescribing "
            "instructions; absence of an extracted recommendation is not proof of safety."
        ),
    }


__all__ = ["retrieve_pair_openfda_recommendations"]
