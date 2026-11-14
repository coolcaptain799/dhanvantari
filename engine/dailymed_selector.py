"""
DailyMed label selector for the ADME pipeline.

Selection strategy
------------------
1. Search DailyMed by generic name.
2. Keep only relevant labels.
3. Apply a conservative title-level combination filter.
4. Rank candidate metadata and retrieve only the highest-ranked bounded batch.
5. Validate active ingredients from the structured DailyMed SPL.
6. Exclude labels with multiple or mismatched active ingredients.
7. Extract sections only from validated single-ingredient labels.
8. Score scientific/PK content using both:
       - section titles
       - section text
9. Rank all successfully retrieved single-ingredient labels.
10. Select the strongest ADME-capable label.
11. Fall back transparently when no useful PK label exists.

Performance:
- Candidate discovery remains at max_pages=20 by default.
- Label retrieval is concurrent and bounded by DEFAULT_MAX_RETRIEVAL_CANDIDATES.
- Retrieved labels and extracted sections are cached in-process.
- Scientific selection logic is unchanged in principle.
- RxNorm is intentionally not involved here.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
import xml.etree.ElementTree as ET

from APIs.dailymed import (
    search_spls_by_generic_name,
    get_spl_by_setid,
    extract_spl_sections,
    extract_spl_product_metadata,
)

# ---------------------------------------------------------------------
# Performance configuration
# ---------------------------------------------------------------------

DEFAULT_MAX_WORKERS = 16
# Search can return hundreds of SPL records, while many APIs return
# consumer Drug Facts labels before prescription labels. A 20-label
# retrieval cap was too small: it could exclude every PK-rich label
# before scientific section scoring even ran. The default now covers
# the observed 81 single-ingredient acetaminophen candidates while
# remaining bounded for network and regression-test performance.
DEFAULT_MAX_RETRIEVAL_CANDIDATES = 100

_LABEL_CACHE = {}
_SECTION_CACHE = {}
_CACHE_LOCK = Lock()


# ---------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------

def _get_cached_label(setid):
    with _CACHE_LOCK:
        return _LABEL_CACHE.get(setid)


def _set_cached_label(setid, label):
    with _CACHE_LOCK:
        _LABEL_CACHE[setid] = label


def _get_cached_sections(setid):
    with _CACHE_LOCK:
        return _SECTION_CACHE.get(setid)


def _set_cached_sections(setid, sections):
    with _CACHE_LOCK:
        _SECTION_CACHE[setid] = sections


# ---------------------------------------------------------------------
# Identity / product classification
# ---------------------------------------------------------------------

def _is_combination_product(title):
    """
    Detect likely combination-product labels from title text.

    This is only an early candidate filter. Final product
    classification is performed from the structured DailyMed SPL
    active-ingredient data after label retrieval.
    """
    if not title:
        return False

    text = str(title).upper()

    combination_patterns = [
        " AND ",
        " WITH ",
        " PLUS ",
        " COMBINATION ",
        " / ",
        "/",
    ]

    for pattern in combination_patterns:
        if pattern in text:
            return True

    # Catch common brand/product titles that list multiple
    # ingredients inside parentheses, e.g.
    # TRIJARDY XR (EMPAGLIFLOZIN, LINAGLIPTIN,
    # METFORMIN HYDROCHLORIDE).
    start = text.find("(")
    while start != -1:
        end = text.find(")", start + 1)
        if end == -1:
            break

        group = text[start + 1:end]
        parts = [
            part.strip()
            for part in group.split(",")
            if part.strip()
        ]

        if len(parts) >= 2:
            return True

        start = text.find("(", end + 1)

    return False


def _local_name(tag):
    """Return an XML tag name without its namespace."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _normalize_match_text(text):
    """Normalize ingredient/generic text for conservative matching."""
    if text is None:
        return ""
    text = " ".join(str(text).split()).casefold()
    return text


def _names_match_requested_generic(ingredient_name, requested_generic_name):
    """
    Match a labeled active ingredient to the requested generic.

    Accepts common salt/chemical forms such as:
      metformin -> metformin hydrochloride
      amlodipine -> amlodipine besylate
      omeprazole -> omeprazole magnesium
      azithromycin -> azithromycin dihydrate
    """
    ingredient = _normalize_match_text(ingredient_name)
    requested = _normalize_match_text(requested_generic_name)

    if not ingredient or not requested:
        return False

    if ingredient == requested:
        return True

    if ingredient.startswith(requested + " "):
        return True

    # Handle simple parenthetical chemical-form notation without
    # treating arbitrary partial matches as identity matches.
    if ingredient.startswith(requested + "("):
        return True

    return False


def _extract_active_ingredients_from_spl(label, requested_generic_name=None):
    """
    Extract structured active ingredients from a DailyMed SPL XML label.

    DailyMed SPLs can encode active manufactured ingredients as
    ACTIM and active ingredient/base entries as ACTIB. IACT entries
    are inactive ingredients and are deliberately ignored.

    Returns a validation-oriented structure so the caller can preserve
    ingredient provenance and distinguish parsing failure from a true
    multi-ingredient label.
    """
    if not isinstance(label, dict):
        return None

    xml_text = label.get("data")
    if not isinstance(xml_text, str) or not xml_text.strip():
        return None

    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return None

    records = []
    seen = set()

    for element in root.iter():
        if _local_name(element.tag) != "ingredient":
            continue

        class_code = str(element.attrib.get("classCode", "")).upper()

        # IACT = inactive ingredient. Do not count it.
        if class_code == "IACT":
            continue

        # DailyMed SPL active ingredient encodings encountered here.
        if class_code not in {"ACTIB", "ACTIM"}:
            continue

        ingredient_name = None
        substance_code = None

        for child in element.iter():
            child_name = _local_name(child.tag)

            if child_name == "ingredientSubstance":
                # Prefer the direct substance name under this node.
                for nested in child:
                    if _local_name(nested.tag) == "name":
                        value = (nested.text or "").strip()
                        if value:
                            ingredient_name = value
                            break

                if ingredient_name is None:
                    for nested in child.iter():
                        if _local_name(nested.tag) == "name":
                            value = (nested.text or "").strip()
                            if value:
                                ingredient_name = value
                                break

                for nested in child.iter():
                    if _local_name(nested.tag) == "code":
                        code_value = nested.attrib.get("code")
                        if code_value:
                            substance_code = str(code_value)
                            break

                if ingredient_name:
                    break

        # Conservative fallback: direct name within the ingredient.
        if not ingredient_name:
            for child in element:
                if _local_name(child.tag) == "name":
                    value = (child.text or "").strip()
                    if value:
                        ingredient_name = value
                        break

        if not ingredient_name:
            continue

        normalized = _normalize_match_text(ingredient_name)
        if normalized in seen:
            continue
        seen.add(normalized)

        records.append({
            "name": ingredient_name,
            "class_code": class_code,
            "substance_code": substance_code,
        })

    ingredients = [record["name"] for record in records]

    validation = "single_ingredient" if len(ingredients) == 1 else (
        "combination_product" if len(ingredients) > 1 else "no_active_ingredient"
    )

    if len(ingredients) == 1 and requested_generic_name:
        if not _names_match_requested_generic(
            ingredients[0], requested_generic_name
        ):
            validation = "ingredient_mismatch"

    return {
        "active_ingredients": ingredients,
        "active_ingredient_count": len(ingredients),
        "ingredient_records": records,
        "ingredient_validation": validation,
    }


def _extract_active_ingredients(label):
    """Backward-compatible list-only active-ingredient extractor."""
    parsed = _extract_active_ingredients_from_spl(label)
    if parsed is None:
        return None
    return parsed.get("active_ingredients", [])


def _validate_single_ingredient_label(
    label,
    generic_name,
):
    """Validate structured DailyMed SPL active-ingredient identity."""
    parsed = _extract_active_ingredients_from_spl(
        label,
        requested_generic_name=generic_name,
    )

    if parsed is None:
        return {
            "status": "validation_error",
            "active_ingredients": [],
            "active_ingredient_count": None,
            "ingredient_records": [],
            "message": "Unable to parse DailyMed SPL active ingredients.",
        }

    validation = parsed.get("ingredient_validation")

    messages = {
        "combination_product": "DailyMed SPL contains multiple active ingredients.",
        "no_active_ingredient": "DailyMed SPL contains no structured active ingredient.",
        "ingredient_mismatch": "Single labeled ingredient does not match the requested generic name.",
    }

    return {
        "status": validation,
        "active_ingredients": parsed.get("active_ingredients", []),
        "active_ingredient_count": parsed.get("active_ingredient_count"),
        "ingredient_records": parsed.get("ingredient_records", []),
        "message": messages.get(validation),
    }


def _is_relevant_title(title, generic_name):
    """
    Check whether the DailyMed title contains
    the requested generic medicine.
    """
    if not title or not generic_name:
        return False

    return str(generic_name).upper() in str(title).upper()


# ---------------------------------------------------------------------
# Candidate metadata scoring
# ---------------------------------------------------------------------

def _score_label(title, generic_name):
    """
    Score candidate metadata.

    This score is deliberately weaker than the
    scientific section score.

    Identity gets priority over dosage-form preferences,
    but actual ADME content ultimately determines selection.
    """
    if not title:
        return -100, []

    title_upper = str(title).upper()
    generic_upper = str(generic_name).upper()

    score = 0
    reasons = []

    if generic_upper in title_upper:
        score += 20
        reasons.append("generic-name-match")

    if _is_combination_product(title):
        score -= 100
        reasons.append("combination-product")
        return score, reasons

    dosage_forms = [
        ("TABLET", 5),
        ("CAPSULE", 5),
        ("SUSPENSION", 5),
        ("SOLUTION", 4),
        ("CREAM", 4),
        ("OINTMENT", 4),
        ("GEL", 4),
        ("INJECTION", 4),
        ("INJECTABLE", 4),
        ("PATCH", 4),
        ("POWDER", 3),
        ("DROPS", 3),
    ]

    for form, points in dosage_forms:
        if form in title_upper:
            score += points
            reasons.append(form.lower())
            break

    return score, reasons


# ---------------------------------------------------------------------
# Section-content extraction
# ---------------------------------------------------------------------

def _section_text(section):
    """
    Extract searchable text from a DailyMed section.
    """
    if not isinstance(section, dict):
        return ""

    parts = []

    for key in (
        "title",
        "name",
        "section_title",
        "heading",
    ):
        value = section.get(key)

        if value:
            parts.append(str(value))

    for key in (
        "text",
        "content",
        "body",
        "description",
        "html",
        "xml",
        "value",
    ):
        value = section.get(key)

        if value:
            if isinstance(value, (list, tuple)):
                parts.extend(
                    str(item)
                    for item in value
                    if item is not None
                )
            else:
                parts.append(str(value))

    return " ".join(parts)


def _get_section_titles_and_text(sections):
    """
    Normalize extracted DailyMed sections into
    searchable title/text records.
    """
    if not isinstance(sections, dict):
        return []

    section_list = sections.get("sections", [])

    if not isinstance(section_list, list):
        return []

    normalized = []

    for section in section_list:
        if not isinstance(section, dict):
            continue

        title = ""

        for key in (
            "title",
            "name",
            "section_title",
            "heading",
        ):
            value = section.get(key)

            if value:
                title = str(value)
                break

        text = _section_text(section)

        normalized.append({
            "title": title.upper(),
            "text": text.upper(),
        })

    return normalized


# ---------------------------------------------------------------------
# Scientific / ADME scoring
# ---------------------------------------------------------------------

def _score_extracted_sections(sections):
    """
    Score an extracted DailyMed label for ADME usefulness.

    The selector does not require exact section naming.
    It searches both titles and content.
    """
    normalized_sections = _get_section_titles_and_text(
        sections
    )

    if not normalized_sections:
        return 0, [], {
            "section_count": 0,
            "pk_signal": False,
            "adme_signal_count": 0,
            "consumer_signal_count": 0,
        }

    score = 0
    reasons = []

    title_text = " ".join(
        item["title"]
        for item in normalized_sections
    )

    body_text = " ".join(
        item["text"]
        for item in normalized_sections
    )

    combined_text = title_text + " " + body_text

    strong_pk_patterns = [
        "PHARMACOKINETICS",
        "CLINICAL PHARMACOLOGY",
        "CLINICAL PHARMACOLOGY/PHARMACOKINETICS",
        "CLINICAL PHARMACOLOGY / PHARMACOKINETICS",
    ]

    strong_pk_found = False

    for pattern in strong_pk_patterns:
        if pattern in title_text:
            strong_pk_found = True
            score += 140
            reasons.append("pharmacokinetics-section")
            break

    if not strong_pk_found:
        content_pk_patterns = [
            "PHARMACOKINETIC",
            "ABSORPTION",
            "DISTRIBUTION",
            "METABOLISM",
            "ELIMINATION",
            "HALF-LIFE",
            "HALF LIFE",
            "PLASMA PROTEIN BINDING",
            "PROTEIN BINDING",
            "CLEARANCE",
            "EXCRET",
            "BIOAVAILABILITY",
            "C MAX",
            "CMAX",
            "T MAX",
            "TMAX",
        ]

        content_matches = []

        for pattern in content_pk_patterns:
            if pattern in combined_text:
                content_matches.append(pattern)

        if content_matches:
            score += min(
                120,
                25 * len(content_matches)
            )
            reasons.append("pharmacokinetic-content")

    adme_signals = [
        ("ABSORPTION", 25, "absorption-information"),
        ("DISTRIBUTION", 25, "distribution-information"),
        ("METABOLISM", 25, "metabolism-information"),
        ("ELIMINATION", 25, "elimination-information"),
        ("BIOAVAILABILITY", 20, "bioavailability-information"),
        ("HALF-LIFE", 20, "half-life-information"),
        ("HALF LIFE", 20, "half-life-information"),
        ("PROTEIN BINDING", 15, "protein-binding-information"),
        ("CLEARANCE", 15, "clearance-information"),
        ("EXCRET", 15, "excretion-information"),
    ]

    adme_signal_count = 0

    for pattern, points, reason in adme_signals:
        if pattern in combined_text:
            score += points
            adme_signal_count += 1

            if reason not in reasons:
                reasons.append(reason)

    supporting_sections = [
        ("DRUG INTERACTIONS", 15, "drug-interactions-section"),
        ("PRECAUTIONS", 10, "precautions-section"),
        ("WARNINGS", 8, "warnings-section"),
        ("ADVERSE REACTIONS", 5, "adverse-reactions-section"),
    ]

    for pattern, points, reason in supporting_sections:
        if pattern in title_text:
            score += points
            reasons.append(reason)

    consumer_patterns = [
        "PURPOSE",
        "USES",
        "DO NOT USE",
        "ASK A DOCTOR",
        "WHEN USING THIS PRODUCT",
        "DIRECTIONS",
        "INACTIVE INGREDIENTS",
        "QUESTIONS?",
    ]

    consumer_count = 0

    for pattern in consumer_patterns:
        if pattern in title_text:
            consumer_count += 1

    if consumer_count >= 3:
        score -= 40
        reasons.append("consumer-drug-facts-label")

    pk_signal = (
        strong_pk_found
        or adme_signal_count >= 2
        or any(
            pattern in combined_text
            for pattern in (
                "PHARMACOKINETIC",
                "BIOAVAILABILITY",
                "HALF-LIFE",
                "HALF LIFE",
                "CLEARANCE",
            )
        )
    )

    metadata = {
        "section_count": len(normalized_sections),
        "pk_signal": pk_signal,
        "adme_signal_count": adme_signal_count,
        "consumer_signal_count": consumer_count,
    }

    return score, reasons, metadata


# ---------------------------------------------------------------------
# Candidate discovery
# ---------------------------------------------------------------------

def get_daily_med_candidates(
    generic_name,
    max_pages=20,
    page_size=20
):
    """
    Search DailyMed by generic name and collect
    relevant candidate labels.
    """
    if not generic_name:
        return {
            "status": "error",
            "message": "Generic name cannot be empty.",
            "candidates": [],
        }

    all_candidates = []

    for page in range(1, max_pages + 1):
        try:
            result = search_spls_by_generic_name(
                generic_name,
                page=page,
                page_size=page_size,
            )

        except TypeError:
            try:
                result = search_spls_by_generic_name(
                    generic_name
                )
            except Exception:
                continue

        except Exception:
            continue

        if not isinstance(result, dict):
            continue

        if result.get("status") != "success":
            continue

        data = result.get("data", [])

        if not isinstance(data, list):
            continue

        for item in data:
            if not isinstance(item, dict):
                continue

            title = item.get("title", "")

            setid = (
                item.get("setid")
                or item.get("set_id")
            )

            if not setid:
                continue

            if not _is_relevant_title(
                title,
                generic_name
            ):
                continue

            score, reasons = _score_label(
                title,
                generic_name
            )

            candidate = {
                "setid": setid,
                "title": title,
                "spl_version": item.get(
                    "spl_version"
                ),
                "published_date": item.get(
                    "published_date"
                ),
                "score": score,
                "score_reasons": reasons,
                "combination_product":
                    _is_combination_product(title),
            }

            all_candidates.append(candidate)

    if not all_candidates:
        return {
            "status": "not_found",
            "message": (
                "No relevant DailyMed labels were found."
            ),
            "candidates": [],
        }

    unique_candidates = {}

    for candidate in all_candidates:
        setid = candidate.get("setid")

        if setid:
            unique_candidates[setid] = candidate

    all_candidates = list(
        unique_candidates.values()
    )

    all_candidates.sort(
        key=lambda x: x.get("score", -100),
        reverse=True,
    )

    return {
        "status": "success",
        "generic_name": generic_name,
        "candidate_count": len(all_candidates),
        "candidates": all_candidates,
    }


# ---------------------------------------------------------------------
# Concurrent candidate retrieval
# ---------------------------------------------------------------------

def _retrieve_candidate(candidate):
    """
    Retrieve one DailyMed candidate and extract sections.

    This worker is intentionally self-contained so it can
    safely run inside ThreadPoolExecutor.
    """
    setid = candidate.get("setid")

    if not setid:
        return {
            "candidate": candidate,
            "status": "not_retrievable",
            "label": None,
            "sections": None,
            "message": "Missing setid.",
        }

    cached_label = _get_cached_label(setid)

    if cached_label is not None:
        label = cached_label
    else:
        try:
            label = get_spl_by_setid(setid)
        except Exception as e:
            return {
                "candidate": candidate,
                "status": "error",
                "label": None,
                "sections": None,
                "message": str(e),
            }

        _set_cached_label(setid, label)

    if not (
        isinstance(label, dict)
        and label.get("status") == "success"
    ):
        return {
            "candidate": candidate,
            "status": "not_retrievable",
            "label": label,
            "sections": None,
            "message": None,
        }

    ingredient_validation = _validate_single_ingredient_label(
        label,
        candidate.get("generic_name")
        or candidate.get("requested_generic_name")
        or "",
    )

    # The candidate object normally does not carry the requested
    # generic name, so get_first_retrievable_label injects it before
    # submitting the worker.
    candidate["active_ingredients"] = ingredient_validation.get(
        "active_ingredients", []
    )
    candidate["active_ingredient_count"] = ingredient_validation.get(
        "active_ingredient_count"
    )
    candidate["ingredient_validation"] = ingredient_validation.get(
        "status"
    )
    candidate["ingredient_records"] = ingredient_validation.get(
        "ingredient_records", []
    )

    if ingredient_validation.get("status") != "single_ingredient":
        candidate["combination_product"] = (
            ingredient_validation.get("status")
            == "combination_product"
        )

        return {
            "candidate": candidate,
            "status": ingredient_validation.get("status"),
            "label": label,
            "sections": None,
            "message": ingredient_validation.get("message"),
        }

    candidate["combination_product"] = False

    cached_sections = _get_cached_sections(setid)

    if cached_sections is not None:
        extracted_sections = cached_sections
    else:
        try:
            extracted_sections = extract_spl_sections(
                label
            )
        except Exception as e:
            return {
                "candidate": candidate,
                "status": "section_extraction_error",
                "label": label,
                "sections": None,
                "message": str(e),
            }

        _set_cached_sections(
            setid,
            extracted_sections
        )

    if not (
        isinstance(extracted_sections, dict)
        and extracted_sections.get("status") == "success"
    ):
        return {
            "candidate": candidate,
            "status": "sections_unavailable",
            "label": label,
            "sections": extracted_sections,
            "message": None,
        }

    return {
        "candidate": candidate,
        "status": "success",
        "label": label,
        "sections": extracted_sections,
        "message": None,
    }


# ---------------------------------------------------------------------
# Scientific label selection
# ---------------------------------------------------------------------

def get_first_retrievable_label(
    generic_name,
    max_pages=20,
    page_size=20,
    max_workers=DEFAULT_MAX_WORKERS,
    max_retrieval_candidates=DEFAULT_MAX_RETRIEVAL_CANDIDATES,
):
    """
    Select the strongest retrievable single-ingredient
    DailyMed label for ADME extraction.

    All eligible candidates are evaluated, preserving
    the original scientific-selection behavior.

    Network retrieval is performed concurrently to avoid
    the previous sequential DailyMed bottleneck.
    """
    candidates_result = get_daily_med_candidates(
        generic_name,
        max_pages=max_pages,
        page_size=page_size,
    )

    if candidates_result.get("status") != "success":
        return {
            "status": candidates_result.get(
                "status",
                "not_found",
            ),
            "message": candidates_result.get(
                "message"
            ),
            "candidates": [],
            "attempts": [],
        }

    candidates = candidates_result.get(
        "candidates",
        [],
    )

    single_ingredient_candidates = [
        dict(candidate)
        for candidate in candidates
        if not candidate.get(
            "combination_product",
            False,
        )
    ]

    for candidate in single_ingredient_candidates:
        candidate["requested_generic_name"] = generic_name

    attempts = []

    best_selection = None
    best_label = None

    best_pk_selection = None
    best_pk_label = None

    fallback_selection = None
    fallback_label = None

    # -------------------------------------------------------------
    # Bounded full-label retrieval.
    #
    # Discovery remains broad (up to max_pages * page_size), but
    # expensive SPL/XML retrieval is deliberately bounded to the
    # highest-ranked metadata candidates. This prevents hundreds
    # of full-label downloads during every regression.
    # -------------------------------------------------------------

    try:
        retrieval_limit = max(1, int(max_retrieval_candidates))
    except (TypeError, ValueError):
        retrieval_limit = DEFAULT_MAX_RETRIEVAL_CANDIDATES

    retrieval_candidates = single_ingredient_candidates[:retrieval_limit]

    worker_count = max(
        1,
        min(
            int(max_workers),
            len(retrieval_candidates),
        ),
    ) if retrieval_candidates else 0

    results = []

    if worker_count:
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            future_map = {
                executor.submit(
                    _retrieve_candidate,
                    candidate,
                ): candidate
                for candidate in retrieval_candidates
            }

            for future in as_completed(future_map):
                candidate = future_map[future]

                try:
                    result = future.result()
                except Exception as e:
                    result = {
                        "candidate": candidate,
                        "status": "error",
                        "label": None,
                        "sections": None,
                        "message": str(e),
                    }

                results.append(result)

    # -------------------------------------------------------------
    # Restore deterministic candidate ordering.
    #
    # Thread completion order is not scientifically meaningful.
    # Selection must remain deterministic for equal scores.
    # -------------------------------------------------------------

    candidate_order = {
        candidate.get("setid"): index
        for index, candidate
        in enumerate(retrieval_candidates)
    }

    results.sort(
        key=lambda item: candidate_order.get(
            item.get("candidate", {}).get("setid"),
            10**9,
        )
    )

    # -------------------------------------------------------------
    # Evaluate retrieved candidates.
    # -------------------------------------------------------------

    for result in results:
        candidate = result.get(
            "candidate",
            {},
        )

        setid = candidate.get("setid")

        status = result.get("status")

        if status != "success":
            attempt = {
                "setid": setid,
                "title": candidate.get("title"),
                "status": status,
                "score": candidate.get("score"),
                "score_reasons": candidate.get(
                    "score_reasons",
                    [],
                ),
            }

            message = result.get("message")

            if message:
                attempt["message"] = message

            if candidate.get("active_ingredients") is not None:
                attempt["active_ingredients"] = candidate.get(
                    "active_ingredients",
                    [],
                )

            if candidate.get("active_ingredient_count") is not None:
                attempt["active_ingredient_count"] = candidate.get(
                    "active_ingredient_count"
                )

            if candidate.get("ingredient_validation"):
                attempt["ingredient_validation"] = candidate.get(
                    "ingredient_validation"
                )

            attempts.append(attempt)
            continue

        label = result.get("label")
        extracted_sections = result.get("sections")

        (
            section_score,
            section_reasons,
            section_metadata,
        ) = _score_extracted_sections(
            extracted_sections
        )

        combined_score = (
            candidate.get("score", 0)
            + section_score
        )

        combined_reasons = (
            list(
                candidate.get(
                    "score_reasons",
                    [],
                )
            )
            + section_reasons
        )

        selection = {
            **candidate,
            "score": combined_score,
            "score_reasons": combined_reasons,
            "section_score": section_score,
            "section_count": section_metadata.get(
                "section_count",
                0,
            ),
            "pk_signal": section_metadata.get(
                "pk_signal",
                False,
            ),
            "adme_signal_count": section_metadata.get(
                "adme_signal_count",
                0,
            ),
            "consumer_signal_count": section_metadata.get(
                "consumer_signal_count",
                0,
            ),
            "sections": extracted_sections.get(
                "sections",
                [],
            ),
        }

        attempt = {
            "setid": setid,
            "title": candidate.get("title"),
            "status": "success",
            "score": candidate.get("score"),
            "section_score": section_score,
            "combined_score": combined_score,
            "score_reasons": combined_reasons,
            "section_count": section_metadata.get(
                "section_count",
                0,
            ),
            "pk_signal": section_metadata.get(
                "pk_signal",
                False,
            ),
            "adme_signal_count": section_metadata.get(
                "adme_signal_count",
                0,
            ),
        }

        attempts.append(attempt)

        # ---------------------------------------------------------
        # First successful label = fallback only.
        # ---------------------------------------------------------

        if fallback_selection is None:
            fallback_selection = selection
            fallback_label = label

        # ---------------------------------------------------------
        # Best overall scientific label.
        # ---------------------------------------------------------

        if (
            best_selection is None
            or combined_score
            > best_selection.get(
                "score",
                -10**9,
            )
        ):
            best_selection = selection
            best_label = label

        # ---------------------------------------------------------
        # Best label with explicit PK/ADME signal.
        # ---------------------------------------------------------

        if section_metadata.get(
            "pk_signal",
            False,
        ):
            if (
                best_pk_selection is None
                or combined_score
                > best_pk_selection.get(
                    "score",
                    -10**9,
                )
            ):
                best_pk_selection = selection
                best_pk_label = label

    # -------------------------------------------------------------
    # Prefer strongest PK/ADME label.
    # -------------------------------------------------------------

    if best_pk_selection is not None:
        return {
            "status": "success",
            "generic_name": generic_name,
            "selected": best_pk_selection,
            "label": best_pk_label,
            "attempts": attempts,
            "candidate_count": len(candidates),
            "single_ingredient_count": len(
                single_ingredient_candidates
            ),
            "retrieved_candidate_count": len(retrieval_candidates),
            "selection_warning": None,
        }

    # -------------------------------------------------------------
    # Otherwise use strongest scientific label.
    # -------------------------------------------------------------

    if best_selection is not None:
        return {
            "status": "success",
            "generic_name": generic_name,
            "selected": best_selection,
            "label": best_label,
            "attempts": attempts,
            "candidate_count": len(candidates),
            "single_ingredient_count": len(
                single_ingredient_candidates
            ),
            "retrieved_candidate_count": len(retrieval_candidates),
            "selection_warning": (
                "No retrievable single-ingredient "
                "DailyMed label with a strong "
                "pharmacokinetic signal was found. "
                "The strongest retrievable label "
                "was selected based on available "
                "scientific section content."
            ),
        }

    # -------------------------------------------------------------
    # Explicit fallback.
    # -------------------------------------------------------------

    if fallback_selection is not None:
        return {
            "status": "success",
            "generic_name": generic_name,
            "selected": fallback_selection,
            "label": fallback_label,
            "attempts": attempts,
            "candidate_count": len(candidates),
            "single_ingredient_count": len(
                single_ingredient_candidates
            ),
            "retrieved_candidate_count": len(retrieval_candidates),
            "selection_warning": (
                "No scientifically useful "
                "retrievable DailyMed label "
                "was found. The first "
                "retrievable single-ingredient "
                "label was retained."
            ),
        }

    return {
        "status": "not_found",
        "message": (
            "No retrievable single-ingredient "
            "DailyMed label was found."
        ),
        "candidates": candidates,
        "attempts": attempts,
        "candidate_count": len(candidates),
        "single_ingredient_count": len(
            single_ingredient_candidates
        ),
        "retrieved_candidate_count": len(retrieval_candidates),
    }


# ---------------------------------------------------------------------
# Public section retrieval API
# ---------------------------------------------------------------------

def _pk_coverage_metadata(selection_result, selected):
    """Describe PK coverage separately from label retrieval success."""
    single_count = int(selection_result.get("single_ingredient_count") or 0)
    retrieved_count = int(selection_result.get("retrieved_candidate_count") or 0)
    pk_signal = bool(selected.get("pk_signal")) if isinstance(selected, dict) else False
    search_complete = single_count > 0 and retrieved_count >= single_count

    if pk_signal:
        coverage_status = "available"
    elif search_complete:
        coverage_status = "not_available_in_candidate_set"
    else:
        coverage_status = "not_evaluated"

    return {
        "pk_coverage_status": coverage_status,
        "candidate_search_complete": search_complete,
        "selected_pk_signal": pk_signal,
        "candidate_count": int(selection_result.get("candidate_count") or 0),
        "single_ingredient_count": single_count,
        "retrieved_candidate_count": retrieved_count,
    }


def get_retrievable_sections(
    generic_name,
    max_pages=20,
    page_size=20,
    max_workers=DEFAULT_MAX_WORKERS,
    max_retrieval_candidates=DEFAULT_MAX_RETRIEVAL_CANDIDATES,
):
    """
    Retrieve sections from the selected
    single-ingredient DailyMed label.
    """
    result = get_first_retrievable_label(
        generic_name,
        max_pages=max_pages,
        page_size=page_size,
        max_workers=max_workers,
        max_retrieval_candidates=max_retrieval_candidates,
    )

    if result.get("status") != "success":
        return result

    label = result.get("label")

    if not isinstance(label, dict):
        return {
            "status": "error",
            "message": (
                "Selected DailyMed label is invalid."
            ),
            "selection": result,
        }
    raw_xml = label.get("data")
    label_metadata = label.get("label_metadata", {})
    product_metadata = extract_spl_product_metadata(label)

    selected = result.get(
        "selected",
        {},
    )

    cached_sections = selected.get("sections")

    if isinstance(cached_sections, list):
        return {
            "status": "success",
            "generic_name": generic_name,
            "selected_setid": selected.get("setid"),
            "selected_title": selected.get("title"),
            "selected_score": selected.get("score"),
            "selected_score_reasons": selected.get(
                "score_reasons",
                [],
            ),
            "selected_section_score": selected.get(
                "section_score"
            ),
            **_pk_coverage_metadata(result, selected),
            "selected_adme_signal_count": selected.get(
                "adme_signal_count",
                0,
            ),
            "attempts": result.get(
                "attempts",
                [],
            ),
            "candidate_count": result.get(
                "candidate_count",
                0,
            ),
            "single_ingredient_count": result.get(
                "single_ingredient_count",
                0,
            ),
            "selection_warning": result.get(
                "selection_warning"
            ),
            "sections": cached_sections,
            "raw_xml": raw_xml,
            "label_metadata": label_metadata,
            "product_metadata": product_metadata,
        }

    # -------------------------------------------------------------
    # Defensive extraction fallback.
    # -------------------------------------------------------------

    setid = selected.get("setid")

    cached = (
        _get_cached_sections(setid)
        if setid
        else None
    )

    if isinstance(cached, dict):
        sections = cached
    else:
        try:
            sections = extract_spl_sections(label)
        except Exception as e:
            return {
                "status": "error",
                "message": str(e),
                "selection": result,
            }

        if setid:
            _set_cached_sections(
                setid,
                sections,
            )

    if not isinstance(sections, dict):
        return {
            "status": "error",
            "message": (
                "DailyMed section extraction "
                "returned an invalid response."
            ),
            "selection": result,
        }

    if sections.get("status") != "success":
        return {
            "status": sections.get(
                "status",
                "error",
            ),
            "message": sections.get(
                "message",
                "Unable to extract DailyMed sections.",
            ),
            "selection": result,
        }

    return {
        "status": "success",
        "generic_name": generic_name,
        "selected_setid": selected.get("setid"),
        "selected_title": selected.get("title"),
        "selected_score": selected.get("score"),
        "selected_score_reasons": selected.get(
            "score_reasons",
            [],
        ),
        "selected_section_score": selected.get(
            "section_score"
        ),
        **_pk_coverage_metadata(result, selected),
        "selected_adme_signal_count": selected.get(
            "adme_signal_count",
            0,
        ),
        "attempts": result.get(
            "attempts",
            [],
        ),
        "candidate_count": result.get(
            "candidate_count",
            0,
        ),
        "single_ingredient_count": result.get(
            "single_ingredient_count",
            0,
        ),
        "selection_warning": result.get(
            "selection_warning"
        ),
        "sections": sections.get(
            "sections",
            [],
        ),
        "raw_xml": raw_xml,
        "label_metadata": label_metadata,
    }
