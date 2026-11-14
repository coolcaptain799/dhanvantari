import re

from engine.pubchem import extract_pubchem_adme


def _as_items(value):
    if isinstance(value, list):
        return value

    if isinstance(value, dict):
        return [value]

    return []


def _unique(items):
    seen = set()
    result = []

    for item in items:
        if item in seen:
            continue

        seen.add(item)
        result.append(item)

    return result


def _sentences(text):
    if not isinstance(text, str):
        return []

    return [
        sentence.strip()
        for sentence in re.split(
            r"(?<=[.!?])\s+",
            text,
        )
        if sentence.strip()
    ]


def _make_empty():
    return {
        "primary": None,
        "supporting": [],
        "correlation_status": "no_evidence",
    }


def _make_evidence(
    value,
    evidence,
    evidence_label,
    unit=None,
):
    return {
        "value": value,
        "unit": unit,
        "source": "PubChem",
        "source_priority": 2,
        "evidence_type": "curated",
        "evidence": evidence_label,
        "raw_evidence": evidence,
    }


def _get_pharmacology_section(pubchem_data):
    if not isinstance(pubchem_data, dict):
        return None

    record = pubchem_data.get("Record", {})

    if not isinstance(record, dict):
        return None

    for section in record.get("Section", []):
        if not isinstance(section, dict):
            continue

        if section.get("TOCHeading") == "Pharmacology and Biochemistry":
            return section

    return None


def _get_subsection(pubchem_data, toc_heading):
    pharmacology = _get_pharmacology_section(
        pubchem_data
    )

    if not pharmacology:
        return None

    for subsection in pharmacology.get(
        "Section",
        [],
    ):
        if not isinstance(subsection, dict):
            continue

        if subsection.get("TOCHeading") == toc_heading:
            return subsection

    return None


def _extract_information_texts(section):
    texts = []

    if not isinstance(section, dict):
        return texts

    for info in section.get(
        "Information",
        [],
    ):
        if not isinstance(info, dict):
            continue

        value = info.get(
            "Value",
            {},
        )

        if not isinstance(value, dict):
            continue

        strings = value.get(
            "StringWithMarkup",
            [],
        )

        if not isinstance(strings, list):
            continue

        for item in strings:
            if not isinstance(item, dict):
                continue

            text = item.get("String")

            if isinstance(text, str) and text.strip():
                texts.append(text.strip())

    return _unique(texts)


def _collect_adme_texts(pubchem_result):
    texts = []

    for field in [
        "absorption",
        "route_of_elimination",
        "volume_of_distribution",
        "clearance",
        "supporting_information",
    ]:
        for item in _as_items(
            pubchem_result.get(field, [])
        ):
            text = item.get("text")

            if isinstance(text, str) and text.strip():
                texts.append(text.strip())

    return _unique(texts)


def _extract_food_effect(pubchem_result):
    result = _make_empty()

    texts = _collect_adme_texts(
        pubchem_result
    )

    matches = []

    for text in texts:
        for sentence in _sentences(text):
            lower = sentence.lower()

            if (
                any(
                    term in lower
                    for term in [
                        "food",
                        "meal",
                        "fed",
                        "fasting",
                        "fasted",
                    ]
                )
                and (
                    "absorption" in lower
                    or "absorbed" in lower
                )
                and any(
                    phrase in lower
                    for phrase in [
                        "delay",
                        "reduce",
                        "reduction",
                        "increase",
                        "effect",
                        "change",
                    ]
                )
            ):
                matches.append(sentence)

    matches = _unique(matches)

    if matches:
        evidence = " ".join(matches)

        result["primary"] = _make_evidence(
            value=evidence,
            evidence=evidence,
            evidence_label="PubChem PUG-View: Food Effect",
        )

        result["correlation_status"] = "single_source"

    return result


def _extract_cmax(pubchem_result):
    result = _make_empty()

    texts = _collect_adme_texts(
        pubchem_result
    )

    matches = []

    for text in texts:
        for sentence in _sentences(text):
            lower = sentence.lower()

            if any(
                phrase in lower
                for phrase in [
                    "cmax",
                    "peak serum concentration",
                    "peak plasma concentration",
                    "peak blood concentration",
                    "peak concentration",
                    "peak levels",
                ]
            ):
                matches.append(sentence)

    matches = _unique(matches)

    for match in matches:
        result["supporting"].append(
            _make_evidence(
                value=match,
                evidence=match,
                evidence_label=(
                    "PubChem PUG-View: "
                    "Contextual Peak Concentration Evidence"
                ),
            )
        )

    if result["supporting"]:
        result["correlation_status"] = "supporting_only"

    return result


def _extract_absorption_rate_mechanism(pubchem_data):
    return _make_empty()


def _extract_metabolism_evidence(pubchem_data):
    """
    Extract explicit general metabolism evidence.

    This function intentionally does NOT classify general
    metabolism statements as named metabolic pathways.

    Examples accepted:
        - rapidly metabolized
        - extensively metabolized
        - metabolism represents X% of eliminated dose
        - excreted as metabolites or their conjugates
        - phase II metabolites

    No enzyme or pathway is inferred from these statements.
    """

    result = _make_empty()

    texts = []

    route_section = _get_subsection(
        pubchem_data,
        "Absorption, Distribution and Excretion",
    )

    if route_section:
        texts.extend(
            _extract_information_texts(
                route_section
            )
        )

    metabolism_section = _get_subsection(
        pubchem_data,
        "Metabolism/Metabolites",
    )

    if metabolism_section:
        texts.extend(
            _extract_information_texts(
                metabolism_section
            )
        )

    texts = _unique(
        text
        for text in texts
        if isinstance(text, str)
        and text.strip()
    )

    matches = []

    for text in texts:
        for sentence in _sentences(text):
            lower = sentence.lower()

            explicit_metabolism = (
                "rapidly metabolized" in lower
                or "rapidly metabolised" in lower
                or "extensively metabolized" in lower
                or "extensively metabolised" in lower
                or "goes through metabolism" in lower
                or "undergoes metabolism" in lower
                or "underwent metabolism" in lower
                or "metabolized and eliminated" in lower
                or "metabolised and eliminated" in lower
                or "excreted as metabolites" in lower
                or "excreted as metabolite" in lower
                or "metabolites or their conjugates" in lower
                or "active phase ii metabolites" in lower
            )

            metabolism_percentage = bool(
                re.search(
                    r"\b\d+(?:\.\d+)?\s*%"
                    r".{0,80}"
                    r"\bmetabol",
                    lower,
                    flags=re.IGNORECASE,
                )
                or re.search(
                    r"\bmetabol"
                    r".{0,80}"
                    r"\b\d+(?:\.\d+)?\s*%",
                    lower,
                    flags=re.IGNORECASE,
                )
            )

            if (
                explicit_metabolism
                or metabolism_percentage
            ):
                matches.append(sentence)

    matches = _unique(matches)

    if matches:
        evidence = " ".join(matches)

        result["primary"] = _make_evidence(
            value=evidence,
            evidence=evidence,
            evidence_label=(
                "PubChem PUG-View: "
                "Explicit General Metabolism Evidence"
            ),
        )

        result["correlation_status"] = "single_source"

    return result


def _extract_metabolic_pathways(pubchem_data):
    result = _make_empty()

    subsection = _get_subsection(
        pubchem_data,
        "Human Metabolite Information",
    )

    if not subsection:
        return result

    pathways = []

    for metabolite_section in subsection.get(
        "Section",
        [],
    ):
        if not isinstance(metabolite_section, dict):
            continue

        if (
            metabolite_section.get("TOCHeading")
            != "Metabolite Pathways"
        ):
            continue

        pathways.extend(
            _extract_information_texts(
                metabolite_section
            )
        )

    pathways = _unique(pathways)

    if pathways:
        evidence = "; ".join(pathways)

        result["primary"] = _make_evidence(
            value=evidence,
            evidence=evidence,
            evidence_label=(
                "PubChem PUG-View: "
                "Human Metabolite Information / "
                "Metabolite Pathways"
            ),
        )

        result["primary"]["source_detail"] = "HMDB"

        result["correlation_status"] = "single_source"

    return result


def _extract_metabolizing_enzymes(pubchem_data):
    result = _make_empty()

    subsection = _get_subsection(
        pubchem_data,
        "Metabolism/Metabolites",
    )

    texts = []

    if subsection:
        texts.extend(
            _extract_information_texts(
                subsection
            )
        )

    if not texts:
        try:
            adme_result = extract_pubchem_adme(
                pubchem_data
            )

            texts.extend(
                item.get("text", "")
                for item in _as_items(
                    adme_result.get(
                        "supporting_information",
                        [],
                    )
                )
            )

        except Exception:
            pass

    texts = _unique(
        text
        for text in texts
        if isinstance(text, str)
        and text.strip()
    )

    enzyme_sentences = []

    enzyme_patterns = [
        r"\bcyp\d+[a-z0-9]*\b",
        r"\bcytochrome\s+p450\b",
        r"\bugt\d+[a-z0-9]*\b",
        r"\bsult\d+[a-z0-9]*\b",
        r"\bglucuronidation\b",
        r"\bsulfation\b",
        r"\bsulfotransferase\b",
        r"\bglutathione\b",
        r"\bepoxide\s+hydrolase\b",
    ]

    for text in texts:
        for sentence in _sentences(text):
            lower = sentence.lower()

            if any(
                re.search(
                    pattern,
                    lower,
                )
                for pattern in enzyme_patterns
            ):
                enzyme_sentences.append(
                    sentence
                )

    enzyme_sentences = _unique(
        enzyme_sentences
    )

    if enzyme_sentences:
        evidence = " ".join(
            enzyme_sentences
        )

        result["primary"] = _make_evidence(
            value=evidence,
            evidence=evidence,
            evidence_label=(
                "PubChem PUG-View: "
                "Metabolism/Metabolites "
                "Enzyme Evidence"
            ),
        )

        result["correlation_status"] = "single_source"

    return result


def _extract_half_life(
    pubchem_data,
    pubchem_result,
):
    result = _make_empty()

    subsection = _get_subsection(
        pubchem_data,
        "Biological Half-Life",
    )

    if subsection:
        texts = _extract_information_texts(
            subsection
        )

        if texts:
            evidence = " ".join(texts)

            result["primary"] = _make_evidence(
                value=evidence,
                evidence=evidence,
                evidence_label=(
                    "PubChem PUG-View: "
                    "Biological Half-Life"
                ),
            )

            result["correlation_status"] = (
                "single_source"
            )

            return result

    texts = _collect_adme_texts(
        pubchem_result
    )

    matches = []

    for text in texts:
        for sentence in _sentences(text):
            lower = sentence.lower()

            if (
                "half-life" in lower
                or "half life" in lower
            ):
                matches.append(sentence)

    matches = _unique(matches)

    if matches:
        evidence = " ".join(matches)

        result["primary"] = _make_evidence(
            value=evidence,
            evidence=evidence,
            evidence_label=(
                "PubChem PUG-View: "
                "Biological Half-Life "
                "Supporting Evidence"
            ),
        )

        result["correlation_status"] = (
            "supporting_only"
        )

    return result


def _extract_clearance(pubchem_result):
    result = _make_empty()

    clearance = pubchem_result.get(
        "clearance",
        [],
    )

    matches = []

    for item in _as_items(clearance):
        text = item.get("text")

        if isinstance(text, str) and text.strip():
            matches.append(text.strip())

    matches = _unique(matches)

    if matches:
        evidence = " ".join(matches)

        result["primary"] = _make_evidence(
            value=evidence,
            evidence=evidence,
            evidence_label=(
                "PubChem PUG-View: Clearance"
            ),
        )

        result["correlation_status"] = (
            "single_source"
        )

    return result


def _extract_renal_excretion(pubchem_result):
    result = _make_empty()

    route = pubchem_result.get(
        "route_of_elimination",
        [],
    )

    matches = []

    for item in _as_items(route):
        text = item.get("text")

        if not isinstance(text, str):
            continue

        for sentence in _sentences(text):
            lower = sentence.lower()

            if (
                "urine" in lower
                or "urinary" in lower
            ):
                matches.append(sentence)

    matches = _unique(matches)

    if matches:
        evidence = " ".join(matches)

        result["primary"] = _make_evidence(
            value=evidence,
            evidence=evidence,
            evidence_label=(
                "PubChem PUG-View: "
                "Renal Excretion"
            ),
        )

        result["correlation_status"] = (
            "single_source"
        )

    return result


def _extract_fecal_biliary_excretion(
    pubchem_result,
):
    result = _make_empty()

    route = pubchem_result.get(
        "route_of_elimination",
        [],
    )

    matches = []

    for item in _as_items(route):
        text = item.get("text")

        if not isinstance(text, str):
            continue

        for sentence in _sentences(text):
            lower = sentence.lower()

            if (
                "biliary" in lower
                or "bile" in lower
                or "fecal" in lower
                or "faecal" in lower
            ):
                matches.append(sentence)

    matches = _unique(matches)

    if matches:
        evidence = " ".join(matches)

        result["primary"] = _make_evidence(
            value=evidence,
            evidence=evidence,
            evidence_label=(
                "PubChem PUG-View: "
                "Biliary/Fecal Excretion"
            ),
        )

        result["correlation_status"] = (
            "single_source"
        )

    return result


def _extract_percent_excreted_unchanged(
    pubchem_result,
):
    result = _make_empty()

    route = pubchem_result.get(
        "route_of_elimination",
        [],
    )

    matches = []

    for item in _as_items(route):
        text = item.get("text")

        if not isinstance(text, str):
            continue

        for sentence in _sentences(text):
            lower = sentence.lower()

            has_percentage = bool(
                re.search(
                    r"\b\d+(?:\.\d+)?\s*%",
                    lower,
                )
            )

            explicit_unchanged = (
                "unchanged" in lower
                and (
                    "excret" in lower
                    or "eliminat" in lower
                )
            )

            free_unconjugated = (
                "free (unconjugated)" in lower
                and "excret" in lower
            )

            mixed_components = (
                "unchanged drug" in lower
                and (
                    "and active" in lower
                    or "and metabolite" in lower
                    or "and conjugate" in lower
                )
            )

            if (
                has_percentage
                and (
                    explicit_unchanged
                    or free_unconjugated
                )
                and not mixed_components
            ):
                matches.append(sentence)

    matches = _unique(matches)

    if matches:
        evidence = " ".join(matches)

        percentage_match = re.search(
            r"(?:less than|more than|at least)?\s*"
            r"(\d+(?:\.\d+)?)\s*%",
            evidence,
            flags=re.IGNORECASE,
        )

        if percentage_match:
            number = percentage_match.group(1)

            prefix_match = re.search(
                r"\b(less than|more than|at least)\s+"
                + re.escape(number)
                + r"\s*%",
                evidence,
                flags=re.IGNORECASE,
            )

            if prefix_match:
                value = (
                    prefix_match.group(1)
                    + " "
                    + number
                    + "%"
                )
            else:
                value = number + "%"

            result["primary"] = _make_evidence(
                value=value,
                evidence=evidence,
                evidence_label=(
                    "PubChem PUG-View: "
                    "Percent Excreted Unchanged"
                ),
                unit="percent",
            )

            result["correlation_status"] = (
                "single_source"
            )

    return result


def _extract_bbb_penetration(pubchem_data):
    return _make_empty()


def extract_pubchem_missing_data(pubchem_data):
    """
    Generic PubChem evidence-completion layer.

    This function does not modify:
        engine.pubchem_mapper.py
        engine.pubchem.py

    Scientific rule:
        General metabolism evidence is kept separate from
        named metabolic pathways and named metabolizing enzymes.
    """

    if not isinstance(pubchem_data, dict):
        raise TypeError(
            "pubchem_data must be the original PubChem JSON dictionary."
        )

    pubchem_result = extract_pubchem_adme(
        pubchem_data
    )

    return {
        "absorption": {
            "food_effect":
                _extract_food_effect(
                    pubchem_result
                ),

            "cmax":
                _extract_cmax(
                    pubchem_result
                ),

            "absorption_rate_mechanism":
                _extract_absorption_rate_mechanism(
                    pubchem_data
                ),
        },

        "distribution": {
            "bbb_penetration":
                _extract_bbb_penetration(
                    pubchem_data
                ),
        },

        "metabolism": {
            "metabolism_evidence":
                _extract_metabolism_evidence(
                    pubchem_data
                ),

            "metabolic_pathways":
                _extract_metabolic_pathways(
                    pubchem_data
                ),

            "metabolizing_enzymes":
                _extract_metabolizing_enzymes(
                    pubchem_data
                ),
        },

        "elimination": {
            "half_life":
                _extract_half_life(
                    pubchem_data,
                    pubchem_result,
                ),

            "clearance":
                _extract_clearance(
                    pubchem_result
                ),

            "renal_excretion":
                _extract_renal_excretion(
                    pubchem_result
                ),

            "percent_excreted_unchanged":
                _extract_percent_excreted_unchanged(
                    pubchem_result
                ),

            "fecal_biliary_excretion":
                _extract_fecal_biliary_excretion(
                    pubchem_result
                ),
        },
    }