"""Conservative DailyMed clinical DDI label retrieval.

This module retrieves and extracts label evidence for a resolved active
ingredient. It deliberately does not turn label co-mentions into a clinical
interaction or calculate severity/risk.
"""

from engine.dailymed_selector import get_daily_med_candidates, _retrieve_candidate
from engine.dailymed_ddi import extract_dailymed_ddi_evidence
from engine.dailymed_clinical_ddi_pk import extract_dailymed_clinical_pk_evidence
from engine.adme_evidence import evidence_to_dict


def retrieve_dailymed_ddi_evidence(
    generic_name,
    max_candidates=10,
    max_pages=2,
    page_size=20,
    pair_partner=None,
):
    """Retrieve DDI sections from validated single-ingredient DailyMed SPLs.

    Candidate labels pass the existing DailyMed selector's structured
    active-ingredient validation before their sections are used. Multiple
    eligible labels are retained because one manufacturer's label may have
    a different evidence footprint from another's.
    """
    if not isinstance(generic_name, str) or not generic_name.strip():
        return {
            "status": "error",
            "source": "DailyMed",
            "generic_name": generic_name,
            "message": "A non-empty generic ingredient name is required.",
            "labels_checked": 0,
            "labels_used": 0,
            "individual_interactions": [],
            "clinical_pk_evidence": [],
            "clinical_pk_evidence_count": 0,
            "sections": [],
            "cyp450_interactions": [],
            "class_level_interactions": [],
            "label_results": [],
        }

    generic_name = generic_name.strip()
    try:
        candidates_result = get_daily_med_candidates(
            generic_name,
            max_pages=max_pages,
            page_size=page_size,
        )
    except Exception as exc:
        return _empty_error(generic_name, str(exc))

    if not isinstance(candidates_result, dict) or candidates_result.get("status") != "success":
        return _empty_error(
            generic_name,
            (candidates_result or {}).get("message", "DailyMed candidate search failed.")
            if isinstance(candidates_result, dict) else "DailyMed candidate search failed.",
            status=(candidates_result or {}).get("status", "source_error")
            if isinstance(candidates_result, dict) else "source_error",
        )

    candidates = candidates_result.get("candidates", [])
    if not isinstance(candidates, list):
        candidates = []

    limit = max(1, int(max_candidates))
    output = _empty_result(generic_name)
    output["candidate_count"] = len(candidates)

    for candidate in candidates:
        if output["labels_checked"] >= limit:
            break
        if not isinstance(candidate, dict) or candidate.get("combination_product"):
            continue

        candidate = dict(candidate)
        candidate["requested_generic_name"] = generic_name
        try:
            retrieved = _retrieve_candidate(candidate)
        except Exception as exc:
            output["labels_checked"] += 1
            output["label_results"].append({
                "setid": candidate.get("setid"),
                "status": "retrieval_error",
                "message": str(exc),
            })
            continue

        output["labels_checked"] += 1
        if not isinstance(retrieved, dict) or retrieved.get("status") != "success":
            output["label_results"].append({
                "setid": candidate.get("setid"),
                "status": retrieved.get("status", "not_retrievable") if isinstance(retrieved, dict) else "invalid_result",
                "message": retrieved.get("message") if isinstance(retrieved, dict) else None,
                "ingredient_validation": (
                    (retrieved.get("candidate") or {}).get("ingredient_validation")
                    if isinstance(retrieved, dict) else None
                ),
            })
            continue

        label = retrieved.get("label") or {}
        sections_result = retrieved.get("sections") or {}
        sections = sections_result.get("sections", []) if isinstance(sections_result, dict) else []
        raw_xml = label.get("data") if isinstance(label, dict) else None
        ddi = extract_dailymed_ddi_evidence(sections, raw_xml=raw_xml)
        metadata = label.get("label_metadata", {}) if isinstance(label, dict) else {}
        selected_candidate = retrieved.get("candidate") or candidate
        clinical_pk = {
            "status": "not_requested",
            "source": "DailyMed",
            "evidence_count": 0,
            "individual_interactions": [],
        }
        if isinstance(pair_partner, str) and pair_partner.strip() and isinstance(raw_xml, str):
            # The existing structured extractor recognizes the explicit
            # abrocitinib concomitant-drug PK table. It only emits a result
            # when the requested partner is present in that table row.
            clinical_pk = extract_dailymed_clinical_pk_evidence(
                raw_xml=raw_xml,
                perpetrator_drug=pair_partner.strip(),
                affected_drug=generic_name,
                setid=(selected_candidate.get("setid") if isinstance(selected_candidate, dict) else None),
                source_url=(label.get("source_url") if isinstance(label, dict) else None),
            )
            if not isinstance(clinical_pk, dict):
                clinical_pk = {
                    "status": "invalid_extractor_result",
                    "source": "DailyMed",
                    "evidence_count": 0,
                    "individual_interactions": [],
                }
        label_summary = {
            "setid": selected_candidate.get("setid"),
            "title": selected_candidate.get("title"),
            "ingredient_validation": selected_candidate.get("ingredient_validation"),
            "active_ingredients": selected_candidate.get("active_ingredients", []),
            "label_metadata": metadata,
            "source_url": label.get("source_url") if isinstance(label, dict) else None,
            "ddi_status": ddi.get("status", "unknown"),
            "ddi_section_count": ddi.get("section_count", 0),
            "individual_interaction_count": len(ddi.get("individual_interactions", [])),
            "cyp450_interaction_count": len(ddi.get("cyp450_interactions", [])),
            "class_level_interaction_count": len(ddi.get("class_level_interactions", [])),
            "clinical_pk_status": clinical_pk.get("status", "unknown"),
            "clinical_pk_evidence_count": clinical_pk.get("evidence_count", 0),
        }
        output["label_results"].append(label_summary)
        output["labels_used"] += 1
        pk_records = clinical_pk.get("individual_interactions", [])
        if isinstance(pk_records, list):
            for record in pk_records:
                output["clinical_pk_evidence"].append(evidence_to_dict(record))

        for key in ("sections", "cyp450_interactions", "individual_interactions", "class_level_interactions"):
            records = ddi.get(key, [])
            if isinstance(records, list):
                output[key].extend(records)

    output["clinical_pk_evidence_count"] = len(output["clinical_pk_evidence"])
    output["ddi_evidence_count"] = (
        len(output["sections"])
        + len(output["cyp450_interactions"])
        + len(output["individual_interactions"])
        + len(output["class_level_interactions"])
    )
    output["evidence_count"] = output["ddi_evidence_count"] + output["clinical_pk_evidence_count"]
    output["status"] = "success" if output["evidence_count"] else (
        "no_ddi_evidence" if output["labels_used"] else "no_validated_label"
    )
    return output


def _empty_result(generic_name):
    return {
        "status": "not_started",
        "source": "DailyMed",
        "generic_name": generic_name,
        "candidate_count": 0,
        "labels_checked": 0,
        "labels_used": 0,
        "evidence_count": 0,
        "ddi_evidence_count": 0,
        "sections": [],
        "cyp450_interactions": [],
        "individual_interactions": [],
        "clinical_pk_evidence": [],
        "clinical_pk_evidence_count": 0,
        "class_level_interactions": [],
        "label_results": [],
        "interpretation_policy": "Source evidence only; no interaction, severity, or clinical risk is inferred from co-mention.",
    }


def _empty_error(generic_name, message, status="source_error"):
    result = _empty_result(generic_name)
    result.update({"status": status, "message": message})
    return result


__all__ = ["retrieve_dailymed_ddi_evidence"]
