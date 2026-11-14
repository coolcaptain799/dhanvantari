import re
from copy import deepcopy

from engine.adme_evidence import create_evidence


SOURCE = "PubChem"
SOURCE_PRIORITY = 2


def _make(value, unit, evidence_type, evidence):
    return create_evidence(
        value=value,
        unit=unit,
        source=SOURCE,
        source_priority=SOURCE_PRIORITY,
        evidence_type=evidence_type,
        evidence=evidence,
    )


def _get_section(mapped, section):
    if not isinstance(mapped, dict):
        return {}

    value = mapped.get(section)
    return value if isinstance(value, dict) else {}


def _as_items(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _source_text(item):
    if isinstance(item, str):
        return item.strip()

    if not isinstance(item, dict):
        return ""

    value = (
        item.get("text")
        or item.get("value")
        or item.get("description")
        or ""
    )

    return str(value).strip()


def _sentences(text):
    if not text:
        return []

    text = re.sub(r"\s+", " ", str(text)).strip()

    if not text:
        return []

    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", text)
        if sentence.strip()
    ]


def _normalize_text(text):
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def _percentage_comparison(text):
    """Return (operator, numeric_value) for a simple percentage limit."""
    normalized = _normalize_text(text)

    patterns = (
        (r"<\s*(\d+(?:\.\d+)?)\s*%", "less_than"),
        (r"\bless than\s+(\d+(?:\.\d+)?)\s*%", "less_than"),
        (r">\s*(\d+(?:\.\d+)?)\s*%", "greater_than"),
        (r"\bgreater than\s+(\d+(?:\.\d+)?)\s*%", "greater_than"),
        (r"<=\s*(\d+(?:\.\d+)?)\s*%", "less_or_equal"),
        (r"\b(?:at most|no more than)\s+(\d+(?:\.\d+)?)\s*%", "less_or_equal"),
        (r">=\s*(\d+(?:\.\d+)?)\s*%", "greater_or_equal"),
        (r"\b(?:at least|no less than)\s+(\d+(?:\.\d+)?)\s*%", "greater_or_equal"),
    )

    for pattern, operator in patterns:
        match = re.search(pattern, normalized)
        if match:
            return operator, float(match.group(1))

    return None


def _contains_evidence_sentence(source_sentence, target_sentence):
    source = _normalize_text(source_sentence)
    target = _normalize_text(target_sentence)

    if not source or not target:
        return False

    # Recognize only equivalent percentage inequalities, e.g.:
    # source: "Less than 5% is excreted ..."
    # target: "<5%"
    # The numeric value and inequality direction must both match.
    source_percentage = _percentage_comparison(source)
    target_percentage = _percentage_comparison(target)

    if (
        source_percentage is not None
        and target_percentage is not None
        and source_percentage == target_percentage
    ):
        return True

    if len(target) >= 8:
        return target in source

    pattern = (
        r"(?<![\w.])"
        + re.escape(target)
        + r"(?![\w.])"
    )

    return re.search(pattern, source, flags=re.IGNORECASE) is not None


def _unique_items(items):
    result = []
    seen = set()

    for item in items:
        if item is None:
            continue

        key = repr(item)

        if key not in seen:
            seen.add(key)
            result.append(item)

    return result


def _collect_references(item):
    if not isinstance(item, dict):
        return [], [], []

    references = _as_items(item.get("references"))
    reference_records = _as_items(item.get("reference_records"))
    reference_numbers = _as_items(item.get("reference_numbers"))

    combined_references = _unique_items(
        references + reference_records
    )

    return (
        deepcopy(combined_references),
        deepcopy(reference_records),
        deepcopy(reference_numbers),
    )


def _match_source_observations(value, source_records):
    """
    Match individual mapped-value sentences against original
    PubChem source records.

    The function preserves each matching source record separately.
    It does not assign a citation merely because a record belongs
    to the same general ADME section.
    """

    if value is None:
        return []

    target_sentences = _sentences(value)

    if not target_sentences:
        return []

    observations = []

    for record in _as_items(source_records):
        source_text = _source_text(record)

        if not source_text:
            continue

        matched_sentences = []

        for source_sentence in _sentences(source_text):
            if any(
                _contains_evidence_sentence(
                    source_sentence,
                    target_sentence,
                )
                for target_sentence in target_sentences
            ):
                matched_sentences.append(source_sentence)

        if not matched_sentences:
            continue

        references, reference_records, reference_numbers = (
            _collect_references(record)
        )

        observations.append({
            "source_name": (
                record.get("name")
                if isinstance(record, dict)
                else None
            ),
            "matched_text": " ".join(
                _unique_items(matched_sentences)
            ),
            "references": references,
            "reference_records": reference_records,
            "reference_numbers": reference_numbers,
        })

    return observations


def _build_provenance(value, section_title, source_records):
    observations = _match_source_observations(
        value,
        source_records,
    )

    if not observations:
        return f"PubChem PUG-View: {section_title}"

    all_references = []
    all_reference_numbers = []
    all_reference_records = []

    for observation in observations:
        all_references.extend(observation["references"])
        all_reference_numbers.extend(
            observation["reference_numbers"]
        )
        all_reference_records.extend(
            observation["reference_records"]
        )

    metadata = {
        "source_description": f"PubChem PUG-View: {section_title}",
        "source_observations": observations,
    }

    if all_references:
        metadata["references"] = _unique_items(all_references)

    if all_reference_numbers:
        metadata["reference_numbers"] = _unique_items(
            all_reference_numbers
        )

    if all_reference_records:
        metadata["reference_records"] = _unique_items(
            all_reference_records
        )

    return metadata


def _add_structured_evidence(
    output,
    field_name,
    value,
    unit,
    section_title,
    source_records=None,
):
    if value is None:
        return

    evidence_metadata = _build_provenance(
        value,
        section_title,
        source_records or [],
    )

    output[field_name] = _make(
        value=value,
        unit=unit,
        evidence_type="curated",
        evidence=evidence_metadata,
    )


def _extract_plasma_protein_binding(text):
    if not text:
        return None, None

    for sentence in _sentences(text):
        lower = sentence.lower()

        if not any(
            keyword in lower
            for keyword in (
                "plasma protein",
                "protein binding",
                "protein-bound",
                "protein bound",
            )
        ):
            continue

        patterns = [
            r"\((\d+(?:\.\d+)?)\s*%\)\s*bound\s+to\s+plasma\s+proteins?",
            r"(\d+(?:\.\d+)?)\s*%\s*bound\s+to\s+plasma\s+proteins?",
            r"(\d+(?:\.\d+)?)\s*%[^.]{0,120}?\bbound\s+to\s+plasma\s+proteins?",
            r"(\d+(?:\.\d+)?)\s*%\s*protein[-\s]?bound",
            r"(\d+(?:\.\d+)?)\s*%\s*plasma\s+protein\s+binding",
        ]

        for pattern in patterns:
            match = re.search(
                pattern,
                sentence,
                flags=re.IGNORECASE,
            )

            if match:
                return f"{match.group(1)}%", "%"

        return sentence, None

    return None, None


def _add_supporting_information(output, pubchem_result):
    supporting_information = pubchem_result.get(
        "supporting_information",
        [],
    )

    for item in _as_items(supporting_information):
        text = _source_text(item)

        if not text:
            continue

        metadata = _build_provenance(
            text,
            "Supporting Information",
            [item],
        )

        binding_value, binding_unit = (
            _extract_plasma_protein_binding(text)
        )

        if binding_value is not None:
            field_name = "distribution.plasma_protein_binding"

            if field_name not in output:
                output[field_name] = _make(
                    value=binding_value,
                    unit=binding_unit,
                    evidence_type="literature",
                    evidence=metadata,
                )

        lower_text = text.lower()

        if "half-life" in lower_text or "half life" in lower_text:
            field_name = "elimination.half_life"

            if field_name not in output:
                focused_sentence = next(
                    (
                        sentence
                        for sentence in _sentences(text)
                        if (
                            "half-life" in sentence.lower()
                            or "half life" in sentence.lower()
                        )
                    ),
                    text,
                )

                output[field_name] = _make(
                    value=focused_sentence,
                    unit=None,
                    evidence_type="literature",
                    evidence=metadata,
                )


def map_pubchem_to_evidence(
    pubchem_result,
    pubchem_mapped,
):
    evidence = {}

    if not isinstance(pubchem_result, dict):
        pubchem_result = {}

    if not isinstance(pubchem_mapped, dict):
        pubchem_mapped = {}

    absorption = _get_section(pubchem_mapped, "absorption")
    distribution = _get_section(pubchem_mapped, "distribution")
    metabolism = _get_section(pubchem_mapped, "metabolism")
    elimination = _get_section(pubchem_mapped, "elimination")

    absorption_sources = pubchem_result.get("absorption", [])

    # Absorption
    _add_structured_evidence(
        evidence,
        "absorption.bioavailability",
        absorption.get("bioavailability"),
        "%",
        "Bioavailability",
        absorption_sources,
    )

    _add_structured_evidence(
        evidence,
        "absorption.tmax",
        absorption.get("tmax"),
        None,
        "Absorption",
        absorption_sources,
    )

    _add_structured_evidence(
        evidence,
        "absorption.cmax",
        absorption.get("cmax"),
        None,
        "Absorption",
        absorption_sources,
    )

    _add_structured_evidence(
        evidence,
        "absorption.food_effect",
        absorption.get("food_effect"),
        None,
        "Food Effect",
        _as_items(absorption_sources)
        + _as_items(
            pubchem_result.get("supporting_information", [])
        ),
    )

    _add_structured_evidence(
        evidence,
        "absorption.absorption_rate_mechanism",
        absorption.get("absorption_rate_mechanism"),
        None,
        "Absorption",
        absorption_sources,
    )

    # Distribution
    supporting_information = pubchem_result.get(
        "supporting_information",
        [],
    )

    volume_sources = pubchem_result.get(
        "volume_of_distribution",
        [],
    )

    distribution_sources = (
        _as_items(volume_sources)
        + _as_items(supporting_information)
    )

    _add_structured_evidence(
        evidence,
        "distribution.plasma_protein_binding",
        distribution.get("plasma_protein_binding"),
        "%",
        "Plasma Protein Binding",
        supporting_information,
    )

    _add_structured_evidence(
        evidence,
        "distribution.volume_of_distribution",
        distribution.get("volume_of_distribution"),
        None,
        "Volume of Distribution",
        volume_sources,
    )

    _add_structured_evidence(
        evidence,
        "distribution.tissue_distribution",
        distribution.get("tissue_distribution"),
        None,
        "Distribution",
        distribution_sources,
    )

    _add_structured_evidence(
        evidence,
        "distribution.bbb_penetration",
        distribution.get("bbb_penetration"),
        None,
        "Blood-Brain Barrier",
        distribution_sources,
    )

    _add_structured_evidence(
        evidence,
        "distribution.other_distribution_information",
        distribution.get("other_distribution_information"),
        None,
        "Distribution",
        distribution_sources,
    )

    # Metabolism
    metabolism_sources = supporting_information

    _add_structured_evidence(
        evidence,
        "metabolism.metabolic_pathways",
        metabolism.get("metabolic_pathways"),
        None,
        "Metabolism",
        metabolism_sources,
    )

    _add_structured_evidence(
        evidence,
        "metabolism.metabolizing_enzymes",
        metabolism.get("metabolizing_enzymes"),
        None,
        "Metabolism",
        metabolism_sources,
    )

    _add_structured_evidence(
        evidence,
        "metabolism.active_metabolites",
        metabolism.get("active_metabolites"),
        None,
        "Metabolism",
        metabolism_sources,
    )

    _add_structured_evidence(
        evidence,
        "metabolism.inactive_metabolites",
        metabolism.get("inactive_metabolites"),
        None,
        "Metabolism",
        metabolism_sources,
    )

    _add_structured_evidence(
        evidence,
        "metabolism.drug_drug_metabolism_interactions",
        metabolism.get("drug_drug_metabolism_interactions"),
        None,
        "Metabolism",
        metabolism_sources,
    )

    # Elimination
    _add_structured_evidence(
        evidence,
        "elimination.half_life",
        elimination.get("half_life"),
        None,
        "Half-life",
        pubchem_result.get("half_life", []),
    )

    _add_structured_evidence(
        evidence,
        "elimination.clearance",
        elimination.get("clearance"),
        None,
        "Clearance",
        pubchem_result.get("clearance", []),
    )

    _add_structured_evidence(
        evidence,
        "elimination.renal_excretion",
        elimination.get("renal_excretion"),
        None,
        "Route of Elimination",
        pubchem_result.get("route_of_elimination", []),
    )

    _add_structured_evidence(
        evidence,
        "elimination.fecal_biliary_excretion",
        elimination.get("fecal_biliary_excretion"),
        None,
        "Route of Elimination",
        pubchem_result.get("route_of_elimination", []),
    )

    _add_structured_evidence(
        evidence,
        "elimination.percent_excreted_unchanged",
        elimination.get("percent_excreted_unchanged"),
        "%",
        "Route of Elimination",
        pubchem_result.get("route_of_elimination", []),
    )

    _add_structured_evidence(
        evidence,
        "elimination.route_of_elimination",
        elimination.get("route_of_elimination"),
        None,
        "Route of Elimination",
        pubchem_result.get("route_of_elimination", []),
    )

    _add_supporting_information(
        evidence,
        pubchem_result,
    )

    return evidence
