import re


def _empty_adme():
    return {
        "absorption": {
            "bioavailability": None,
            "tmax": None,
            "cmax": None,
            "food_effect": None,
            "absorption_rate_mechanism": None,
        },
        "distribution": {
            "plasma_protein_binding": None,
            "volume_of_distribution": None,
            "tissue_distribution": None,
            "bbb_penetration": None,
            "other_distribution_information": None,
        },
        "metabolism": {
            "metabolism_evidence": None,
            "metabolic_pathways": None,
            "metabolizing_enzymes": None,
            "active_metabolites": None,
            "inactive_metabolites": None,
            "drug_drug_metabolism_interactions": None,
        },
        "elimination": {
            "half_life": None,
            "clearance": None,
            "renal_excretion": None,
            "fecal_biliary_excretion": None,
            "percent_excreted_unchanged": None,
            "route_of_elimination": None,
        },
    }


def _as_items(value):
    if value is None:
        return []

    if isinstance(value, list):
        return value

    return [value]


def _collect_text(value):
    """
    Collect only actual evidence text.

    Metadata fields such as "name" and "title" are intentionally
    excluded because they identify the PubChem record or field;
    they are not scientific evidence.
    """

    texts = []

    for item in _as_items(value):
        if isinstance(item, str):
            if item.strip():
                texts.append(item.strip())

        elif isinstance(item, dict):
            for key in (
                "text",
                "value",
                "description",
            ):
                candidate = item.get(key)

                if isinstance(candidate, str) and candidate.strip():
                    texts.append(candidate.strip())

    return texts


def _join_text(value):
    return " ".join(_collect_text(value))


def _unique(values):
    result = []

    for value in values:
        if value is None:
            continue

        if isinstance(value, str):
            value = value.strip()

        if not value:
            continue

        if value not in result:
            result.append(value)

    return result


def _sentences(text):
    if not text:
        return []

    text = re.sub(r"\s+", " ", str(text)).strip()

    if not text:
        return []

    return [
        sentence.strip()
        for sentence in re.split(
            r"(?<=[.!?])\s+",
            text,
        )
        if sentence.strip()
    ]


def _matching_sentences(text, keywords):
    if not text:
        return []

    sentences = _sentences(text)

    lowered_keywords = [
        str(keyword).lower()
        for keyword in keywords
        if keyword
    ]

    matches = []

    for sentence in sentences:
        lower = sentence.lower()

        if any(
            keyword in lower
            for keyword in lowered_keywords
        ):
            matches.append(sentence)

    return _unique(matches)


def _extract_bioavailability(text):
    if not text:
        return None

    sentences = _matching_sentences(
        text,
        [
            "bioavailability",
            "systemically absorbed",
        ],
    )

    for sentence in sentences:
        match = re.search(
            r"(\d+(?:\.\d+)?)\s*%\s*(?:oral\s+)?bioavailability",
            sentence,
            flags=re.IGNORECASE,
        )

        if match:
            return f"{match.group(1)}%"

    return " ".join(sentences) if sentences else None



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


def _extract_tmax(text):
    if not text:
        return None

    for sentence in _sentences(text):
        value = _explicit_tmax_value(sentence)
        if value:
            return value

    return None


def _extract_cmax(text):
    if not text:
        return None

    sentences = _sentences(text)

    for sentence in sentences:
        lower = sentence.lower()

        if "cmax" not in lower:
            continue

        match = re.search(
            r"\bcmax\b\s*(?:is|was|of|:)?\s*"
            r"(\d+(?:\.\d+)?)\s*"
            r"(mcg|µg|ug|mg|ng|pg)\s*/\s*"
            r"(ml|l)\b",
            sentence,
            flags=re.IGNORECASE,
        )

        if match:
            return (
                f"{match.group(1)} "
                f"{match.group(2)}/{match.group(3)}"
            )

        combined_match = re.search(
            r"\bcmax\b.*?\btmax\b.*?\bauc\b.*?"
            r"(\d+(?:\.\d+)?)\s*"
            r"(mcg|µg|ug|mg|ng|pg)\s*/\s*"
            r"(ml|l)\b",
            sentence,
            flags=re.IGNORECASE,
        )

        if combined_match:
            return (
                f"{combined_match.group(1)} "
                f"{combined_match.group(2)}/"
                f"{combined_match.group(3)}"
            )

        concentration_match = re.search(
            r"(\d+(?:\.\d+)?)\s*"
            r"(mcg|µg|ug|mg|ng|pg)\s*/\s*"
            r"(ml|l)\b",
            sentence,
            flags=re.IGNORECASE,
        )

        if concentration_match:
            return (
                f"{concentration_match.group(1)} "
                f"{concentration_match.group(2)}/"
                f"{concentration_match.group(3)}"
            )

    return None


def _extract_food_effect(text):
    if not text:
        return None

    sentences = _matching_sentences(
        text,
        [
            "food",
            "fed",
            "fasted",
            "meal",
            "with food",
        ],
    )

    return " ".join(sentences) if sentences else None


def _extract_absorption_mechanism(text):
    if not text:
        return None

    mechanism_keywords = [
        "passive diffusion",
        "passive absorption",
        "active transport",
        "active absorption",
        "carrier-mediated transport",
        "carrier mediated transport",
        "transporter-mediated",
        "transporter mediated",
        "facilitated diffusion",
        "saturable transport",
        "transport-mediated absorption",
        "transport mediated absorption",
        "absorption mechanism",
        "mechanism of absorption",
        "rate-limiting step in absorption",
        "rate limiting step in absorption",
    ]

    matches = []

    for sentence in _sentences(text):
        lower = sentence.lower()

        if any(
            keyword in lower
            for keyword in mechanism_keywords
        ):
            matches.append(sentence)

    return " ".join(_unique(matches)) or None


def _extract_volume_of_distribution(text):
    if not text:
        return None

    sentences = _matching_sentences(
        text,
        [
            "volume of distribution",
            "distribution volume",
            "vd",
        ],
    )

    return " ".join(sentences) if sentences else None


def _extract_plasma_protein_binding(text):
    if not text:
        return None

    sentences = _matching_sentences(
        text,
        [
            "plasma protein",
            "plasma proteins",
            "protein bound",
            "protein binding",
            "bound to plasma proteins",
        ],
    )

    for sentence in sentences:
        match = re.search(
            r"(\d+(?:\.\d+)?)\s*%"
            r"(?:of\s+[^.]{0,120}?)?"
            r"(?:is|are|was|were)?\s*"
            r"bound\s+to\s+plasma\s+proteins",
            sentence,
            flags=re.IGNORECASE,
        )

        if match:
            return f"{match.group(1)}%"

        match = re.search(
            r"(\d+(?:\.\d+)?)\s*%"
            r"(?:\s+plasma)?\s+protein\s+binding",
            sentence,
            flags=re.IGNORECASE,
        )

        if match:
            return f"{match.group(1)}%"

    return " ".join(sentences) if sentences else None


def _extract_clearance(text, source_is_clearance_section=False):
    if not text:
        return None

    sentences = _matching_sentences(
        text,
        [
            "clearance",
            "plasma clearance",
            "renal clearance",
        ],
    )

    if sentences:
        return " ".join(sentences)

    # A value retrieved from PubChem's dedicated Clearance category is
    # valid clearance evidence even when its sentence omits the word.
    # Text pooled from other elimination categories must be explicit.
    if source_is_clearance_section:
        return text.strip() or None

    return None


def _extract_half_life(text):
    if not text:
        return None

    sentences = _matching_sentences(
        text,
        [
            "half-life",
            "half life",
            "elimination half-life",
        ],
    )

    return " ".join(sentences) if sentences else None


def _extract_renal_excretion(text):
    if not text:
        return None

    sentences = _matching_sentences(
        text,
        [
            "renal excretion",
            "urine",
            "urinary",
            "excreted in the urine",
        ],
    )

    return " ".join(sentences) if sentences else None


def _extract_fecal_biliary_excretion(text):
    if not text:
        return None

    sentences = _matching_sentences(
        text,
        [
            "biliary excretion",
            "bile",
            "fecal excretion",
            "fecal",
            "faecal",
            "faeces",
            "feces",
        ],
    )

    return " ".join(sentences) if sentences else None


def _extract_percent_excreted_unchanged(text):
    if not text:
        return None

    for sentence in _sentences(text):
        lower = sentence.lower()

        if "biliary excretion" in lower:
            continue

        if "bile" in lower and "excret" in lower:
            continue

        if (
            "metabolite" in lower
            and "unchanged drug" in lower
        ):
            continue

        # ========================================================
        # 1. Explicit "unchanged" wording
        # ========================================================

        if "unchanged" in lower:

            patterns = [
                # Example:
                # "5% of the dose is excreted unchanged"
                r"(\d+(?:\.\d+)?)\s*%"
                r"(?:of\s+(?:the\s+)?"
                r"(?:administered\s+|ingested\s+)?dose\s+)?"
                r"(?:is|are|was|were)?\s*"
                r"excreted\s+unchanged",

                # Example:
                # "excreted unchanged ... 5%"
                r"excreted\s+unchanged"
                r"(?:\s+in\s+(?:the\s+)?"
                r"(?:urine|feces|faeces))?.{0,80}?"
                r"(\d+(?:\.\d+)?)\s*%",

                # Example:
                # "5% ... eliminated unchanged"
                r"(\d+(?:\.\d+)?)\s*%"
                r"(?:of\s+(?:the\s+)?"
                r"(?:administered\s+|ingested\s+)?dose\s+)?"
                r"(?:is|are|was|were)?\s*"
                r"(?:recovered|eliminated)\s+unchanged",

                # Example:
                # "5% ... unchanged in the urine"
                r"(\d+(?:\.\d+)?)\s*%"
                r"(?:of\s+(?:the\s+)?dose\s+)?"
                r"[^.]{0,80}?unchanged\s+"
                r"(?:in\s+)?(?:the\s+)?"
                r"(?:urine|feces|faeces)",
            ]

            for pattern in patterns:
                match = re.search(
                    pattern,
                    sentence,
                    flags=re.IGNORECASE,
                )

                if match:
                    return f"{match.group(1)}%"

        # ========================================================
        # 2. Free / unconjugated parent drug wording
        # ========================================================
        #
        # Example:
        # "Less than 5% is excreted in the urine as free
        #  (unconjugated) acetaminophen"
        #
        # This is treated as unchanged parent drug because
        # "free (unconjugated) acetaminophen" distinguishes
        # the parent drug from its conjugated metabolites.
        # ========================================================

        free_parent_patterns = [
            # "less than 5% ... excreted ... as free acetaminophen"
            r"(less\s+than|under|below)\s+"
            r"(\d+(?:\.\d+)?)\s*%"
            r"[^.]{0,120}?"
            r"excreted"
            r"[^.]{0,120}?"
            r"as\s+"
            r"(?:free\s+)?"
            r"(?:\([^)]*unconjugated[^)]*\)\s*)?"
            r"(?:free\s+)?"
            r"[a-z0-9-]+",

            # "5% ... as free (unconjugated) acetaminophen"
            r"(\d+(?:\.\d+)?)\s*%"
            r"[^.]{0,120}?"
            r"excreted"
            r"[^.]{0,120}?"
            r"as\s+"
            r"free\s+"
            r"(?:\([^)]*unconjugated[^)]*\)\s*)?"
            r"[a-z0-9-]+",

            # "5% ... excreted as unconjugated acetaminophen"
            r"(\d+(?:\.\d+)?)\s*%"
            r"[^.]{0,120}?"
            r"excreted"
            r"[^.]{0,120}?"
            r"as\s+"
            r"(?:\([^)]*free[^)]*\)\s*)?"
            r"unconjugated\s+"
            r"[a-z0-9-]+",
        ]

        for index, pattern in enumerate(
            free_parent_patterns
        ):
            match = re.search(
                pattern,
                sentence,
                flags=re.IGNORECASE,
            )

            if match:
                if index == 0:
                    # "less than / under / below X%"
                    return f"<{match.group(2)}%"

                return f"{match.group(1)}%"

    return None

def _extract_general_metabolism(text):
    """
    Extract only explicit metabolism evidence.

    This function does not infer:
        - CYP enzymes
        - named metabolic pathways
        - active/inactive metabolite identity

    It accepts explicit statements such as:
        - rapidly metabolized
        - extensively metabolized
        - goes through metabolism
        - metabolism represents X% of eliminated dose
        - excreted as metabolites or conjugates
        - phase II metabolites

    Species-specific evidence is retained only when explicitly
    present in the supplied PubChem evidence text.
    """

    if not text:
        return None

    matches = []

    for sentence in _sentences(text):
        lower = sentence.lower()

        explicit_metabolism = any(
            keyword in lower
            for keyword in (
                "rapidly metabolized",
                "rapidly metabolised",
                "extensively metabolized",
                "extensively metabolised",
                "metabolized",
                "metabolised",
                "goes through metabolism",
                "undergoes metabolism",
                "metabolism represents",
                "metabolism accounts",
                "metabolites or their conjugates",
                "metabolites or conjugates",
                "phase ii metabolite",
                "phase ii metabolites",
            )
        )

        percentage_metabolism = (
            re.search(
                r"\d+(?:\.\d+)?\s*%[^.]{0,100}"
                r"\bmetabol",
                lower,
                flags=re.IGNORECASE,
            )
            is not None
        )

        if explicit_metabolism or percentage_metabolism:
            matches.append(sentence)

    return " ".join(_unique(matches)) or None


def _is_distribution_sentence(sentence):
    lower = sentence.lower()

    distribution_keywords = (
        "volume of distribution",
        "distribution volume",
        "plasma protein",
        "plasma proteins",
        "protein bound",
        "protein binding",
        "bound to plasma proteins",
        "red blood cell",
        "red blood cells",
        "erythrocyte",
        "erythrocytes",
        "tissue distribution",
        "distributed throughout",
        "widely distributed",
        "uniformly distributed",
        "distribution into",
        "distributed into",
        "blood-brain barrier",
        "blood brain barrier",
        "brain penetration",
        "synovial",
        "placenta",
        "organ distribution",
    )

    return any(
        keyword in lower
        for keyword in distribution_keywords
    )


def _is_absorption_sentence(sentence):
    lower = sentence.lower()

    absorption_keywords = (
        "absorbed",
        "absorption",
        "bioavailability",
        "food may delay",
        "food effect",
        "peak plasma concentration",
        "peak plasma concentrations",
        "highest plasma concentration",
        "peak blood",
        "cmax",
        "tmax",
        "dissolution",
        "gastric",
        "intestinal pH",
        "extended-release",
        "extended release",
    )

    return any(
        keyword in lower
        for keyword in absorption_keywords
    )


def _classify_supporting_distribution(
    supporting_information,
):
    """
    Select only distribution-relevant evidence from the mixed
    PubChem supporting-information pool.

    Absorption-specific evidence is excluded even when it appears
    in the same PubChem supporting-information collection.
    """

    distribution_sentences = []

    for item in _as_items(supporting_information):
        text = _join_text(item)

        for sentence in _sentences(text):
            if _is_absorption_sentence(sentence):
                continue

            if _is_distribution_sentence(sentence):
                distribution_sentences.append(sentence)

    return _unique(distribution_sentences)


def _extract_tissue_distribution(text):
    if not text:
        return None

    matches = _matching_sentences(
        text,
        [
            "tissue distribution",
            "tissues",
            "synovial",
            "placenta",
            "organ distribution",
            "widely distributed",
            "distributed throughout",
            "uniformly distributed",
            "distributed into",
        ],
    )

    return " ".join(matches) if matches else None


def _extract_bbb_penetration(text):
    if not text:
        return None

    matches = _matching_sentences(
        text,
        [
            "blood-brain barrier",
            "blood brain barrier",
            "brain penetration",
        ],
    )

    return " ".join(matches) if matches else None


def _extract_other_distribution_information(
    distribution_text,
):
    if not distribution_text:
        return None

    residual = []

    for sentence in _sentences(distribution_text):
        lower = sentence.lower()

        dedicated = any(
            keyword in lower
            for keyword in (
                "volume of distribution",
                "distribution volume",
                "plasma protein",
                "plasma proteins",
                "protein bound",
                "protein binding",
                "bound to plasma proteins",
                "tissue distribution",
                "widely distributed",
                "distributed throughout",
                "uniformly distributed",
                "distribution into",
                "distributed into",
                "blood-brain barrier",
                "blood brain barrier",
                "brain penetration",
                "synovial",
                "placenta",
                "organ distribution",
            )
        )

        if not dedicated:
            residual.append(sentence)

    return " ".join(_unique(residual)) or None


def map_pubchem_to_adme(pubchem_result):
    adme = _empty_adme()

    if not isinstance(pubchem_result, dict):
        return adme

    absorption = pubchem_result.get(
        "absorption",
        {},
    )

    distribution = pubchem_result.get(
        "distribution",
        {},
    )

    metabolism = pubchem_result.get(
        "metabolism",
        {},
    )

    elimination = pubchem_result.get(
        "elimination",
        {},
    )

    route_of_elimination = pubchem_result.get(
        "route_of_elimination",
        {},
    )

    clearance = pubchem_result.get(
        "clearance",
        [],
    )

    half_life = pubchem_result.get(
        "half_life",
        [],
    )

    supporting_information = pubchem_result.get(
        "supporting_information",
        [],
    )

    supporting_information_text = _join_text(
        supporting_information
    )

    absorption_text = _join_text(absorption)

    adme["absorption"]["bioavailability"] = (
        _extract_bioavailability(absorption_text)
    )

    adme["absorption"]["tmax"] = (
        _extract_tmax(absorption_text)
    )

    adme["absorption"]["cmax"] = (
        _extract_cmax(absorption_text)
    )

    adme["absorption"]["food_effect"] = (
        _extract_food_effect(
            " ".join(
                _unique(
                    [
                        absorption_text,
                        supporting_information_text,
                    ]
                )
            )
        )
    )

    adme["absorption"]["absorption_rate_mechanism"] = (
        _extract_absorption_mechanism(
            absorption_text
        )
    )

    volume_of_distribution = pubchem_result.get(
        "volume_of_distribution",
        [],
    )

    volume_of_distribution_text = _join_text(
        volume_of_distribution
    )

    if not volume_of_distribution_text and distribution:
        volume_of_distribution_text = _join_text(
            distribution
        )

    adme["distribution"]["volume_of_distribution"] = (
        _extract_volume_of_distribution(
            volume_of_distribution_text
        )
    )

    supporting_distribution = (
        _classify_supporting_distribution(
            supporting_information
        )
    )

    supporting_distribution_text = " ".join(
        supporting_distribution
    )

    combined_distribution_text = " ".join(
        _unique(
            [
                volume_of_distribution_text,
                supporting_distribution_text,
            ]
        )
    )

    adme["distribution"]["plasma_protein_binding"] = (
        _extract_plasma_protein_binding(
            supporting_distribution_text
        )
    )

    adme["distribution"]["tissue_distribution"] = (
        _extract_tissue_distribution(
            combined_distribution_text
        )
    )

    adme["distribution"]["bbb_penetration"] = (
        _extract_bbb_penetration(
            combined_distribution_text
        )
    )

    adme["distribution"]["other_distribution_information"] = (
        _extract_other_distribution_information(
            combined_distribution_text
        )
    )

    metabolism_text = _join_text(metabolism)
    elimination_text = _join_text(elimination)
    route_text = _join_text(route_of_elimination)

    combined_metabolism_text = " ".join(
        _unique(
            [
                metabolism_text,
                route_text,
                elimination_text,
            ]
        )
    )

    adme["metabolism"]["metabolism_evidence"] = (
        _extract_general_metabolism(
            combined_metabolism_text
        )
    )

    adme["metabolism"]["metabolic_pathways"] = (
        " ".join(
            _matching_sentences(
                metabolism_text,
                [
                    "metabolic pathway",
                    "metabolic pathways",
                ],
            )
        )
        or None
    )

    adme["metabolism"]["metabolizing_enzymes"] = (
        " ".join(
            _matching_sentences(
                metabolism_text,
                [
                    "enzyme",
                    "cyp",
                    "cytochrome",
                    "ugt",
                ],
            )
        )
        or None
    )

    adme["metabolism"]["active_metabolites"] = (
        " ".join(
            _matching_sentences(
                metabolism_text,
                [
                    "active metabolite",
                    "active metabolites",
                ],
            )
        )
        or None
    )

    adme["metabolism"]["inactive_metabolites"] = (
        " ".join(
            _matching_sentences(
                metabolism_text,
                [
                    "inactive metabolite",
                    "inactive metabolites",
                ],
            )
        )
        or None
    )

    adme["metabolism"]["drug_drug_metabolism_interactions"] = (
        " ".join(
            _matching_sentences(
                metabolism_text,
                [
                    "drug-drug",
                    "drug drug",
                    "metabolic interaction",
                    "enzyme inhibition",
                    "enzyme induction",
                ],
            )
        )
        or None
    )

    clearance_text = _join_text(clearance)
    half_life_text = _join_text(half_life)

    combined_elimination_text = " ".join(
        _unique(
            [
                elimination_text,
                route_text,
            ]
        )
    )

    adme["elimination"]["half_life"] = (
        _extract_half_life(
            half_life_text
        )
        or _extract_half_life(
            combined_elimination_text
        )
    )

    adme["elimination"]["clearance"] = (
        _extract_clearance(
            clearance_text,
            source_is_clearance_section=True,
        )
        or _extract_clearance(
            combined_elimination_text
        )
    )

    adme["elimination"]["renal_excretion"] = (
        _extract_renal_excretion(
            combined_elimination_text
        )
    )

    adme["elimination"]["fecal_biliary_excretion"] = (
        _extract_fecal_biliary_excretion(
            combined_elimination_text
        )
    )

    adme["elimination"]["percent_excreted_unchanged"] = (
        _extract_percent_excreted_unchanged(
            combined_elimination_text
        )
    )

    adme["elimination"]["route_of_elimination"] = (
        combined_elimination_text or None
    )

    return adme