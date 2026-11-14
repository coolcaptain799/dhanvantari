import re
from itertools import combinations


NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}


def _normalize_unit(unit):
    if not unit:
        return ""

    unit = str(unit).strip().lower()

    aliases = {
        "h": "hours",
        "hr": "hours",
        "hrs": "hours",
        "hour": "hours",
        "hours": "hours",
        "min": "minutes",
        "mins": "minutes",
        "minute": "minutes",
        "minutes": "minutes",
        "sec": "seconds",
        "secs": "seconds",
        "second": "seconds",
        "seconds": "seconds",
        "day": "days",
        "days": "days",
        "l": "l",
        "liter": "l",
        "liters": "l",
        "litre": "l",
        "litres": "l",
        "ml": "ml",
        "milliliter": "ml",
        "milliliters": "ml",
        "millilitre": "ml",
        "millilitres": "ml",
        "mg": "mg",
        "g": "g",
        "mcg": "mcg",
        "µg": "mcg",
        "%": "%",
    }

    return aliases.get(unit, unit)


def _number_word_to_number(text):
    if not isinstance(text, str):
        return text

    result = text.lower()

    for word, number in sorted(
        NUMBER_WORDS.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        result = re.sub(
            rf"\b{re.escape(word)}\b",
            str(number),
            result,
        )

    return result


def _clean_numeric_text(text):
    if not text:
        return ""

    text = _number_word_to_number(str(text))
    text = text.lower()

    text = text.replace("–", "-")
    text = text.replace("—", "-")
    text = text.replace("approximately", "about")
    text = text.replace("approx.", "about")

    return text.strip()


def _extract_half_life_text(value):
    text = _clean_numeric_text(value)

    if not text:
        return None

    match = re.search(
        r"\bhalf[\s-]*life\b",
        text,
        flags=re.IGNORECASE,
    )

    if not match:
        return None

    extracted = text[match.start():]

    sentence_match = re.search(
        r"[.!?](?:\s|$)",
        extracted,
    )

    if sentence_match:
        extracted = extracted[:sentence_match.start()]

    semicolon_match = re.search(
        r";",
        extracted,
    )

    if semicolon_match:
        extracted = extracted[:semicolon_match.start()]

    return extracted.strip()


def _extract_field_specific_text(value, field_name):
    if value is None:
        return None

    text = str(value)

    if field_name == "elimination.half_life":
        extracted = _extract_half_life_text(text)

        if extracted:
            return extracted

    return text


def _extract_numeric_expression(text):
    """
    Extract numeric values while supporting units/symbols
    between numbers in ranges.

    Examples:
        1.8 to 2.0 hours
        1.8-2.0 hours
        45% to 79%
        15-30 min
        about 2 hr
        0.9L/kg
        0.27 L/h/kg
    """

    if not text:
        return None

    text = _clean_numeric_text(text)

    # ---------------------------------------------------------
    # Percentage ranges
    # ---------------------------------------------------------

    percentage_range = re.search(
        r"(?<![\w.])"
        r"(-?\d+(?:\.\d+)?)"
        r"\s*%"
        r"\s*(?:to|-)"
        r"\s*"
        r"(-?\d+(?:\.\d+)?)"
        r"\s*%",
        text,
    )

    if percentage_range:
        return {
            "type": "range",
            "minimum": float(
                percentage_range.group(1)
            ),
            "maximum": float(
                percentage_range.group(2)
            ),
            "unit": "%",
        }

    # ---------------------------------------------------------
    # General numeric ranges
    # ---------------------------------------------------------

    range_match = re.search(
        r"(?<![\w.])"
        r"(-?\d+(?:\.\d+)?)"
        r"\s*(?:to|-)"
        r"\s*"
        r"(-?\d+(?:\.\d+)?)"
        r"(?![\w.])",
        text,
    )

    if range_match:
        return {
            "type": "range",
            "minimum": float(
                range_match.group(1)
            ),
            "maximum": float(
                range_match.group(2)
            ),
        }

    # ---------------------------------------------------------
    # Single numeric value
    # ---------------------------------------------------------

    single_match = re.search(
        r"(?<![\w.])"
        r"(-?\d+(?:\.\d+)?)"
        r"(?=[A-Za-zÂµ%/]|[\s.,;:)]|$)",
        text,
    )

    if single_match:
        value = float(
            single_match.group(1)
        )

        return {
            "type": "single",
            "minimum": value,
            "maximum": value,
        }

    return None

def _extract_unit(
    text,
    explicit_unit=None,
    numeric=None,
):
    """
    Determine the unit associated with the extracted value.

    Priority:
    1. Explicit evidence unit.
    2. Unit directly attached to the extracted numeric value.
    3. Percentage unit directly associated with the value.
    4. Other textual units.
    """

    if explicit_unit:
        return _normalize_unit(
            explicit_unit
        )

    if not text:
        return ""

    text = str(text).lower()

    # ---------------------------------------------------------
    # Direct unit association with the extracted number
    # ---------------------------------------------------------
    #
    # This prevents:
    #
    #     0.27 L/h/kg
    #
    # from being interpreted as "hours" merely because
    # the character "h" occurs inside the compound unit.
    #
    # It also handles units attached directly to numbers:
    #
    #     0.9L/kg
    #     15 mg/kg
    #     90%
    #
    if numeric:
        minimum = numeric.get("minimum")

        if minimum is not None:
            number_text = str(minimum)

            number_match = re.search(
                re.escape(number_text),
                text,
            )

            if number_match:
                start = number_match.start()
                end = number_match.end()

                after = text[end:]

                # Compound pharmacokinetic units.
                compound_unit_patterns = [
                    (
                        r"^\s*l\s*/\s*h\s*/\s*kg\b",
                        "l/h/kg",
                    ),
                    (
                        r"^\s*l\s*/\s*kg\b",
                        "l/kg",
                    ),
                    (
                        r"^\s*ml\s*/\s*h\s*/\s*kg\b",
                        "ml/h/kg",
                    ),
                    (
                        r"^\s*ml\s*/\s*kg\b",
                        "ml/kg",
                    ),
                    (
                        r"^\s*mg\s*/\s*kg\b",
                        "mg/kg",
                    ),
                    (
                        r"^\s*mcg\s*/\s*kg\b",
                        "mcg/kg",
                    ),
                ]

                for pattern, unit_name in (
                    compound_unit_patterns
                ):
                    if re.match(
                        pattern,
                        after,
                    ):
                        return unit_name

                # Percentage directly associated with
                # the extracted value.
                if re.match(
                    r"^\s*%",
                    after,
                ):
                    return "%"

                # Simple units directly associated
                # with the extracted value.
                simple_unit_patterns = [
                    (
                        r"^\s*(?:hours?|hrs?|hr|h)\b",
                        "hours",
                    ),
                    (
                        r"^\s*(?:minutes?|mins?|min)\b",
                        "minutes",
                    ),
                    (
                        r"^\s*(?:seconds?|secs?|sec)\b",
                        "seconds",
                    ),
                    (
                        r"^\s*(?:days?)\b",
                        "days",
                    ),
                    (
                        r"^\s*ml\b",
                        "ml",
                    ),
                    (
                        r"^\s*(?:liters?|litres?|l)\b",
                        "l",
                    ),
                    (
                        r"^\s*mg\b",
                        "mg",
                    ),
                    (
                        r"^\s*mcg\b",
                        "mcg",
                    ),
                    (
                        r"^\s*µg\b",
                        "mcg",
                    ),
                ]

                for pattern, unit_name in (
                    simple_unit_patterns
                ):
                    if re.match(
                        pattern,
                        after,
                    ):
                        return unit_name

    # ---------------------------------------------------------
    # Percentage
    # ---------------------------------------------------------

    if numeric and numeric.get("unit") == "%":
        return "%"

    # ---------------------------------------------------------
    # Fallback textual unit detection
    # ---------------------------------------------------------

    time_patterns = [
        (r"\b(hours?|hrs?|hr)\b", "hours"),
        (r"\bminutes?\b", "minutes"),
        (r"\bseconds?\b", "seconds"),
        (r"\bdays?\b", "days"),
    ]

    for pattern, unit_name in time_patterns:
        if re.search(
            pattern,
            text,
        ):
            return unit_name

    other_patterns = [
        (r"\bmillilit(?:er|re)s?\b", "ml"),
        (r"\bml\b", "ml"),
        (r"\bliters?\b", "l"),
        (r"\blitres?\b", "l"),
        (r"\bmg\b", "mg"),
        (r"\bmcg\b", "mcg"),
        (r"\bµg\b", "mcg"),
    ]

    for pattern, unit_name in other_patterns:
        if re.search(
            pattern,
            text,
        ):
            return unit_name

    return ""


def _extract_population_context(evidence):
    """
    Extract only explicit population/species context.
    Unknown or absent context remains unknown; it is never guessed.
    """
    explicit = {}
    if isinstance(evidence, dict):
        for key in ("population", "species", "study_population"):
            value = evidence.get(key)
            if isinstance(value, str) and value.strip():
                explicit[key] = value.strip().lower()

    text_parts = []
    if isinstance(evidence, str):
        text_parts.append(evidence)
    elif isinstance(evidence, dict):
        for key in ("text", "section_text", "description", "study_population", "population", "species"):
            value = evidence.get(key)
            if isinstance(value, str):
                text_parts.append(value)

    text = " ".join(text_parts).lower()
    if not explicit and text:
        if re.search(r"\b(rats?|mice|mouse|murine|dogs?|canine|monkeys?|primates?|rabbits?|feline|cats?)\b", text):
            explicit["species"] = "animal"
        elif re.search(r"\bhumans?|healthy volunteers?|human subjects?\b", text):
            explicit["species"] = "human"

        if re.search(r"\b(paediatric|pediatric|children|child|adolescents?)\b", text):
            explicit["population"] = "paediatric"
        elif re.search(r"\b(adults?|adult patients?)\b", text):
            explicit["population"] = "adult"

    normalized = {}
    for key, value in explicit.items():
        val = re.sub(r"\s+", " ", value.strip().lower())
        if key == "species":
            if re.search(r"\b(human|humans|people|volunteers?)\b", val):
                val = "human"
            elif re.search(r"\b(animal|rat|rats|mouse|mice|murine|dog|dogs|canine|monkey|monkeys|rabbit|rabbits|cat|cats|feline)\b", val):
                val = "animal"
        if key == "population":
            if re.search(r"\b(paediatric|pediatric|children|child|adolescent)\b", val):
                val = "paediatric"
            elif re.search(r"\b(adult|adults)\b", val):
                val = "adult"
        normalized[key] = val
    return normalized


def _population_context_compatibility(evidence_a, evidence_b):
    context_a = _extract_population_context(evidence_a)
    context_b = _extract_population_context(evidence_b)
    mismatches = []
    for key in set(context_a).intersection(context_b):
        if context_a[key] != context_b[key]:
            mismatches.append(key)
    if mismatches:
        return "context_incompatible", context_a, context_b, mismatches
    return "context_not_known_incompatible", context_a, context_b, []


def normalize_comparison_value(
    value,
    unit=None,
    field_name=None,
):
    if value is None:
        return None

    original_text = str(value)

    comparison_text = _extract_field_specific_text(
        original_text,
        field_name,
    )

    if not comparison_text:
        comparison_text = original_text

    # ---------------------------------------------------------
    # Qualitative semantic fields
    # ---------------------------------------------------------
    #
    # These fields may contain multiple numbers describing
    # different concepts. Do not reduce them to the first
    # numeric expression.
    #
    if field_name in {
        "elimination.renal_excretion",
        "elimination.route_of_elimination",
        "absorption.food_effect",
        "absorption.absorption_rate_mechanism",
    }:
        return {
            "type": "qualitative",
            "minimum": None,
            "maximum": None,
            "unit": "",
            "text": original_text,
            "comparison_text": comparison_text,
        }

    numeric = _extract_numeric_expression(
        comparison_text
    )

    if numeric is None:
        return {
            "type": "qualitative",
            "minimum": None,
            "maximum": None,
            "unit": _extract_unit(
                comparison_text,
                unit,
                None,
            ),
            "text": original_text,
            "comparison_text": comparison_text,
        }

    detected_unit = _extract_unit(
        comparison_text,
        unit,
        numeric,
    )

    return {
        "type": numeric["type"],
        "minimum": numeric["minimum"],
        "maximum": numeric["maximum"],
        "unit": detected_unit,
        "text": original_text,
        "comparison_text": comparison_text,
    }

    detected_unit = _extract_unit(
        comparison_text,
        unit,
        numeric,
    )

    return {
        "type": numeric["type"],
        "minimum": numeric["minimum"],
        "maximum": numeric["maximum"],
        "unit": detected_unit,
        "text": original_text,
        "comparison_text": comparison_text,
    }


def _convert_to_common_time_unit(
    minimum,
    maximum,
    unit,
):
    if unit == "hours":
        return minimum, maximum

    if unit == "minutes":
        return (
            minimum / 60.0,
            maximum / 60.0,
        )

    if unit == "seconds":
        return (
            minimum / 3600.0,
            maximum / 3600.0,
        )

    if unit == "days":
        return (
            minimum * 24.0,
            maximum * 24.0,
        )

    return minimum, maximum


def _ranges_overlap(
    minimum_a,
    maximum_a,
    minimum_b,
    maximum_b,
):
    return (
        max(
            minimum_a,
            minimum_b,
        )
        <=
        min(
            maximum_a,
            maximum_b,
        )
    )


def _contains_any(
    text,
    terms,
):
    return any(
        term in text
        for term in terms
    )


def compare_normalized_values(
    value_a,
    value_b,
    field_name=None,
):
    if not value_a or not value_b:
        return "insufficient_information"

    text_a = str(
        value_a.get(
            "comparison_text",
            "",
        )
    ).lower()

    text_b = str(
        value_b.get(
            "comparison_text",
            "",
        )
    ).lower()

    # =========================================================
    # SEMANTIC FIELD COMPARISON
    # =========================================================

    if field_name == "elimination.renal_excretion":

        renal_terms = [
            "urine",
            "urinary",
            "renal",
            "kidney",
            "excreted in the urine",
            "eliminated in the urine",
            "recovered in the urine",
        ]

        has_a = _contains_any(
            text_a,
            renal_terms,
        )

        has_b = _contains_any(
            text_b,
            renal_terms,
        )

        if has_a and has_b:
            return "qualitative_agreement"

    if field_name == "elimination.route_of_elimination":

        route_terms = [
            "urine",
            "urinary",
            "renal",
            "feces",
            "fecal",
            "bile",
            "biliary",
            "stool",
        ]

        matches_a = {
            term
            for term in route_terms
            if term in text_a
        }

        matches_b = {
            term
            for term in route_terms
            if term in text_b
        }

        if (
            matches_a
            and matches_b
            and matches_a.intersection(
                matches_b
            )
        ):
            return "qualitative_agreement"

    if field_name == "absorption.food_effect":

        food_terms = [
            "food",
            "meal",
            "fed",
            "fasted",
            "fasting",
        ]

        if (
            _contains_any(
                text_a,
                food_terms,
            )
            and _contains_any(
                text_b,
                food_terms,
            )
        ):
            return "qualitative_agreement"

    if field_name == "absorption.absorption_rate_mechanism":

        absorption_terms = [
            "absorption",
            "absorbed",
            "rapid",
            "slow",
            "rate",
        ]

        if (
            _contains_any(
                text_a,
                absorption_terms,
            )
            and _contains_any(
                text_b,
                absorption_terms,
            )
        ):
            return "qualitative_agreement"

    # =========================================================
    # QUALITATIVE COMPARISON
    # =========================================================

    type_a = value_a.get("type")
    type_b = value_b.get("type")

    if (
        type_a == "qualitative"
        or type_b == "qualitative"
    ):
        if not text_a or not text_b:
            return "insufficient_information"

        if text_a == text_b:
            return "qualitative_agreement"

        return "qualitative_difference"

    # =========================================================
    # NUMERIC COMPARISON
    # =========================================================

    unit_a = value_a.get(
        "unit",
        "",
    )

    unit_b = value_b.get(
        "unit",
        "",
    )

    minimum_a = value_a.get(
        "minimum"
    )

    maximum_a = value_a.get(
        "maximum"
    )

    minimum_b = value_b.get(
        "minimum"
    )

    maximum_b = value_b.get(
        "maximum"
    )

    if (
        minimum_a is None
        or maximum_a is None
        or minimum_b is None
        or maximum_b is None
    ):
        return "insufficient_information"

    time_units = {
        "hours",
        "minutes",
        "seconds",
        "days",
    }

    if (
        unit_a in time_units
        and unit_b in time_units
    ):
        (
            minimum_a,
            maximum_a,
        ) = _convert_to_common_time_unit(
            minimum_a,
            maximum_a,
            unit_a,
        )

        (
            minimum_b,
            maximum_b,
        ) = _convert_to_common_time_unit(
            minimum_b,
            maximum_b,
            unit_b,
        )

    elif unit_a != unit_b:

        if (
            not unit_a
            or not unit_b
        ):
            return "unit_context_incompatible"

        return "unit_context_incompatible"

    if (
        minimum_a == minimum_b
        and maximum_a == maximum_b
    ):
        return "agreement"

    if _ranges_overlap(
        minimum_a,
        maximum_a,
        minimum_b,
        maximum_b,
    ):
        return "overlap"

    return "difference"


def _comparison_observed_difference(
    value_a,
    value_b,
):
    if not value_a or not value_b:
        return None

    if (
        value_a.get("type")
        != "single"
        or value_b.get("type")
        != "single"
    ):
        return None

    minimum_a = value_a.get(
        "minimum"
    )

    minimum_b = value_b.get(
        "minimum"
    )

    if (
        minimum_a is None
        or minimum_b is None
    ):
        return None

    return abs(
        minimum_a - minimum_b
    )


def compare_field_evidence(
    candidates,
    field_name=None,
):
    if not candidates:
        return {
            "status": "no_evidence",
            "source_count": 0,
            "sources": [],
            "values": [],
            "normalized_values": [],
            "pairwise_comparisons": [],
            "observed_difference": None,
        }

    valid_candidates = [
        candidate
        for candidate in candidates
        if candidate is not None
    ]

    if not valid_candidates:
        return {
            "status": "no_evidence",
            "source_count": 0,
            "sources": [],
            "values": [],
            "normalized_values": [],
            "pairwise_comparisons": [],
            "observed_difference": None,
        }

    normalized_values = []

    for candidate in valid_candidates:

        value = getattr(
            candidate,
            "value",
            None,
        )

        unit = getattr(
            candidate,
            "unit",
            None,
        )

        normalized = normalize_comparison_value(
            value,
            unit,
            field_name=field_name,
        )

        normalized_values.append(
            normalized
        )

    pairwise_comparisons = []

    for (
        index_a,
        index_b,
    ) in combinations(
        range(
            len(valid_candidates)
        ),
        2,
    ):

        candidate_a = valid_candidates[
            index_a
        ]

        candidate_b = valid_candidates[
            index_b
        ]

        normalized_a = normalized_values[
            index_a
        ]

        normalized_b = normalized_values[
            index_b
        ]

        evidence_a = getattr(candidate_a, "evidence", None)
        evidence_b = getattr(candidate_b, "evidence", None)
        context_status, context_a, context_b, context_mismatches = (
            _population_context_compatibility(evidence_a, evidence_b)
        )

        if (
            field_name == "elimination.half_life"
            and context_status == "context_incompatible"
        ):
            comparison = "context_incompatible"
        else:
            comparison = compare_normalized_values(
                normalized_a,
                normalized_b,
                field_name=field_name,
            )

        pairwise_comparisons.append({
            "source_a": getattr(
                candidate_a,
                "source",
                None,
            ),
            "source_b": getattr(
                candidate_b,
                "source",
                None,
            ),
            "value_a": getattr(
                candidate_a,
                "value",
                None,
            ),
            "value_b": getattr(
                candidate_b,
                "value",
                None,
            ),
            "comparison": comparison,
            "context_a": context_a,
            "context_b": context_b,
            "context_mismatches": context_mismatches,
        })

    # =========================================================
    # OVERALL FIELD STATUS
    # =========================================================

    if len(valid_candidates) == 1:

        status = "single_source"

    else:

        comparisons = [
            item["comparison"]
            for item in pairwise_comparisons
        ]

        if all(
            comparison == "agreement"
            for comparison in comparisons
        ):
            status = "agreement"

        elif any(
            comparison == "overlap"
            for comparison in comparisons
        ):
            status = "overlap"

        elif (
            any(
                comparison
                == "qualitative_agreement"
                for comparison in comparisons
            )
            and not any(
                comparison
                in {
                    "difference",
                    "qualitative_difference",
                    "unit_context_incompatible",
                }
                for comparison in comparisons
            )
        ):
            status = "qualitative_agreement"

        elif all(
            comparison == "context_incompatible"
            for comparison in comparisons
        ):
            status = "incomparable"

        elif all(
            comparison
            in {
                "unit_context_incompatible",
                "insufficient_information",
                "context_incompatible",
            }
            for comparison in comparisons
        ):
            status = "incomparable"

        elif "context_incompatible" in comparisons:
            status = "mixed"

        else:
            status = "difference"

    observed_difference = None

    if len(normalized_values) >= 2:
        observed_difference = (
            _comparison_observed_difference(
                normalized_values[0],
                normalized_values[1],
            )
        )

    return {
        "status": status,
        "source_count": len(
            valid_candidates
        ),
        "sources": [
            getattr(
                candidate,
                "source",
                None,
            )
            for candidate
            in valid_candidates
        ],
        "values": [
            getattr(
                candidate,
                "value",
                None,
            )
            for candidate
            in valid_candidates
        ],
        "normalized_values":
            normalized_values,
        "pairwise_comparisons":
            pairwise_comparisons,
        "observed_difference":
            observed_difference,
    }