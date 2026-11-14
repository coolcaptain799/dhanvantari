
from engine.ddi_correlator import correlate_ddi_evidence


def _normalize(value):
    if not isinstance(value, str):
        return None

    value = value.strip().casefold()

    return value or None


def _get_evidence_data(record):
    if (
        hasattr(record, "evidence")
        and isinstance(record.evidence, dict)
    ):
        return record.evidence

    if isinstance(record, dict):
        return record

    return None


def _mechanism_key(record):
    data = _get_evidence_data(record)

    if not data:
        return None

    interacting_drug = _normalize(
        data.get("interacting_drug")
    )

    interaction_type = _normalize(
        data.get("interaction_type")
    )

    enzyme = _normalize(
        data.get("enzyme")
    )

    if not all([
        interacting_drug,
        interaction_type,
        enzyme
    ]):
        return None

    return (
        interacting_drug,
        interaction_type,
        enzyme
    )


def _group_evidence(records):
    groups = {}

    for record in records:

        key = _mechanism_key(record)

        if key is None:
            continue

        groups.setdefault(key, []).append(record)

    return groups


def _filter_by_drug(records, interacting_drug):
    if interacting_drug is None:
        return records

    target = _normalize(interacting_drug)

    if target is None:
        return []

    filtered = []

    for record in records:

        data = _get_evidence_data(record)

        if not data:
            continue

        record_drug = _normalize(
            data.get("interacting_drug")
        )

        if record_drug == target:
            filtered.append(record)

    return filtered


def compare_ddi_evidence_sets(
    primary_records,
    secondary_records,
    interacting_drug=None
):
    """
    Compare two collections of CYP DDI mechanism evidence.

    Matching fields:
        - interacting_drug
        - interaction_type
        - enzyme

    Optional filtering:
        - interacting_drug

    Repeated records are grouped by mechanism.

    Missing evidence is reported as unmatched,
    not as contradiction.

    Original evidence objects are preserved.
    """

    if not isinstance(primary_records, list):
        return {
            "status": "error",
            "reason": "primary_records must be a list."
        }

    if not isinstance(secondary_records, list):
        return {
            "status": "error",
            "reason": "secondary_records must be a list."
        }

    if (
        interacting_drug is not None
        and _normalize(interacting_drug) is None
    ):
        return {
            "status": "error",
            "reason": "interacting_drug must be a non-empty string."
        }

    primary_filtered = _filter_by_drug(
        primary_records,
        interacting_drug
    )

    secondary_filtered = _filter_by_drug(
        secondary_records,
        interacting_drug
    )

    primary_groups = _group_evidence(
        primary_filtered
    )

    secondary_groups = _group_evidence(
        secondary_filtered
    )

    concordant = []
    primary_only = []
    secondary_only = []

    for key, primary_group in primary_groups.items():

        if key in secondary_groups:

            secondary_group = secondary_groups[key]

            comparison = correlate_ddi_evidence(
                primary_group[0],
                secondary_group[0]
            )

            concordant.append({
                "interacting_drug": key[0],
                "interaction_type": key[1],
                "enzyme": key[2],
                "result": comparison["result"],
                "primary_records": primary_group,
                "secondary_records": secondary_group,
                "primary_record_count": len(primary_group),
                "secondary_record_count": len(secondary_group)
            })

        else:

            primary_only.append({
                "interacting_drug": key[0],
                "interaction_type": key[1],
                "enzyme": key[2],
                "records": primary_group,
                "record_count": len(primary_group)
            })

    for key, secondary_group in secondary_groups.items():

        if key not in primary_groups:

            secondary_only.append({
                "interacting_drug": key[0],
                "interaction_type": key[1],
                "enzyme": key[2],
                "records": secondary_group,
                "record_count": len(secondary_group)
            })

    return {
        "status": "success",
        "interacting_drug_filter": interacting_drug,
        "comparison_fields": [
            "interacting_drug",
            "interaction_type",
            "enzyme"
        ],
        "concordant_mechanisms": concordant,
        "primary_only_mechanisms": primary_only,
        "secondary_only_mechanisms": secondary_only,
        "summary": {
            "primary_input_records": len(primary_records),
            "secondary_input_records": len(secondary_records),
            "primary_filtered_records": len(primary_filtered),
            "secondary_filtered_records": len(secondary_filtered),
            "primary_unique_mechanisms": len(primary_groups),
            "secondary_unique_mechanisms": len(secondary_groups),
            "direct_concordance": len(concordant),
            "primary_only": len(primary_only),
            "secondary_only": len(secondary_only)
        }
    }


__all__ = [
    "compare_ddi_evidence_sets"
]
