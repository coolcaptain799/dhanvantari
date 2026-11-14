
def _normalize_name(value):
    if not isinstance(value, str):
        return None

    value = value.strip().casefold()

    return value or None


def _get_records(result):
    if not isinstance(result, dict):
        return []

    records = result.get("individual_interactions", [])

    return records if isinstance(records, list) else []


def _matches_drug_pair(
    record,
    perpetrator_drug,
    affected_drug
):
    if not hasattr(record, "evidence"):
        return False

    evidence = record.evidence

    if not isinstance(evidence, dict):
        return False

    record_perpetrator = _normalize_name(
        evidence.get("perpetrator_drug")
    )

    record_affected = _normalize_name(
        evidence.get("affected_drug")
    )

    # Class-level monitoring evidence retains its
    # individual-drug query context separately.
    if record_affected is None:
        record_affected = _normalize_name(
            evidence.get("source_query_drug_context")
        )

    return (
        record_perpetrator == _normalize_name(perpetrator_drug)
        and record_affected == _normalize_name(affected_drug)
    )


def _matches_perpetrator_mechanism(
    record,
    perpetrator_drug
):
    if not hasattr(record, "evidence"):
        return False

    evidence = record.evidence

    if not isinstance(evidence, dict):
        return False

    record_perpetrator = _normalize_name(
        evidence.get("interacting_drug")
    )

    enzyme = _normalize_name(
        evidence.get("enzyme")
    )

    interaction_type = _normalize_name(
        evidence.get("interaction_type")
    )

    return (
        record_perpetrator == _normalize_name(perpetrator_drug)
        and enzyme is not None
        and interaction_type == "inhibitor"
    )


def _ddi_identity_assessment(identity):
    """Classify a DDI partner identity without conflating resolution and structure."""
    if not isinstance(identity, dict):
        return "not_assessed"

    molecular = identity.get("molecular_identity")
    molecular_status = (
        molecular.get("status")
        if isinstance(molecular, dict)
        else None
    )

    if identity.get("status") == "identity_conflict" or molecular_status == "mismatch":
        return "mismatch"

    if identity.get("ddi_identity_eligible") is False:
        return "unresolved"

    if molecular_status == "matched":
        return "matched"

    # RxNorm/name-level resolution can be usable for terminology while
    # cross-source structural agreement remains unproven.
    return "inconclusive"


def _identity_gate_result(perpetrator_identity, affected_identity):
    """Return the pair-level identity gate and transparent assessment labels."""
    assessments = {
        "perpetrator": _ddi_identity_assessment(perpetrator_identity),
        "affected": _ddi_identity_assessment(affected_identity),
    }

    if "mismatch" in assessments.values():
        return "identity_conflict", assessments

    if "unresolved" in assessments.values():
        return "identity_unresolved", assessments

    if "inconclusive" in assessments.values():
        return "identity_inconclusive", assessments

    if "not_assessed" in assessments.values():
        return "identity_not_fully_assessed", assessments

    return "structurally_matched", assessments


def correlate_clinical_ddi_evidence(
    perpetrator_drug,
    affected_drug,
    source_result,
    pk_result=None,
    avoid_result=None,
    dose_adjustment_result=None,
    monitoring_result=None,
    mechanism_result=None,
    perpetrator_identity=None,
    affected_identity=None
):
    """
    Assemble clinical DDI evidence into one drug-pair profile.

    Pair-specific clinical evidence and perpetrator-level
    mechanism evidence are maintained separately.

    Original ADMEEvidence objects and provenance are preserved.

    This function does not calculate severity or clinical risk.
    """

    if not perpetrator_drug or not affected_drug:
        return {
            "status": "error",
            "reason": "Both drug identities are required."
        }

    if not isinstance(source_result, dict):
        return {
            "status": "error",
            "reason": "A valid source_result is required."
        }

    identity_gate = None
    identity_assessments = None

    # Identity gating is opt-in for backward compatibility. When supplied,
    # structural conflicts and unresolved partners cannot enter trusted DDI
    # evidence. Inconclusive structural comparison is retained but labelled.
    if perpetrator_identity is not None or affected_identity is not None:
        identity_gate, identity_assessments = _identity_gate_result(
            perpetrator_identity,
            affected_identity,
        )

        if identity_gate in {"identity_conflict", "identity_unresolved"}:
            raw_categories = {
                "source_entries": source_result,
                "pk_outcomes": pk_result,
                "avoid_concomitant_use": avoid_result,
                "dose_adjustment": dose_adjustment_result,
                "monitoring": monitoring_result,
                "perpetrator_mechanism": mechanism_result,
            }
            return {
                "status": identity_gate,
                "perpetrator_drug": perpetrator_drug,
                "affected_drug": affected_drug,
                "identity_assessments": identity_assessments,
                "evidence": {key: [] for key in raw_categories},
                "counts": {key: 0 for key in raw_categories},
                "rejected_records": {
                    key: len(_get_records(value))
                    for key, value in raw_categories.items()
                },
                "rejected_evidence": raw_categories,
                "total_evidence": 0,
                "message": (
                    "DDI evidence was retained for audit but excluded from "
                    "the trusted profile because partner identity is conflicting "
                    "or unresolved."
                ),
            }

    pair_categories = {
        "source_entries": source_result,
        "pk_outcomes": pk_result,
        "avoid_concomitant_use": avoid_result,
        "dose_adjustment": dose_adjustment_result,
        "monitoring": monitoring_result
    }

    profile = {
        "perpetrator_drug": perpetrator_drug,
        "affected_drug": affected_drug,
        "evidence": {},
        "counts": {},
        "rejected_records": {},
        "mechanism_scope": "perpetrator_level"
    }

    if identity_gate is not None:
        profile["identity_status"] = identity_gate
        profile["identity_assessments"] = identity_assessments
        profile["structural_identity_verified"] = (
            identity_gate == "structurally_matched"
        )

    pair_evidence_total = 0

    for category, result in pair_categories.items():

        accepted = []
        rejected = 0

        for record in _get_records(result):

            if _matches_drug_pair(
                record,
                perpetrator_drug,
                affected_drug
            ):
                accepted.append(record)
            else:
                rejected += 1

        profile["evidence"][category] = accepted
        profile["counts"][category] = len(accepted)
        profile["rejected_records"][category] = rejected

        pair_evidence_total += len(accepted)

    # CYP mechanism evidence is matched to the perpetrator,
    # not to the affected drug.
    mechanism_accepted = []
    mechanism_rejected = 0

    for record in _get_records(mechanism_result):

        if _matches_perpetrator_mechanism(
            record,
            perpetrator_drug
        ):
            mechanism_accepted.append(record)
        else:
            mechanism_rejected += 1

    profile["evidence"]["perpetrator_mechanism"] = (
        mechanism_accepted
    )

    profile["counts"]["perpetrator_mechanism"] = (
        len(mechanism_accepted)
    )

    profile["rejected_records"]["perpetrator_mechanism"] = (
        mechanism_rejected
    )

    profile["pair_evidence_total"] = pair_evidence_total

    profile["total_evidence"] = (
        pair_evidence_total + len(mechanism_accepted)
    )

    profile["status"] = (
        "success"
        if profile["total_evidence"] > 0
        else "no_matching_evidence"
    )

    return profile


def resolve_and_correlate_clinical_ddi_evidence(
    perpetrator_drug,
    affected_drug,
    source_result,
    pk_result=None,
    avoid_result=None,
    dose_adjustment_result=None,
    monitoring_result=None,
    mechanism_result=None,
):
    """Resolve both DDI partners, then enforce identity during evidence assembly."""
    if not perpetrator_drug or not affected_drug:
        return {"status": "error", "reason": "Both drug identities are required."}

    # Local import avoids a module-level dependency cycle.
    from engine.ddi_identity import resolve_ddi_identity

    try:
        perpetrator_identity = resolve_ddi_identity(perpetrator_drug)
    except Exception as exc:
        perpetrator_identity = {
            "status": "unresolved",
            "ddi_identity_eligible": False,
            "molecular_identity": {"status": "inconclusive"},
            "message": "Identity resolution failed; provider diagnostics were withheld.",
        }

    try:
        affected_identity = resolve_ddi_identity(affected_drug)
    except Exception as exc:
        affected_identity = {
            "status": "unresolved",
            "ddi_identity_eligible": False,
            "molecular_identity": {"status": "inconclusive"},
            "message": "Identity resolution failed; provider diagnostics were withheld.",
        }

    result = correlate_clinical_ddi_evidence(
        perpetrator_drug=perpetrator_drug,
        affected_drug=affected_drug,
        source_result=source_result,
        pk_result=pk_result,
        avoid_result=avoid_result,
        dose_adjustment_result=dose_adjustment_result,
        monitoring_result=monitoring_result,
        mechanism_result=mechanism_result,
        perpetrator_identity=perpetrator_identity,
        affected_identity=affected_identity,
    )
    result["identity_resolution"] = {
        "perpetrator": perpetrator_identity,
        "affected": affected_identity,
    }
    return result


__all__ = [
    "correlate_clinical_ddi_evidence",
    "resolve_and_correlate_clinical_ddi_evidence",
]
