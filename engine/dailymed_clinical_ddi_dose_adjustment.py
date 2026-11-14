
from engine.adme_evidence import ADMEEvidence


SOURCE = "DailyMed"
SOURCE_PRIORITY = 2
EVIDENCE_TYPE = "dose_adjustment_recommendation"


def extract_dailymed_dose_adjustment_evidence(
    sections,
    mechanism_result,
    perpetrator_drug,
    affected_drug,
    setid=None
):
    """
    Extract explicit DailyMed dose-adjustment recommendations.

    A pair-specific recommendation is generated only when
    the supplied mechanism evidence identifies the requested
    perpetrator as a strong CYP2C19 inhibitor.

    The complete regulatory section is retained.
    """

    if not isinstance(sections, list):
        return {
            "status": "error",
            "reason": "sections must be a list.",
            "individual_interactions": [],
            "evidence_count": 0
        }

    if not isinstance(mechanism_result, dict):
        return {
            "status": "error",
            "reason": "mechanism_result must be a dictionary.",
            "individual_interactions": [],
            "evidence_count": 0
        }

    if not perpetrator_drug or not affected_drug:
        return {
            "status": "error",
            "reason": "Both drug identities are required.",
            "individual_interactions": [],
            "evidence_count": 0
        }

    # ---------------------------------------------------------
    # VERIFY STRONG CYP2C19 INHIBITOR EVIDENCE
    # ---------------------------------------------------------

    mechanism_records = mechanism_result.get(
        "individual_interactions",
        []
    )

    if not isinstance(mechanism_records, list):
        mechanism_records = []

    matching_mechanisms = []

    for record in mechanism_records:

        evidence = getattr(record, "evidence", None)

        if not isinstance(evidence, dict):
            continue

        if (
            str(evidence.get("perpetrator_drug", "")).casefold()
            != perpetrator_drug.casefold()
        ):
            continue

        if (
            str(evidence.get("enzyme", "")).upper()
            != "CYP2C19"
        ):
            continue

        if (
            str(evidence.get("interaction_type", "")).casefold()
            != "inhibitor"
        ):
            continue

        if (
            str(evidence.get("inhibitor_strength", "")).casefold()
            != "strong"
        ):
            continue

        matching_mechanisms.append(record)

    if not matching_mechanisms:
        return {
            "status": "no_matching_mechanism",
            "source": SOURCE,
            "evidence_count": 0,
            "individual_interactions": []
        }

    # ---------------------------------------------------------
    # FIND THE EXPLICIT DOSAGE MODIFICATION SECTION
    # ---------------------------------------------------------

    matching_sections = []

    for section in sections:

        if not isinstance(section, dict):
            continue

        title = str(section.get("title", "")).strip()
        text = str(section.get("text", "")).strip()

        if (
            title.startswith("2.5 ")
            and "Dosage Modifications for Strong CYP2C19 Inhibitors"
            in title
            and text
        ):
            matching_sections.append({
                "title": title,
                "text": text
            })

    if len(matching_sections) != 1:
        return {
            "status": (
                "ambiguous_section"
                if len(matching_sections) > 1
                else "no_matching_section"
            ),
            "source": SOURCE,
            "evidence_count": 0,
            "individual_interactions": []
        }

    section = matching_sections[0]
    original_statement = section["text"]

    # ---------------------------------------------------------
    # VERIFY THE REQUIRED REGULATORY STATEMENTS
    # ---------------------------------------------------------

    required_phrases = [
        "reduce the dosage of CIBINQO to 50 mg once daily",
        "consider increasing the dosage to 100 mg once daily",
        "Discontinue therapy if inadequate response",
        "Dosage modification is not required"
    ]

    if not all(
        phrase.casefold() in original_statement.casefold()
        for phrase in required_phrases
    ):
        return {
            "status": "incomplete_recommendation_context",
            "source": SOURCE,
            "evidence_count": 0,
            "individual_interactions": []
        }

    # ---------------------------------------------------------
    # CONSTRUCT PAIR-SPECIFIC REGULATORY EVIDENCE
    # ---------------------------------------------------------

    evidence = {
        "source": SOURCE,
        "section": section["title"],
        "perpetrator_drug": perpetrator_drug,
        "affected_drug": affected_drug,
        "recommendation_type": "dose_adjustment",
        "recommendation": original_statement,
        "dose_value": None,
        "dose_unit": "mg",
        "dose_steps": [
            {
                "condition": "Concomitant strong CYP2C19 inhibitor",
                "action": "reduce",
                "dose": 50,
                "frequency": "once daily"
            },
            {
                "condition": (
                    "Adequate response not achieved at 50 mg daily"
                ),
                "action": "consider_increasing",
                "dose": 100,
                "frequency": "once daily"
            },
            {
                "condition": (
                    "Inadequate response after increase to 100 mg"
                ),
                "action": "discontinue"
            }
        ],
        "moderate_inhibitor_exception": (
            "Dosage modification is not required in patients "
            "taking moderate inhibitors of CYP2C19."
        ),
        "mechanism_basis": {
            "enzyme": "CYP2C19",
            "interaction_type": "inhibitor",
            "inhibitor_strength": "strong"
        },
        "original_statement": original_statement
    }

    if setid:
        evidence["setid"] = setid

    record = ADMEEvidence(
        value=original_statement,
        unit=None,
        source=SOURCE,
        source_priority=SOURCE_PRIORITY,
        evidence_type=EVIDENCE_TYPE,
        evidence=evidence
    )

    return {
        "status": "success",
        "source": SOURCE,
        "evidence_count": 1,
        "individual_interactions": [record]
    }


__all__ = [
    "extract_dailymed_dose_adjustment_evidence"
]
