import re


def _clean_text(value):
    if value is None:
        return None

    value = re.sub(r"\s+", " ", str(value)).strip()

    return value if value else None


def _find_pharmacokinetics_text(sections):
    """
    Locate the most relevant pharmacokinetics text from DailyMed sections.

    Supports:
    1. A dedicated section titled 'Pharmacokinetics'
    2. A 'Clinical Pharmacology' section containing pharmacokinetics content
    """

    if not sections:
        return None

    # First preference: dedicated Pharmacokinetics section
    for section in sections:
        title = _clean_text(section.get("title"))
        text = _clean_text(section.get("text"))

        if not title or not text:
            continue

        if title.lower() == "pharmacokinetics":
            return text

    # Second preference: Clinical Pharmacology containing PK information
    for section in sections:
        title = _clean_text(section.get("title"))
        text = _clean_text(section.get("text"))

        if not title or not text:
            continue

        title_lower = title.lower()
        text_lower = text.lower()

        if (
            "clinical pharmacology" in title_lower
            and "pharmacokinetic" in text_lower
        ):
            return text

    return None


def _sentence_list(text):
    """
    Convert text into reasonably sized sentences while preserving
    the original evidence wording.
    """

    if not text:
        return []

    text = _clean_text(text)

    if not text:
        return []

    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text)

    return [
        _clean_text(part)
        for part in parts
        if _clean_text(part)
    ]


def _contains(text, *terms):
    text_lower = (text or "").lower()

    return any(term.lower() in text_lower for term in terms)


def _is_quantitative_bioavailability(sentence):
    """
    Detect actual bioavailability evidence.

    Avoid interpreting generic absorption-rate or Cmax statements
    as bioavailability.
    """

    text = (sentence or "").lower()

    if "bioavailability" not in text:
        return False

    quantitative_patterns = [
        r"\b\d+(?:\.\d+)?\s*%",
        r"\b\d+(?:\.\d+)?\s*(?:percent|percentage)",
        r"\babsolute bioavailability\b",
        r"\brelative bioavailability\b",
    ]

    return any(
        re.search(pattern, text, flags=re.IGNORECASE)
        for pattern in quantitative_patterns
    )


def _extract_pathway_terms(sentence):
    """Return specific metabolic transformation names found in a sentence."""
    text = (sentence or "").lower()
    pathways = []

    patterns = [
        (r"\b(?:conjugation with glucuronide|glucuronide conjugation|glucuronidation)\b", "glucuronide conjugation"),
        (r"\b(?:conjugation with sulfate|sulfate conjugation|sulfation)\b", "sulfate conjugation"),
        (r"\b(?:conjugation with glutathione|glutathione conjugation)\b", "glutathione conjugation"),
        (r"\b(?:oxidation|oxidative metabolism)\b", "oxidation"),
        (r"\bhydrolysis\b", "hydrolysis"),
        (r"\bacetylation\b", "acetylation"),
        (r"\bmethylation\b", "methylation"),
    ]

    for pattern, label in patterns:
        if re.search(pattern, text, flags=re.IGNORECASE) and label not in pathways:
            pathways.append(label)

    if "reduction" in text:
        metabolic_reduction_context = (
            "metabol" in text
            or "metabolite" in text
            or "reduced to" in text
            or "reduction to" in text
            or "reduction of the" in text
            or "reduction reaction" in text
        )
        if metabolic_reduction_context:
            pathways.append("reduction")

    return pathways


def _is_metabolic_pathway(sentence):
    """
    Detect an explicitly named metabolic transformation.

    Enzyme names and generic mentions of metabolism alone are not
    classified as pathways.
    """
    return bool(_extract_pathway_terms(sentence))



def _explicit_tmax_value(text):
    """
    Return a time value only when the source explicitly links it to Tmax
    or to the occurrence/attainment of peak concentration.

    Deliberately does not accept an arbitrary time elsewhere in a
    peak-related sentence (for example, a half-life).
    """
    if not text:
        return None

    number_unit = (
        r"(\d+(?:\.\d+)?)\s*"
        r"(hours?|hrs?|h|minutes?|mins?|min)\b"
    )

    patterns = [
        # Explicit Tmax field.
        r"\btmax\b\s*(?:is|was|of|:|=)?\s*" + number_unit,

        # Explicit time-to-peak / time-to-maximum wording.
        r"\btime[- ]to[- ](?:peak|maximum)\s+"
        r"(?:plasma\s+|serum\s+)?concentration\b"
        r"[^.;]{0,45}?\b(?:is|was|of|:|=)?\s*" + number_unit,

        # Cmax explicitly occurring/reached at a stated time.
        r"\bcmax\b[^.;]{0,55}?\b(?:occurs?|occurred|"
        r"is reached|was reached|reached|at)\s+(?:at\s+)?"
        + number_unit,

        # Peak concentration explicitly occurring/reached at a time.
        r"\bpeak\s+(?:(?:plasma|serum|blood)\s+)?concentrations?\b"
        r"[^.;]{0,65}?\b(?:occurs?|occurred|is reached|was reached|"
        r"are reached|were reached|reached|observed|was observed|"
        r"is observed|at|in|within)\s+(?:at\s+)?"
        + number_unit,

        # "Peak ... concentration ... at/in/within X hours".
        r"\bpeak\s+(?:(?:plasma|serum|blood)\s+)?concentrations?\b"
        r"[^.;]{0,65}?\b(?:at|in|within)\s+" + number_unit,

        # Explicit highest/maximum concentration followed by a time.
        r"\b(?:highest|maximum)\s+(?:(?:plasma|serum|blood)\s+)?"
        r"concentrations?\b[^.;]{0,65}?"
        r"(\d+(?:\.\d+)?)\s*"
        r"(hours?|hrs?|h|minutes?|mins?|min)\b"
        r"[^.;]{0,25}?\b(?:after|post[- ]dose|postdose)\b",

        # "Reaches its peak ... X hours after administration".
        r"\b(?:reaches?|reached)\b[^.;]{0,50}?\bpeak\b"
        r"[^.;]{0,35}?\b(?:in|within|after)\s+" + number_unit,
    ]

    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return f"{match.group(1)} {match.group(2)}"

    return None


def _is_explicit_tmax_evidence(sentence):
    """Whether a sentence contains an explicit peak-time relationship."""
    return _explicit_tmax_value(sentence) is not None


def _extract_absorption(sentences):
    result = {
        "bioavailability": None,
        "extent_of_absorption": None,
        "food_effect": [],
        "other_information": [],
        "rate_of_absorption": None,
        "time_to_peak_concentration": None,
    }

    for sentence in sentences:
        text = sentence.lower()

        # Bioavailability
        if result["bioavailability"] is None:
            if _is_quantitative_bioavailability(sentence):
                result["bioavailability"] = sentence
            elif "bioavailability" in text:
                result["other_information"].append(sentence)

        # Tmax: retain the complete source sentence only when a time is
        # explicitly linked to the occurrence/attainment of peak concentration.
        if result["time_to_peak_concentration"] is None:
            if _is_explicit_tmax_evidence(sentence):
                result["time_to_peak_concentration"] = sentence

        # Food effect
        if _contains(
            sentence,
            "food effect",
            "with food",
            "after a meal",
            "fed state",
            "fasted state",
            "fasting",
            "food did not",
            "food had no",
        ):
            result["food_effect"].append(sentence)

        # Rate of absorption
        if result["rate_of_absorption"] is None:
            if _contains(
                sentence,
                "rate of absorption",
                "absorption rate",
                "absorbed rapidly",
                "rapidly absorbed",
                "slowly absorbed",
                "delayed absorption",
            ):
                result["rate_of_absorption"] = sentence

        # Extent of absorption
        if result["extent_of_absorption"] is None:
            if _contains(
                sentence,
                "extent of absorption",
                "extent absorbed",
                "absorbed fraction",
            ):
                result["extent_of_absorption"] = sentence

    return result

def _extract_distribution(sentences):
    result = {
        "other_information": [],
        "plasma_protein_binding": None,
        "tissue_distribution": None,
        "volume_of_distribution": None,
    }

    for sentence in sentences:
        text = sentence.lower()

        # Plasma protein binding
        if result["plasma_protein_binding"] is None:
            if _contains(
                sentence,
                "plasma protein binding",
                "protein binding",
                "bound to plasma proteins",
                "binding to plasma proteins",
            ):
                result["plasma_protein_binding"] = sentence

        # Tissue distribution
        if result["tissue_distribution"] is None:
            if _contains(
                sentence,
                "widely distributed throughout",
                "distributed throughout",
                "distributed into tissues",
                "tissue distribution",
                "distributed in tissues",
            ):
                result["tissue_distribution"] = sentence

        # Volume of distribution
        if result["volume_of_distribution"] is None:
            if _contains(
                sentence,
                "volume of distribution",
                "volume of distribution at steady state",
                "vss",
            ):
                # A table-reference sentence is not an actual Vd result.
                if (
                    "summarized in table" not in text
                    and "summarised in table" not in text
                    and "shown in table" not in text
                    and "presented in table" not in text
                ):
                    result["volume_of_distribution"] = sentence

    return result


def _extract_metabolism(sentences):
    result = {
        "metabolic_pathways": [],
        "metabolites": [],
        "metabolizing_enzymes": [],
        "other_information": [],
    }

    for sentence in sentences:
        text = sentence.lower()
        found_specific_concept = False

        # Keep the original source sentence in other_information so the
        # extracted concepts remain traceable to the DailyMed wording.
        pathways = _extract_pathway_terms(sentence)
        for pathway in pathways:
            if pathway not in result["metabolic_pathways"]:
                result["metabolic_pathways"].append(pathway)
            found_specific_concept = True

        # Extract named metabolites as entities rather than copying the
        # entire source sentence into the metabolite field.
        metabolite_matches = []
        if re.search(r"\bnapqi\b|\bn-acetyl-p-benzoquinone imine\b", text):
            metabolite_matches.append("NAPQI (N-acetyl-p-benzoquinone imine)")
        if re.search(r"\bcysteine(?:\s+and\s+mercapturic acid)?\s+conjugates?\b", text):
            metabolite_matches.append("cysteine conjugates")
        if re.search(r"\bmercapturic acid conjugates?\b", text):
            metabolite_matches.append("mercapturic acid conjugates")

        # Retain the existing generic named-metabolite patterns as a
        # fallback when a label identifies a metabolite in another form.
        if not metabolite_matches:
            explicit_metabolite_terms = (
                "active metabolite",
                "inactive metabolite",
                "metabolite is",
                "metabolites are formed",
                "metabolite formed",
            )
            if any(term in text for term in explicit_metabolite_terms):
                metabolite_matches.append(sentence)
            elif re.search(r"\bmetabolite\s+[A-Z](?:\b|\s*\()", sentence):
                metabolite_matches.append(sentence)

        for metabolite in metabolite_matches:
            if metabolite not in result["metabolites"]:
                result["metabolites"].append(metabolite)
            found_specific_concept = True

        # Extract CYP enzymes only when the sentence explicitly links them
        # to metabolism of the medicine. CYPs appearing only in DDI contexts
        # (inhibitors, inducers, or substrates) are not metabolic enzymes of
        # the subject medicine and must not enter this field.
        explicit_metabolism_context = bool(
            re.search(
                r"\bmetabolism\s+of\b.{0,100}\b(?:is|are)\s+mediated\b"
                r"|\b(?:is|are)\s+(?:primarily\s+|mainly\s+)?metabolized\b"
                r"|\bmetabolized\s+(?:primarily\s+|mainly\s+)?(?:by|via)\b"
                r"|\bmetabolizing\s+enzymes?\s+(?:include|are|is)\b"
                r"|\bmetabolism\s+is\s+mediated\b"
                r"|\b(?:CYP(?:450)?\s+)?isozymes?\b.{0,100}\bmetabolism\b.{0,100}\b(?:include|are|is)\b",
                text,
                flags=re.IGNORECASE,
            )
        )

        if explicit_metabolism_context:
            enzyme_matches = re.findall(
                r"\bCYP[0-9A-Z]+\b", sentence, flags=re.IGNORECASE
            )
            enzyme_matches = [
                match.upper() for match in enzyme_matches
            ]

            # DailyMed sometimes abbreviates the CYP prefix after naming
            # the first isozyme (for example: CYP2C9, 2C19, 2C8, 2C18,
            # 1A2, and 3A4). Expand abbreviations only in an explicit
            # CYP-isozyme metabolism statement and only when a full CYP
            # isozyme identifier establishes the family notation.
            if (
                re.search(r"\bisozymes?\b", text, flags=re.IGNORECASE)
                and re.search(
                    r"\bCYP[1-9][A-Z][0-9]{1,2}\b",
                    sentence,
                    flags=re.IGNORECASE,
                )
            ):
                first_full_enzyme = re.search(
                    r"\bCYP[1-9][A-Z][0-9]{1,2}\b",
                    sentence,
                    flags=re.IGNORECASE,
                )
                abbreviated_region = sentence[first_full_enzyme.end():]
                abbreviated_matches = re.findall(
                    r"(?<![A-Z0-9])([1-9][A-Z][0-9]{1,2})(?![A-Z0-9])",
                    abbreviated_region,
                    flags=re.IGNORECASE,
                )
                enzyme_matches.extend(
                    "CYP" + match.upper()
                    for match in abbreviated_matches
                )

            enzyme_matches = list(dict.fromkeys(enzyme_matches))

            if enzyme_matches:
                for enzyme in enzyme_matches:
                    if enzyme not in result["metabolizing_enzymes"]:
                        result["metabolizing_enzymes"].append(enzyme)
                found_specific_concept = True
            elif re.search(
                r"\bcytochrome\s+p-?450\b", text, flags=re.IGNORECASE
            ):
                if "cytochrome P450" not in result["metabolizing_enzymes"]:
                    result["metabolizing_enzymes"].append("cytochrome P450")
                found_specific_concept = True

        if found_specific_concept and sentence not in result["other_information"]:
            result["other_information"].append(sentence)

    return result


def _extract_elimination(sentences):
    result = {
        "clearance": None,
        "fecal_excretion": None,
        "fraction_excreted_unchanged": None,
        "half_life": None,
        "other_information": [],
        "renal_excretion": None,
        "route_of_elimination": [],
    }

    for sentence in sentences:
        text = sentence.lower()

        # Ignore table-reference sentences.
        if (
            "summarized in table" in text
            or "summarised in table" in text
            or "shown in table" in text
            or "presented in table" in text
        ):
            continue

        # ---------------------------------------------------------
        # Half-life
        # ---------------------------------------------------------
        if result["half_life"] is None:
            if _contains(
                sentence,
                "half-life",
                "half life",
                "elimination half-life",
            ):
                result["half_life"] = sentence

        # ---------------------------------------------------------
        # Clearance
        # ---------------------------------------------------------
        if _contains(
            sentence,
            "clearance",
            "systemic clearance",
            "renal clearance",
        ):
            if result["clearance"] is None:
                result["clearance"] = sentence
            elif sentence not in result["clearance"]:
                result["clearance"] += " " + sentence
            if sentence not in result["other_information"]:
                result["other_information"].append(sentence)

        # ---------------------------------------------------------
        # Renal / urinary elimination
        # ---------------------------------------------------------
        renal_signal = (
            "urine" in text
            or "urinary" in text
            or "renal" in text
            or "kidney" in text
        )

        elimination_signal = (
            "excret" in text
            or "eliminat" in text
        )

        if result["renal_excretion"] is None:
            if renal_signal and elimination_signal:
                result["renal_excretion"] = sentence

        # ---------------------------------------------------------
        # Fecal / biliary elimination
        # ---------------------------------------------------------
        fecal_signal = (
            "feces" in text
            or "faeces" in text
            or "fecal" in text
            or "faecal" in text
            or "bile" in text
            or "biliary" in text
        )

        if result["fecal_excretion"] is None:
            if fecal_signal and elimination_signal:
                result["fecal_excretion"] = sentence

        # ---------------------------------------------------------
        # Fraction excreted unchanged
        # ---------------------------------------------------------
        if result["fraction_excreted_unchanged"] is None:
            if (
                "unchanged" in text
                and (
                    "excret" in text
                    or "urine" in text
                    or "urinary" in text
                )
            ):
                result["fraction_excreted_unchanged"] = sentence

        # ---------------------------------------------------------
        # Route of elimination
        # ---------------------------------------------------------
        route_signal = (
            (
                "urine" in text
                or "urinary" in text
                or "renal" in text
            )
            and (
                "excret" in text
                or "eliminat" in text
            )
        ) or (
            (
                "feces" in text
                or "faeces" in text
                or "fecal" in text
                or "faecal" in text
                or "bile" in text
                or "biliary" in text
            )
            and (
                "excret" in text
                or "eliminat" in text
            )
        )

        if route_signal:
            if sentence not in result["route_of_elimination"]:
                result["route_of_elimination"].append(sentence)

        # ---------------------------------------------------------
        # Other explicit elimination information
        # ---------------------------------------------------------
        if (
            ("eliminat" in text or "excret" in text)
            and sentence not in result["route_of_elimination"]
            and not _is_metabolic_pathway(sentence)
        ):
            result["other_information"].append(sentence)

    return result




def _extract_explicit_quantitative_pk_parameters(sentences):
    """Extract only explicitly labelled PK values while preserving context.

    Values and units remain source strings: no unit conversion, route
    attribution, population inference, or clinical interpretation is done.
    """
    patterns = {
        "Cmax": r"\bC\s*max\b\s*(?:of|is|was|:|=)?\s*(?P<value>\d+(?:\.\d+)?(?:\s*(?:-|to)\s*\d+(?:\.\d+)?)?)\s*(?P<unit>(?:ng|mcg|µg|μg|mg|g)\s*/\s*(?:mL|L|dL|kg)|(?:ng|mcg|µg|μg|mg|g)\s*(?:/|per)\s*(?:mL|L|dL|kg))",
        "Tmax": r"\bT\s*max\b\s*(?:of|is|was|:|=)?\s*(?P<value>\d+(?:\.\d+)?(?:\s*(?:-|to)\s*\d+(?:\.\d+)?)?)\s*(?P<unit>hours?|hrs?|h|minutes?|mins?|min)\b",
        "AUC": r"\bAUC(?:\s*0\s*[-–]\s*(?:t|inf|infinity)|\s*0\s*[-–]\s*(?:t|inf|infinity))?\b\s*(?:of|is|was|:|=)?\s*(?P<value>\d+(?:\.\d+)?(?:\s*(?:-|to)\s*\d+(?:\.\d+)?)?)\s*(?P<unit>(?:(?:ng|mcg|µg|μg|mg|g)\s*[·.*]?\s*(?:h|hr|hour)s?\s*/\s*(?:mL|L))|(?:h\s*[·.*]?\s*(?:ng|mcg|µg|μg|mg|g)\s*/\s*(?:mL|L)))",
        "half_life": r"\b(?:elimination\s+)?half[- ]life\b\s*(?:of|is|was|:|=)?\s*(?P<value>\d+(?:\.\d+)?(?:\s*(?:-|to)\s*\d+(?:\.\d+)?)?)\s*(?P<unit>hours?|hrs?|h|minutes?|mins?|min)\b",
        "clearance": r"\b(?:total\s+body|systemic|renal|plasma)?\s*clearance\b\s*(?:of|is|was|:|=)?\s*(?P<value>\d+(?:\.\d+)?(?:\s*(?:-|to)\s*\d+(?:\.\d+)?)?)\s*(?P<unit>(?:mL|L)\s*/\s*(?:min|h|hr|hour)s?(?:\s*/\s*kg)?)",
        "volume_of_distribution": r"\b(?:volume\s+of\s+distribution|Vd(?:ss|area)?)\b\s*(?:of|is|was|:|=)?\s*(?P<value>\d+(?:\.\d+)?(?:\s*(?:-|to)\s*\d+(?:\.\d+)?)?)\s*(?P<unit>(?:mL|L)(?:\s*/\s*kg)?)",
    }
    observations = []
    for sentence in sentences or []:
        for parameter, pattern in patterns.items():
            for match in re.finditer(pattern, sentence, flags=re.IGNORECASE):
                value = _clean_text(match.group("value"))
                unit = _clean_text(match.group("unit"))
                if not value or not unit:
                    continue
                observations.append({
                    "parameter": parameter,
                    "value": value,
                    "unit": unit,
                    "source": "DailyMed",
                    "source_text": sentence,
                    "evidence_type": "label_derived_observation",
                    "extraction_method": "explicit_parameter_and_unit_match",
                    "interpretation_status": "not_clinically_interpreted",
                })
    # Stable deduplication by parameter/value/unit/source sentence.
    unique = []
    seen = set()
    for item in observations:
        key = (item["parameter"], item["value"], item["unit"], item["source_text"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def extract_adme_from_sections(sections):
    """
    Extract pharmacokinetic ADME evidence from DailyMed sections.

    Returns a stable structure consumed by dailymed_mapper.py.
    """

    result = {
        "absorption": {
            "bioavailability": None,
            "extent_of_absorption": None,
            "food_effect": [],
            "other_information": [],
            "rate_of_absorption": None,
            "time_to_peak_concentration": None,
        },
        "distribution": {
            "other_information": [],
            "plasma_protein_binding": None,
            "tissue_distribution": None,
            "volume_of_distribution": None,
        },
        "elimination": {
            "fecal_excretion": None,
            "fraction_excreted_unchanged": None,
            "half_life": None,
            "other_information": [],
            "renal_excretion": None,
            "route_of_elimination": [],
        },
        "metabolism": {
            "metabolic_pathways": [],
            "metabolites": [],
            "metabolizing_enzymes": [],
            "other_information": [],
        },
        "pharmacokinetics_source_found": False,
        "quantitative_parameters": [],
        "source": "DailyMed",
        "status": "success",
    }

    pk_text = _find_pharmacokinetics_text(sections)

    if not pk_text:
        result["pharmacokinetics_source_found"] = False
        result["status"] = "no_pharmacokinetics_source"

        return result

    result["pharmacokinetics_source_found"] = True

    sentences = _sentence_list(pk_text)

    result["quantitative_parameters"] = _extract_explicit_quantitative_pk_parameters(sentences)
    result["absorption"] = _extract_absorption(sentences)
    result["distribution"] = _extract_distribution(sentences)
    result["metabolism"] = _extract_metabolism(sentences)
    result["elimination"] = _extract_elimination(sentences)

    return result