"""
DailyMed -> ADME mapper.

Converts the output of the DailyMed pharmacokinetic extractor
into the frozen 21-field ADME structure.

Also converts mapped DailyMed ADME values into ADMEEvidence
objects for the multi-source evidence pipeline.

Important:
The pharmacokinetics extractor uses source-specific names such as
"time_to_peak_concentration". This mapper translates those names
into the frozen ADME schema name "tmax".

The mapper does not invent information.

If DailyMed does not provide a value, the corresponding ADME
field remains empty.
"""

from engine.adme_schema import get_empty_adme
from engine.adme_evidence import ADMEEvidence


def _as_list(value):
    """
    Normalize a value to a list.

    The frozen ADME schema expects list-valued fields for
    pathways, enzymes, metabolites, and interactions.
    """

    if value is None:
        return []

    if isinstance(value, list):
        return value

    return [value]


def map_dailymed_to_adme(dailymed_result):
    """
    Map DailyMed pharmacokinetic extraction into the
    frozen 21-field ADME structure.

    Parameters
    ----------
    dailymed_result : dict
        Output from extract_adme_from_sections().

    Returns
    -------
    dict
        Frozen ADME structure containing only information
        actually extracted from DailyMed.
    """

    adme = get_empty_adme()

    if not isinstance(dailymed_result, dict):
        return adme

    absorption = dailymed_result.get("absorption") or {}
    distribution = dailymed_result.get("distribution") or {}
    metabolism = dailymed_result.get("metabolism") or {}
    elimination = dailymed_result.get("elimination") or {}

    # =========================================================
    # ABSORPTION
    # =========================================================

    adme["absorption"]["bioavailability"] = absorption.get(
        "bioavailability"
    )

    adme["absorption"]["tmax"] = absorption.get(
        "time_to_peak_concentration"
    )

    # Do not infer Cmax.
    adme["absorption"]["cmax"] = absorption.get(
        "cmax"
    )

    adme["absorption"]["food_effect"] = absorption.get(
        "food_effect"
    )

    # Do not infer absorption-rate mechanism.
    adme["absorption"]["absorption_rate_mechanism"] = (
        absorption.get("absorption_rate_mechanism")
    )

    # =========================================================
    # DISTRIBUTION
    # =========================================================

    adme["distribution"]["plasma_protein_binding"] = (
        distribution.get("plasma_protein_binding")
    )

    adme["distribution"]["volume_of_distribution"] = (
        distribution.get("volume_of_distribution")
    )

    adme["distribution"]["tissue_distribution"] = (
        distribution.get("tissue_distribution")
    )

    adme["distribution"]["bbb_penetration"] = (
        distribution.get("bbb_penetration")
    )

    adme["distribution"]["other_distribution_information"] = (
        distribution.get("other_information")
    )

    # =========================================================
    # METABOLISM
    # =========================================================

    adme["metabolism"]["metabolic_pathways"] = _as_list(
        metabolism.get("metabolic_pathways")
    )

    adme["metabolism"]["metabolizing_enzymes"] = _as_list(
        metabolism.get("metabolizing_enzymes")
    )

    # Generic metabolites are not automatically classified
    # as active or inactive.
    adme["metabolism"]["active_metabolites"] = []

    adme["metabolism"]["inactive_metabolites"] = []

    adme["metabolism"]["drug_drug_metabolism_interactions"] = (
        _as_list(
            metabolism.get(
                "drug_drug_metabolism_interactions"
            )
        )
    )

    # =========================================================
    # ELIMINATION
    # =========================================================

    adme["elimination"]["half_life"] = (
        elimination.get("half_life")
    )

    adme["elimination"]["clearance"] = (
        elimination.get("clearance")
    )

    adme["elimination"]["renal_excretion"] = (
        elimination.get("renal_excretion")
    )

    adme["elimination"]["fecal_biliary_excretion"] = (
        elimination.get("fecal_biliary_excretion")
        or elimination.get("fecal_excretion")
    )

    adme["elimination"]["percent_excreted_unchanged"] = (
        elimination.get("fraction_excreted_unchanged")
        or elimination.get("percent_excreted_unchanged")
    )

    adme["elimination"]["route_of_elimination"] = (
        elimination.get("route_of_elimination")
    )

    return adme


def _split_evidence_sentences(text):
    """Split label text while preserving the original sentence wording."""
    import re

    cleaned = " ".join(str(text or "").split())
    if not cleaned:
        return []

    return [
        part.strip()
        for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", cleaned)
        if part.strip()
    ]


def _field_evidence_terms(field_name):
    """Return conservative terms for matching evidence to an ADME field."""
    field = str(field_name or "").lower()

    if field.startswith("absorption."):
        return (
            "absorption", "bioavailability", "plasma concentration",
            "peak concentration", "maximum concentration", "cmax", "tmax",
            "infusion", "food effect", "absorbed",
        )
    if field.startswith("distribution."):
        return (
            "distribution", "distributed", "protein binding",
            "volume of distribution", "plasma protein", "tissue",
        )
    if field.startswith("metabolism."):
        return (
            "metabol", "glucuron", "sulfate", "sulfation", "oxidation",
            "glutathione", "cyp", "enzyme", "conjugation",
        )
    if field.startswith("elimination.") or field.startswith("excretion."):
        return (
            "eliminat", "excret", "clearance", "half-life", "half life",
            "renal", "urine", "feces", "faeces", "bile", "biliary",
        )
    return ()


def _get_evidence_text(field_name, value, sections=None):
    """Return only source sentence(s) that support this ADME value.

    The former implementation attached the complete Clinical Pharmacology
    section to every field. That caused unrelated route statements elsewhere
    in the section to leak into individual evidence records.
    """
    source_text = None
    section_title = None

    if sections:
        candidates = []
        for section in sections:
            if not isinstance(section, dict):
                continue
            title = str(section.get("title", "")).strip()
            text = section.get("text")
            if not isinstance(text, str) or not text.strip():
                continue
            title_lower = title.lower()
            if title_lower == "pharmacokinetics":
                candidates.insert(0, (title, text))
            elif "clinical pharmacology" in title_lower:
                candidates.append((title, text))

        if candidates:
            section_title, source_text = candidates[0]

    sentences = _split_evidence_sentences(source_text)
    if not sentences:
        if isinstance(value, list):
            return ". ".join(str(item).strip() for item in value if str(item).strip())
        return str(value)

    values = value if isinstance(value, list) else [value]
    normalized_values = [
        " ".join(str(item).lower().split())
        for item in values
        if item is not None and str(item).strip()
    ]

    matched = []

    # First use exact/near-exact source wording from the extractor.
    for sentence in sentences:
        sentence_lower = " ".join(sentence.lower().split())
        if any(
            item in sentence_lower or sentence_lower in item
            for item in normalized_values
            if len(item) >= 12
        ):
            matched.append(sentence)

    # For compact extracted terms (e.g. metabolic pathway names), match
    # the actual terms within the source sentences.
    if not matched:
        for sentence in sentences:
            sentence_lower = sentence.lower()
            if any(
                len(item) >= 4 and item in sentence_lower
                for item in normalized_values
            ):
                matched.append(sentence)

    # If the value is numeric or normalized, use field-specific context and
    # require the value itself to appear in the candidate sentence.
    if not matched:
        import re
        value_tokens = []
        for item in normalized_values:
            value_tokens.extend(re.findall(r"\b\d+(?:\.\d+)?\s*(?:%|mg|h|hours?|minutes?|min)?\b", item))
        terms = _field_evidence_terms(field_name)
        for sentence in sentences:
            sentence_lower = sentence.lower()
            has_value = any(token.strip() in sentence_lower for token in value_tokens)
            has_context = any(term in sentence_lower for term in terms)
            if has_value and has_context:
                matched.append(sentence)

    # A final field-context fallback is intentionally narrow. If no sentence
    # can be linked confidently, retain the extracted value, not the whole label.
    if not matched:
        terms = _field_evidence_terms(field_name)
        for sentence in sentences:
            sentence_lower = sentence.lower()
            if any(term in sentence_lower for term in terms):
                matched.append(sentence)
                if len(matched) >= 2:
                    break

    if not matched:
        if isinstance(value, list):
            return "; ".join(str(item).strip() for item in value if str(item).strip())
        return str(value)

    # Preserve order and avoid duplicate sentences.
    unique = []
    for sentence in matched:
        if sentence not in unique:
            unique.append(sentence)

    return " ".join(unique[:4])



def _get_single_enzyme_evidence_text(enzyme, sections=None):
    # Return source sentences explicitly linking one enzyme to drug metabolism.
    import re

    enzyme_text = " ".join(str(enzyme or "").lower().split())
    if not enzyme_text:
        return None

    source_text = None
    if sections:
        candidates = []
        for section in sections:
            if not isinstance(section, dict):
                continue
            title = str(section.get("title", "")).strip().lower()
            text = section.get("text")
            if not isinstance(text, str) or not text.strip():
                continue
            if title == "pharmacokinetics":
                candidates.insert(0, text)
            elif "clinical pharmacology" in title:
                candidates.append(text)
        if candidates:
            source_text = candidates[0]

    sentences = _split_evidence_sentences(source_text)
    if not sentences:
        return None

    # Require an exact enzyme identifier; generic CYP wording cannot support
    # a named isozyme.
    cyp_match = re.fullmatch(r"cyp\s*[- ]?\s*([1-9][a-z]\d{1,2})", enzyme_text, re.I)
    if cyp_match:
        identifier = re.escape(cyp_match.group(1))
        enzyme_pattern = re.compile(
            rf"(?<![A-Z0-9])CYP\s*[- ]?\s*{identifier}(?![A-Z0-9])",
            re.IGNORECASE,
        )
    else:
        generic_patterns = {
            "cytochrome p450": (
                r"\bcytochrome\s+P-?450\b",
                r"\bCYP\s*[- ]?\s*450\b",
                r"\bCYP\s+enzyme\s+system\b",
                r"\bCYP\s+isozymes?\b",
            ),
            "cyp450": (
                r"\bcytochrome\s+P-?450\b",
                r"\bCYP\s*[- ]?\s*450\b",
                r"\bCYP\s+enzyme\s+system\b",
                r"\bCYP\s+isozymes?\b",
            ),
            "cyp": (
                r"\bcytochrome\s+P-?450\b",
                r"\bCYP\s*[- ]?\s*450\b",
                r"\bCYP\s+enzyme\s+system\b",
                r"\bCYP\s+isozymes?\b",
            ),
        }
        patterns = generic_patterns.get(enzyme_text)
        if patterns:
            enzyme_pattern = re.compile("|".join(patterns), re.IGNORECASE)
        else:
            enzyme_pattern = re.compile(
                rf"(?<!\w){re.escape(enzyme_text)}(?!\w)",
                re.IGNORECASE,
            )

    # The same sentence must explicitly describe metabolism, not merely
    # mention an enzyme in an inhibitor/inducer/DDI context.
    metabolism_patterns = (
        r"\bmetabolism\s+of\b.{0,140}\b(?:is|are)\s+mediated\s+by\b",
        r"\b(?:is|are)\s+(?:extensively\s+|primarily\s+|mainly\s+)?metabolized\s+(?:primarily\s+|mainly\s+)?(?:by|via)\b",
        r"\bmetabolizing\s+enzymes?\s+(?:include|are|is)\b",
        r"\b(?:is|are)\s+involved\s+in\b.{0,120}\bmetabolism\b",
        r"\b(?:is|are)\s+responsible\s+for\b.{0,120}\bmetabolism\b",
        r"\b(?:contributes?|contributing)\s+to\b.{0,120}\bmetabolism\b",
        r"\bmetabolizes\b",
    )
    metabolism_pattern = re.compile(
        "|".join("(?:%s)" % pattern for pattern in metabolism_patterns),
        re.IGNORECASE,
    )

    matched = [
        sentence for sentence in sentences
        if enzyme_pattern.search(sentence) and metabolism_pattern.search(sentence)
    ]
    if not matched:
        return None

    unique = []
    for sentence in matched:
        if sentence not in unique:
            unique.append(sentence)
    return " ".join(unique[:4])

def _append_evidence(
    evidence_by_field,
    field_name,
    value,
    sections=None,
):
    """
    Add one DailyMed ADMEEvidence object to a field.

    Empty values are ignored.
    """

    if value is None:
        return

    if isinstance(value, str) and not value.strip():
        return

    if isinstance(value, list) and not value:
        return

    # CYP enzyme values are attributed individually. A generic CYP450
    # sentence must never become evidence for a specific isozyme identifier.
    if field_name == "metabolism.metabolizing_enzymes":
        enzymes = value if isinstance(value, list) else [value]
        for enzyme in enzymes:
            if enzyme is None or not str(enzyme).strip():
                continue
            evidence_text = _get_single_enzyme_evidence_text(enzyme, sections)
            if not evidence_text:
                # Keep the extracted ADME value, but do not create an
                # evidence record without a source sentence supporting it.
                continue
            evidence_by_field.setdefault(field_name, []).append(
                ADMEEvidence(
                    value=enzyme,
                    unit=None,
                    source="DailyMed",
                    source_priority=1,
                    evidence_type="curated",
                    evidence=evidence_text,
                )
            )
        return

    evidence_text = _get_evidence_text(
        field_name,
        value,
        sections,
    )

    evidence_by_field.setdefault(
        field_name,
        []
    ).append(
        ADMEEvidence(
            value=value,
            unit=None,
            source="DailyMed",
            source_priority=1,
            evidence_type="curated",
            evidence=evidence_text,
        )
    )


def map_dailymed_to_evidence(
    dailymed_adme,
    sections=None,
):
    """
    Convert mapped DailyMed ADME data into the
    field-level evidence structure used by the
    multi-source ADME pipeline.

    Parameters
    ----------
    dailymed_adme : dict
        Output from map_dailymed_to_adme().

    sections : list, optional
        Original DailyMed extracted sections used to
        preserve provenance.

    Returns
    -------
    dict
        Mapping of frozen ADME field names to lists
        of ADMEEvidence objects.
    """

    evidence_by_field = {}

    if not isinstance(dailymed_adme, dict):
        return evidence_by_field

    # =========================================================
    # ABSORPTION
    # =========================================================

    absorption = dailymed_adme.get("absorption") or {}

    _append_evidence(
        evidence_by_field,
        "absorption.bioavailability",
        absorption.get("bioavailability"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "absorption.tmax",
        absorption.get("tmax"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "absorption.cmax",
        absorption.get("cmax"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "absorption.food_effect",
        absorption.get("food_effect"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "absorption.absorption_rate_mechanism",
        absorption.get("absorption_rate_mechanism"),
        sections,
    )

    # =========================================================
    # DISTRIBUTION
    # =========================================================

    distribution = dailymed_adme.get("distribution") or {}

    _append_evidence(
        evidence_by_field,
        "distribution.plasma_protein_binding",
        distribution.get("plasma_protein_binding"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "distribution.volume_of_distribution",
        distribution.get("volume_of_distribution"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "distribution.tissue_distribution",
        distribution.get("tissue_distribution"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "distribution.bbb_penetration",
        distribution.get("bbb_penetration"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "distribution.other_distribution_information",
        distribution.get("other_distribution_information"),
        sections,
    )

    # =========================================================
    # METABOLISM
    # =========================================================

    metabolism = dailymed_adme.get("metabolism") or {}

    _append_evidence(
        evidence_by_field,
        "metabolism.metabolic_pathways",
        metabolism.get("metabolic_pathways"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "metabolism.metabolizing_enzymes",
        metabolism.get("metabolizing_enzymes"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "metabolism.active_metabolites",
        metabolism.get("active_metabolites"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "metabolism.inactive_metabolites",
        metabolism.get("inactive_metabolites"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "metabolism.drug_drug_metabolism_interactions",
        metabolism.get(
            "drug_drug_metabolism_interactions"
        ),
        sections,
    )

    # =========================================================
    # ELIMINATION
    # =========================================================

    elimination = dailymed_adme.get("elimination") or {}

    _append_evidence(
        evidence_by_field,
        "elimination.half_life",
        elimination.get("half_life"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "elimination.clearance",
        elimination.get("clearance"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "elimination.renal_excretion",
        elimination.get("renal_excretion"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "elimination.fecal_biliary_excretion",
        elimination.get("fecal_biliary_excretion"),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "elimination.percent_excreted_unchanged",
        elimination.get(
            "percent_excreted_unchanged"
        ),
        sections,
    )

    _append_evidence(
        evidence_by_field,
        "elimination.route_of_elimination",
        elimination.get("route_of_elimination"),
        sections,
    )

    return evidence_by_field