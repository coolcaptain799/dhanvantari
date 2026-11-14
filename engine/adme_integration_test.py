from engine.adme_aggregator import aggregate_evidence
from engine.adme_correlator import correlate_adme_evidence
from engine.adme_final import build_final_adme
from engine.adme_presenter import present_adme

from engine.pubchem import (
    load_pubchem_adme_json,
    extract_pubchem_adme,
)

from engine.pubchem_mapper import map_pubchem_to_adme
from engine.pubchem_evidence import map_pubchem_to_evidence

from engine.dailymed_mapper import map_dailymed_to_adme
from engine.dailymed_evidence import map_dailymed_to_evidence
from engine.pharmacokinetics import extract_adme_from_sections


def run_adme_integration(
    pubchem_json_path,
    dailymed_result,
):
    """
    Run the complete multi-source ADME pipeline.

    Supports DailyMed input in any of these valid forms:

    1. Raw DailyMed label result containing XML/data.
    2. DailyMed result containing extracted "sections".
    3. Already-extracted pharmacokinetic ADME result.

    Pipeline:
        PubChem
        DailyMed
             |
             v
        Source-specific extraction
             |
             v
        Source evidence
             |
             v
        Field-level aggregation
             |
             v
        Field-level correlation
             |
             v
        Final ADME
             |
             v
        User-facing presentation

    RxNorm identity resolution is intentionally kept outside
    the ADME evidence pipeline.

    DailyMed is an optional evidence source.
    If DailyMed contains no usable pharmacokinetic evidence,
    the pipeline continues using the available PubChem evidence.
    """

    # ============================================================
    # 1. PUBCHEM
    # ============================================================

    pubchem_data = load_pubchem_adme_json(
        pubchem_json_path
    )

    # PubChem JSON files may contain:
    #
    # {
    #     "Record": {
    #         ...
    #     }
    # }
    #
    # The PubChem extractor operates on the inner record.

    if (
        isinstance(pubchem_data, dict)
        and isinstance(pubchem_data.get("Record"), dict)
    ):
        pubchem_record = pubchem_data["Record"]
    else:
        pubchem_record = pubchem_data

    pubchem_result = extract_pubchem_adme(
        pubchem_record
    )

    pubchem_mapped = map_pubchem_to_adme(
        pubchem_result
    )

    pubchem_evidence = map_pubchem_to_evidence(
        pubchem_result,
        pubchem_mapped,
    )

    # ============================================================
    # 2. DAILYMED
    # ============================================================

    dailymed_sections = []
    dailymed_retrieval = {
        "status": "not_provided" if dailymed_result is None else "pending",
        "error": None,
    }

    # ------------------------------------------------------------
    # Case A:
    # Already-extracted DailyMed pharmacokinetic result
    # ------------------------------------------------------------

    if (
        isinstance(dailymed_result, dict)
        and (
            "absorption" in dailymed_result
            or "distribution" in dailymed_result
            or "metabolism" in dailymed_result
            or "elimination" in dailymed_result
        )
        and "sections" not in dailymed_result
    ):
        pharmacokinetics_result = dailymed_result

    else:
        # --------------------------------------------------------
        # Case B:
        # DailyMed result containing extracted sections
        # --------------------------------------------------------

        if isinstance(dailymed_result, dict):
            dailymed_sections = dailymed_result.get(
                "sections",
                []
            )

        if not isinstance(dailymed_sections, list):
            dailymed_sections = []

        # --------------------------------------------------------
        # Case C:
        # Raw DailyMed label result
        # --------------------------------------------------------

        if not dailymed_sections:
            try:
                from APIs.dailymed import extract_spl_sections

                extracted_sections = extract_spl_sections(
                    dailymed_result
                )

                if isinstance(extracted_sections, dict):
                    dailymed_sections = extracted_sections.get(
                        "sections",
                        []
                    )

                if not isinstance(dailymed_sections, list):
                    dailymed_sections = []

                dailymed_retrieval["status"] = (
                    "success" if dailymed_sections else "empty"
                )

            except Exception as exc:
                dailymed_sections = []
                dailymed_retrieval["status"] = "error"
                dailymed_retrieval["error"] = (
                    f"{type(exc).__name__}: {exc}"
                )

        # --------------------------------------------------------
        # Extract pharmacokinetic ADME from sections
        # --------------------------------------------------------

        pharmacokinetics_result = extract_adme_from_sections(
            dailymed_sections
        )

        if not isinstance(
            pharmacokinetics_result,
            dict
        ):
            pharmacokinetics_result = {}

    # ============================================================
    # 3. DAILYMED MAPPING
    # ============================================================

    dailymed_mapped = map_dailymed_to_adme(
        pharmacokinetics_result
    )

    dailymed_evidence = map_dailymed_to_evidence(
        dailymed_mapped,
        sections=dailymed_sections,
    )

    # ============================================================
    # 4. AGGREGATE SOURCE EVIDENCE
    # ============================================================

    aggregated = aggregate_evidence(
        pubchem_evidence,
        dailymed_evidence,
    )

    # ============================================================
    # 5. CORRELATE / DECIDE FIELD-BY-FIELD
    # ============================================================

    correlated = correlate_adme_evidence(
        aggregated
    )

    # ============================================================
    # 6. BUILD FINAL ADME
    # ============================================================

    final_adme = build_final_adme(
        correlated
    )

    # ============================================================
    # 7. PRESENTATION
    # ============================================================

    presentation = present_adme(
        final_adme
    )

    # ============================================================
    # 8. RETURN COMPLETE PIPELINE
    # ============================================================

    if dailymed_retrieval["status"] == "pending":
        dailymed_retrieval["status"] = (
            "success" if dailymed_sections or pharmacokinetics_result else "empty"
        )

    return {
        "dailymed_retrieval": dailymed_retrieval,
        "pubchem_evidence": pubchem_evidence,
        "dailymed_evidence": dailymed_evidence,
        "aggregated": aggregated,
        "correlated": correlated,
        "final_adme": final_adme,
        "presentation": presentation,
    }

def count_evidence(evidence):
    """
    Count non-empty evidence entries.
    """
    return sum(
        1
        for value in evidence.values()
        if value is not None
    )


def count_fields_with_evidence(aggregated):
    """
    Count ADME fields that contain at least one
    evidence candidate.
    """
    return sum(
        1
        for values in aggregated.values()
        if values
    )