"""Evidence-grade regression tests: co-mentions are not pair-specific clinical evidence."""

from engine.clinical_ddi_evidence_confidence import (
    assess_clinical_ddi_evidence_support,
)


def _matched_identity():
    return {
        role: {
            "status": "resolved",
            "ddi_identity_eligible": True,
            "molecular_identity": {"status": "matched"},
        }
        for role in ("perpetrator", "affected")
    }


def test_named_cyp_mechanism_does_not_count_as_pair_specific_clinical_evidence():
    evidence = {
        "evidence_attribution": {
            "partners": {
                "perpetrator": {
                    "evidence": [{
                        "category": "partner_specific_cyp_mechanism",
                        "partner_name_match": True,
                        "statement": "The other medicine is a CYP inhibitor.",
                    }]
                }
            }
        }
    }

    result = assess_clinical_ddi_evidence_support(_matched_identity(), evidence)

    assert result["evidence_support"] == "insufficient"
    assert result["record_counts"]["pair_specific_records"] == 0


def test_named_label_section_co_mention_does_not_count_as_pair_specific_evidence():
    evidence = {
        "evidence_attribution": {
            "partners": {
                "perpetrator": {
                    "evidence": [{
                        "category": "partner_named_in_label_section",
                        "partner_name_match": True,
                        "statement": "The medicine is mentioned in a label section.",
                    }]
                }
            }
        }
    }

    result = assess_clinical_ddi_evidence_support(_matched_identity(), evidence)

    assert result["evidence_support"] == "insufficient"
    assert result["record_counts"]["pair_specific_records"] == 0


def test_traceable_pair_specific_pk_evidence_can_receive_strong_support_grade():
    evidence = {
        "clinical_pk_evidence": {
            "records": [{
                "category": "pair_specific_clinical_pk",
                "perpetrator_drug": "fluconazole",
                "affected_drug": "warfarin",
                "source": "DailyMed",
                "evidence": {
                    "source_provenance": {
                        "source": "DailyMed",
                        "set_id": "example-set-id",
                        "effective_date": "2025-01-01",
                    }
                },
            }]
        }
    }

    result = assess_clinical_ddi_evidence_support(_matched_identity(), evidence)

    assert result["evidence_support"] == "strong"
    assert result["record_counts"]["pair_specific_records"] == 1


def test_pk_category_without_both_named_drugs_is_not_pair_specific():
    evidence = {
        "clinical_pk_evidence": {
            "records": [{
                "category": "pair_specific_clinical_pk",
                "source": "DailyMed",
                "evidence": {
                    "source_provenance": {
                        "source": "DailyMed",
                        "set_id": "example-set-id",
                        "effective_date": "2025-01-01",
                    }
                },
            }]
        }
    }

    result = assess_clinical_ddi_evidence_support(_matched_identity(), evidence)

    assert result["evidence_support"] == "insufficient"
    assert result["record_counts"]["pair_specific_records"] == 0
