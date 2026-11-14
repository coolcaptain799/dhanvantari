"""
Cross-source medication identity resolver.

Purpose:
- Use RxNorm as the main medication identity anchor.
- Recognize ingredient searches separately from product searches.
- Resolve brand/product names to specific RxNorm products when possible.
- Follow specific products to their ingredient concepts.
- Preserve source-specific identifiers.
- Never silently guess when multiple products are possible.
- Use PubChem for chemical identity after the ingredient is known.
"""

import re

from APIs.provider_errors import safe_exception_message

from engine.normalizer import (
    build_identity_record,
    parse_medicine_input,
    get_drug_concepts,
    get_related_rxnorm_concepts
)

from APIs.pubchem import get_pubchem_record


# ============================================================
# BASIC IDENTITY RECORD
# ============================================================

def create_empty_identity_record(medicine_name):

    return {
        "status": "success",

        "input_name": medicine_name,

        "canonical": {
            "name": None,
            "source": None
        },

        "identifiers": {
            "rxnorm": None,
            "pubchem": None,
            "drugbank": None,
            "chembl": None,
            "dailymed": None
        },

        "names": [],

        "search_resolution": {
            "status": "not_requested",
            "type": None,
            "message": None
        },

        "product_resolution": {
            "status": "not_requested",
            "input_components": {},
            "candidates": [],
            "selected_product": None,
            "ingredients": []
        },

        "sources": {
            "rxnorm": {
                "status": "not_requested"
            },

            "pubchem": {
                "status": "not_requested"
            },

            "drugbank": {
                "status": "not_requested"
            },

            "chembl": {
                "status": "not_requested"
            },

            "dailymed": {
                "status": "not_requested"
            },

            "who": {
                "status": "not_requested"
            }
        }
    }


# ============================================================
# ADD NAME
# ============================================================

def add_name(
    identity_record,
    name,
    source,
    relationship
):

    if not name:
        return

    name = str(name).strip()

    if not name:
        return

    identity_record["names"].append({
        "name": name,
        "source": source,
        "relationship": relationship
    })


# ============================================================
# RXNORM IDENTITY
# ============================================================

def add_rxnorm_identity(
    identity_record,
    rxnorm_record
):

    if not rxnorm_record:
        return

    if rxnorm_record.get(
        "status"
    ) != "success":

        identity_record[
            "sources"
        ]["rxnorm"] = {
            "status": rxnorm_record.get(
                "status",
                "error"
            ),
            "message": rxnorm_record.get(
                "message"
            )
        }

        return

    rxnorm_id = rxnorm_record.get(
        "rxnorm_id"
    )

    normalized_name = rxnorm_record.get(
        "normalized_name"
    )

    identity_record[
        "identifiers"
    ]["rxnorm"] = rxnorm_id

    identity_record[
        "canonical"
    ] = {
        "name": normalized_name,
        "source": "RxNorm"
    }

    add_name(
        identity_record,
        normalized_name,
        "RxNorm",
        "canonical"
    )

    identity_record[
        "sources"
    ]["rxnorm"] = {
        "status": "success",
        "rxnorm_id": rxnorm_id
    }


# ============================================================
# PUBCHEM NAME CLASSIFICATION
# ============================================================

def classify_pubchem_name(
    name,
    canonical_name=None
):

    if not name:
        return "other"

    name = str(name).strip()

    if not name:
        return "other"

    if re.fullmatch(
        r"\d{2,7}-\d{2}-\d",
        name
    ):
        return "cas_number"

    if (
        canonical_name
        and name.casefold()
        == str(canonical_name).casefold()
    ):
        return "common_name"

    chemical_patterns = [
        r"\bacid\b",
        r"\bchloride\b",
        r"\bbromide\b",
        r"\biodide\b",
        r"\bsulfate\b",
        r"\bsulphate\b",
        r"\bnitrate\b",
        r"\bphosphate\b",
        r"\bhydrochloride\b",
        r"\bhydrobromide\b",
        r"\bacetate\b",
        r"\bphenyl\b",
        r"\bbenzene\b",
        r"\bhydroxy\b",
        r"\bmethyl\b",
        r"\bethyl\b",
        r"\bpropyl\b",
        r"\bamino\b",
        r"\bcarboxy\b",
        r"\boxy\b"
    ]

    name_lower = name.casefold()

    for pattern in chemical_patterns:

        if re.search(
            pattern,
            name_lower
        ):
            return "chemical_name"

    return "other"


# ============================================================
# PUBCHEM IDENTITY
# ============================================================

def add_pubchem_identity(
    identity_record,
    pubchem_record
):
    """Attach PubChem evidence without promoting an unvalidated molecule.

    Explicit identity statuses are authoritative: only a unique validated
    name match may promote the CID, synonyms, and properties. Legacy
    responses without ``identity_status`` retain the previous success /
    partial-success behaviour for backwards compatibility.

    Retrieval completeness and identity validity are deliberately separate.
    A validated identity can still have partial property retrieval.
    """

    if not pubchem_record:
        return

    status = pubchem_record.get("status") or "error"
    identity_status = pubchem_record.get("identity_status")

    # Explicit validation status takes precedence over retrieval status.
    if identity_status is not None:
        identity_validated = identity_status == "validated_name_match"
    else:
        # Compatibility for older source adapters and existing fixtures.
        identity_validated = status in {"success", "partial_success"}

    # Always preserve the complete source response for auditability.
    source_evidence = {
        "status": status,
        "identity_status": identity_status or "legacy_status_only",
        "record": pubchem_record,
    }

    for key in (
        "identity_evidence",
        "candidate_cids",
        "candidate_checks",
        "synonyms_status",
        "properties_status",
        "synonyms_error",
        "properties_error",
    ):
        if key in pubchem_record:
            source_evidence[key] = pubchem_record[key]

    identity_record["sources"]["pubchem"] = source_evidence

    # Do not promote an uncertain CID, synonyms, or properties.
    if not identity_validated:
        return

    cid = pubchem_record.get("cid")
    if cid:
        identity_record["identifiers"]["pubchem"] = cid
        source_evidence["cid"] = cid

    synonyms = pubchem_record.get("synonyms", [])
    canonical_name = (
        identity_record.get("canonical", {}).get("name")
    )

    for synonym in synonyms:
        relationship = classify_pubchem_name(
            synonym,
            canonical_name
        )
        add_name(
            identity_record,
            synonym,
            "PubChem",
            relationship
        )

    properties = pubchem_record.get("properties", {})
    if properties:
        source_evidence["properties"] = properties


# ============================================================
# TEXT NORMALIZATION
# ============================================================

def _normalize_match_text(text):

    if not text:
        return ""

    text = str(text).casefold()

    text = re.sub(
        r"[^a-z0-9]+",
        " ",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    ).strip()

    return text


# ============================================================
# STRENGTH MATCHING
# ============================================================

def _strength_matches(
    candidate_name,
    requested_strength
):
    """Compare complete strength expressions using normalized units.

    Matching is exact across numeric components and units. Supports mass,
    volume, IU, unit, mEq and mmol expressions. RxNorm may write an implicit
    concentration denominator as /1 ML while a query writes /mL; those forms
    are equivalent. No mass/volume conversions are inferred.
    """
    if not requested_strength:
        return True

    from decimal import Decimal, InvalidOperation

    strength_pattern = re.compile(
        r"(?<![a-z0-9.])"
        r"(\d+(?:[.,]\d+)?)\s*"
        r"(\[?(?:mcg|µg|μg|ug|mg|g|ng|ml|l|%|iu|units?|u|unt|meq|mmol)\]?)"
        r"(?![a-z])",
        re.IGNORECASE,
    )
    implicit_denominator_pattern = re.compile(
        r"\s*/\s*(mcg|µg|μg|ug|mg|g|ng|ml|l|iu|units?|u|unt|meq|mmol)\b",
        re.IGNORECASE,
    )
    unit_aliases = {
        "µg": "mcg", "μg": "mcg", "ug": "mcg",
        "mcg": "mcg", "mg": "mg", "g": "g", "ng": "ng",
        "ml": "ml", "l": "l", "%": "%",
        "iu": "iu", "[iu]": "iu",
        "unit": "unit", "units": "unit", "u": "unit", "unt": "unit",
        "meq": "meq", "mmol": "mmol",
    }

    def extract(value):
        text = str(value)
        result = []
        matches = list(strength_pattern.finditer(text))

        for index, match in enumerate(matches):
            amount_text = match.group(1).replace(",", ".")
            try:
                amount = Decimal(amount_text).normalize()
            except InvalidOperation:
                return None

            unit = unit_aliases.get(match.group(2).casefold().strip("[]"))
            if unit is None:
                return None
            result.append((amount, unit))

            # Normalize an implicit denominator: 100 units/mL == 100 UNT/1 mL.
            suffix_end = (
                matches[index + 1].start()
                if index + 1 < len(matches)
                else len(text)
            )
            denominator = implicit_denominator_pattern.match(
                text[match.end():suffix_end]
            )
            if denominator:
                denominator_unit = unit_aliases.get(
                    denominator.group(1).casefold()
                )
                if denominator_unit is None:
                    return None
                result.append((Decimal("1"), denominator_unit))

        return result

    requested = extract(requested_strength)
    candidate = extract(candidate_name)
    return bool(requested) and candidate == requested

# ============================================================
# DOSAGE FORM MATCHING
# ============================================================

def _dosage_form_matches(
    candidate_name,
    requested_form
):

    if not requested_form:
        return True

    candidate = _normalize_match_text(
        candidate_name
    )

    form = _normalize_match_text(
        requested_form
    )

    aliases = {
        "tablet": [
            "tablet"
        ],

        "capsule": [
            "capsule"
        ],

        "syrup": [
            "syrup"
        ],

        "solution": [
            "solution"
        ],

        "suspension": [
            "suspension"
        ],

        "injection": [
            "injection",
            "injectable"
        ],

        "cream": [
            "cream"
        ],

        "ointment": [
            "ointment"
        ],

        "gel": [
            "gel"
        ],

        "lotion": [
            "lotion"
        ],

        "drops": [
            "drops",
            "drop"
        ],

        "eye drops": [
            "eye drops"
        ],

        "ear drops": [
            "ear drops"
        ],

        "nasal spray": [
            "nasal spray"
        ],

        "inhaler": [
            "inhaler"
        ],

        "patch": [
            "patch"
        ],

        "suppository": [
            "suppository"
        ],

        "powder": [
            "powder"
        ],

        "granules": [
            "granules"
        ],

        "lozenge": [
            "lozenge"
        ],

        "mouthwash": [
            "mouthwash"
        ]
    }

    possible_forms = aliases.get(
        form,
        [form]
    )

    for possible_form in possible_forms:

        if _normalize_match_text(
            possible_form
        ) in candidate:

            return True

    return False


# ============================================================
# PRODUCT CANDIDATE FILTER
# ============================================================

def _filter_product_candidates(
    concepts,
    requested_strength=None,
    requested_dosage_form=None
):

    candidates = []

    for concept in concepts:

        tty = (
            concept.get("tty")
            or ""
        ).upper()

        if tty not in {
            "SBD",
            "SCD"
        }:
            continue

        name = concept.get(
            "name"
        )

        if not name:
            continue

        strength_match = _strength_matches(
            name,
            requested_strength
        )

        dosage_form_match = (
            _dosage_form_matches(
                name,
                requested_dosage_form
            )
        )

        if (
            requested_strength
            and not strength_match
        ):
            continue

        if (
            requested_dosage_form
            and not dosage_form_match
        ):
            continue

        candidate = dict(
            concept
        )

        candidate[
            "strength_match"
        ] = strength_match

        candidate[
            "dosage_form_match"
        ] = dosage_form_match

        candidates.append(
            candidate
        )

    return candidates


# ============================================================
# PRODUCT → INGREDIENT
# ============================================================

def _resolve_product_ingredients(
    product_rxnorm_id
):
    """Resolve every active ingredient for a selected RxNorm product.

    A product is not considered component-resolved unless every returned
    concept has a stable RxCUI, a name, and an ingredient term type. Partial
    or malformed source data must not be promoted as a complete combination.
    """
    result = get_related_rxnorm_concepts(
        product_rxnorm_id,
        "IN"
    )

    if not isinstance(result, dict) or result.get("status") != "success":
        return {
            "status": (
                result.get("status", "error")
                if isinstance(result, dict) else "error"
            ),
            "ingredients": [],
            "message": (
                result.get("message")
                if isinstance(result, dict) else
                "RxNorm returned an invalid ingredient response."
            ),
        }

    related = result.get("related_concepts")
    if not isinstance(related, list) or not related:
        return {
            "status": "incomplete",
            "ingredients": [],
            "message": "RxNorm did not return a complete ingredient list.",
        }

    ingredients = []
    seen = {}
    for concept in related:
        if not isinstance(concept, dict):
            return {
                "status": "incomplete",
                "ingredients": [],
                "message": "RxNorm returned a malformed ingredient concept.",
            }

        rxnorm_id = concept.get("rxnorm_id")
        name = concept.get("name")
        tty = (concept.get("tty") or "").upper()

        if (
            not isinstance(rxnorm_id, (str, int))
            or not str(rxnorm_id).strip()
            or not isinstance(name, str)
            or not name.strip()
            or tty not in {"IN", "PIN"}
        ):
            return {
                "status": "incomplete",
                "ingredients": [],
                "message": "An RxNorm ingredient is missing a valid identifier, name, or ingredient term type.",
            }

        normalized_id = str(rxnorm_id).strip()
        item = {
            "rxnorm_id": normalized_id,
            "name": name.strip(),
            "tty": tty,
        }

        previous = seen.get(normalized_id)
        if previous and previous != item:
            return {
                "status": "ambiguous",
                "ingredients": [],
                "message": "RxNorm returned conflicting records for one ingredient identifier.",
            }
        if not previous:
            seen[normalized_id] = item
            ingredients.append(item)

    if not ingredients:
        return {
            "status": "incomplete",
            "ingredients": [],
            "message": "No valid active ingredients could be verified.",
        }

    return {
        "status": "success",
        "ingredients": ingredients,
    }

# ============================================================
# INGREDIENT RESOLUTION
# ============================================================

def resolve_ingredient_identity(
    medicine_name
):
    """
    Determine whether the user's search directly
    represents an RxNorm ingredient.

    Example:

        aspirin
            ↓
        IN
            ↓
        aspirin

    This prevents an ingredient search from being
    incorrectly treated as an ambiguous product search.
    """

    result = build_identity_record(
        medicine_name
    )

    if result.get(
        "status"
    ) != "success":

        return {
            "status": result.get(
                "status",
                "error"
            ),
            "message": result.get(
                "message"
            )
        }

    properties = result.get(
        "rxnorm_properties",
        {}
    )

    # build_identity_record normally does not request
    # enrichment, so obtain the RxNorm properties here.

    rxnorm_id = result.get(
        "rxnorm_id"
    )

    if not rxnorm_id:

        return {
            "status": "not_found"
        }

    from engine.normalizer import get_rxnorm_properties

    properties = get_rxnorm_properties(
        rxnorm_id
    )

    property_status = properties.get("status")

    if property_status == "error":
        # A failed properties request is not evidence that the RxCUI
        # or ingredient does not exist. Preserve the retrieval failure
        # so the caller cannot silently fall through to product search.
        return {
            "status": "error",
            "resolution_stage": "rxnorm_properties",
            "rxnorm_id": rxnorm_id,
            "message": properties.get("message") or (
                "RxNorm properties could not be retrieved."
            ),
        }

    if property_status == "not_found":
        return {
            "status": "not_found",
            "rxnorm_id": rxnorm_id,
            "message": properties.get("message") or (
                "RxNorm properties were not found."
            ),
        }

    if property_status != "success":
        return {
            "status": "error",
            "resolution_stage": "rxnorm_properties",
            "rxnorm_id": rxnorm_id,
            "message": (
                "RxNorm returned an unrecognized properties status."
            ),
        }

    tty = (
        properties.get("tty")
        or ""
    ).upper()

    if tty not in {
        "IN",
        "PIN"
    }:

        return {
            "status": "not_applicable",
            "rxnorm_id": rxnorm_id,
            "name": result.get(
                "normalized_name"
            ),
            "tty": tty
        }

    return {
        "status": "success",
        "type": "ingredient",
        "rxnorm_id": rxnorm_id,
        "name": result.get(
            "normalized_name"
        ),
        "tty": tty
    }


# ============================================================
# PRODUCT / BRAND RESOLUTION
# ============================================================

def resolve_product_identity(
    medicine_name
):

    parsed = parse_medicine_input(
        medicine_name
    )

    if parsed.get(
        "status"
    ) != "success":

        return parsed

    components = parsed.get(
        "detected_components",
        {}
    )

    name_or_product = components.get(
        "name_or_product"
    )

    requested_strength = components.get(
        "strength"
    )

    requested_dosage_form = components.get(
        "dosage_form"
    )

    if not name_or_product:

        return {
            "status": "not_found",
            "input_components": components,
            "message": (
                "No medicine or product name "
                "was detected."
            )
        }

    drug_result = get_drug_concepts(
        name_or_product
    )

    if drug_result.get(
        "status"
    ) != "success":

        return {
            "status": drug_result.get(
                "status",
                "error"
            ),
            "input_components": components,
            "candidates": [],
            "message": drug_result.get(
                "message"
            )
        }

    concepts = drug_result.get(
        "concepts",
        []
    )

    candidates = _filter_product_candidates(
        concepts,
        requested_strength,
        requested_dosage_form
    )

    if not candidates:

        return {
            "status": "not_found",
            "input_components": components,
            "candidates": [],
            "selected_product": None,
            "ingredients": [],
            "message": (
                "No matching RxNorm product "
                "was found."
            )
        }

    if len(candidates) > 1:

        return {
            "status": "ambiguous",
            "input_components": components,
            "candidate_count": len(candidates),
            "candidates": candidates,
            "selected_product": None,
            "ingredients": [],
            "message": (
                "Multiple RxNorm products match "
                "this search. A specific product "
                "must be selected."
            )
        }

    selected_product = candidates[0]

    product_rxnorm_id = selected_product.get(
        "rxnorm_id"
    )

    ingredient_result = (
        _resolve_product_ingredients(
            product_rxnorm_id
        )
    )

    return {
        "status": "success",
        "input_components": components,
        "candidate_count": 1,
        "candidates": candidates,
        "selected_product": selected_product,
        "ingredients": ingredient_result.get(
            "ingredients",
            []
        ),
        "ingredient_resolution_status": (
            ingredient_result.get(
                "status"
            )
        )
    }


# ============================================================
# MAIN MEDICATION IDENTITY RESOLUTION
# ============================================================

def resolve_medication_identity(
    medicine_name
):
    """
    Main identity decision layer.

    Decision order:

        1. Is the input an RxNorm ingredient?
        2. If not, is it a specific product?
        3. If multiple products match, return ambiguity.
        4. Never silently guess.
    """

    medicine_name = (
        medicine_name or ""
    ).strip()

    if not medicine_name:

        return {
            "status": "error",
            "message": (
                "Medicine name cannot be empty."
            )
        }

    # --------------------------------------------------------
    # STEP 1 — DIRECT INGREDIENT
    # --------------------------------------------------------

    ingredient_result = (
        resolve_ingredient_identity(
            medicine_name
        )
    )

    # A transport/API error is not evidence that the input is a product or
    # that no matching ingredient exists. Stop here and preserve the original
    # diagnostic instead of issuing a second RxNorm request and potentially
    # replacing the failure with a misleading product-level result.
    if ingredient_result.get("status") == "error":
        return {
            "status": "error",
            "type": "unresolved",
            "input_name": medicine_name,
            "resolution_stage": "ingredient_identity",
            "message": ingredient_result.get("message") or (
                "RxNorm ingredient identity lookup failed."
            ),
        }

    if ingredient_result.get(
        "status"
    ) == "success":

        return {
            "status": "success",
            "type": "ingredient",
            "input_name": medicine_name,
            "rxnorm_id": ingredient_result.get(
                "rxnorm_id"
            ),
            "name": ingredient_result.get(
                "name"
            ),
            "tty": ingredient_result.get(
                "tty"
            )
        }

    # --------------------------------------------------------
    # STEP 2 — PRODUCT / BRAND
    # --------------------------------------------------------

    product_result = (
        resolve_product_identity(
            medicine_name
        )
    )

    resolved = {
        "status": product_result.get(
            "status",
            "error"
        ),
        "type": "product_or_brand",
        "input_name": medicine_name,
        "product_resolution": product_result
    }

    # Promote product identity into the shape expected by the main
    # aggregator, but only promote an ingredient identity when the
    # selected product resolves to exactly one ingredient.
    if product_result.get("status") == "success":
        selected_product = product_result.get("selected_product") or {}
        ingredients = product_result.get("ingredients") or []
        components = product_result.get("input_components") or {}

        resolved["product_name"] = selected_product.get("name")
        resolved["product_rxnorm_id"] = selected_product.get("rxnorm_id")
        resolved["strength"] = components.get("strength")
        resolved["dosage_form"] = components.get("dosage_form")
        resolved["ingredients"] = ingredients

        if len(ingredients) == 1 and ingredients[0].get("rxnorm_id") and ingredients[0].get("name"):
            resolved["name"] = ingredients[0]["name"]
            resolved["rxnorm_id"] = ingredients[0]["rxnorm_id"]
            resolved["resolution_scope"] = "single_ingredient_product"
        else:
            # Do not invent a single canonical ingredient for combination
            # products or products whose ingredient resolution is incomplete.
            resolved["resolution_scope"] = "multi_or_unresolved_ingredient_product"

    return resolved


# ============================================================
# CROSS-SOURCE IDENTITY
# ============================================================

def build_cross_source_identity(
    medicine_name
):

    medicine_name = (
        medicine_name or ""
    ).strip()

    if not medicine_name:

        return {
            "status": "error",
            "message": (
                "Medicine name cannot be empty."
            )
        }

    identity_record = (
        create_empty_identity_record(
            medicine_name
        )
    )

    # ========================================================
    # STEP 1 — MAIN IDENTITY RESOLUTION
    # ========================================================

    try:

        resolution = (
            resolve_medication_identity(
                medicine_name
            )
        )

        identity_record[
            "search_resolution"
        ] = {
            "status": resolution.get(
                "status"
            ),
            "type": resolution.get(
                "type"
            ),
            "message": resolution.get(
                "message"
            )
        }

        # Direct ingredient
        if (
            resolution.get(
                "status"
            ) == "success"
            and resolution.get(
                "type"
            ) == "ingredient"
        ):

            identity_record[
                "identifiers"
            ]["rxnorm"] = resolution.get(
                "rxnorm_id"
            )

            identity_record[
                "canonical"
            ] = {
                "name": resolution.get(
                    "name"
                ),
                "source": "RxNorm"
            }

            add_name(
                identity_record,
                resolution.get(
                    "name"
                ),
                "RxNorm",
                "canonical"
            )

            identity_record[
                "sources"
            ]["rxnorm"] = {
                "status": "success",
                "rxnorm_id": resolution.get(
                    "rxnorm_id"
                )
            }

        # Product / brand
        elif resolution.get("product_resolution"):
            product_result = resolution["product_resolution"]
            identity_record["product_resolution"] = product_result

            selected_product = product_result.get("selected_product") or {}
            ingredients = product_result.get("ingredients") or []

            # Retain the product/brand as product provenance, never as the
            # canonical medicine identity when a generic component is known.
            product_name = selected_product.get("name")
            if product_name:
                add_name(
                    identity_record,
                    product_name,
                    "RxNorm",
                    "product",
                )

            valid_ingredients = [
                item for item in ingredients
                if isinstance(item, dict)
                and item.get("rxnorm_id")
                and isinstance(item.get("name"), str)
                and item.get("name").strip()
            ]

            if (
                product_result.get("status") == "success"
                and product_result.get("ingredient_resolution_status") == "success"
                and len(valid_ingredients) == 1
            ):
                ingredient = valid_ingredients[0]
                identity_record["identifiers"]["rxnorm"] = ingredient["rxnorm_id"]
                identity_record["canonical"] = {
                    "name": ingredient["name"].strip(),
                    "source": "RxNorm",
                }
                add_name(
                    identity_record,
                    ingredient["name"],
                    "RxNorm",
                    "canonical",
                )
                identity_record["sources"]["rxnorm"] = {
                    "status": "success",
                    "rxnorm_id": ingredient["rxnorm_id"],
                    "resolution_scope": "single_ingredient_product",
                }

            elif (
                product_result.get("status") == "success"
                and product_result.get("ingredient_resolution_status") == "success"
                and len(valid_ingredients) > 1
            ):
                # A combination has a generic component set, not one
                # molecular RxCUI. Keep each component explicit and avoid
                # promoting the product RxCUI as an ingredient identifier.
                component_names = []
                for ingredient in valid_ingredients:
                    ingredient_name = ingredient["name"].strip()
                    if ingredient_name not in component_names:
                        component_names.append(ingredient_name)
                    add_name(
                        identity_record,
                        ingredient_name,
                        "RxNorm",
                        "component_ingredient",
                    )

                identity_record["canonical"] = {
                    "name": " + ".join(component_names),
                    "source": "RxNorm component ingredients",
                }
                identity_record["sources"]["rxnorm"] = {
                    "status": "success",
                    "resolution_scope": "combination_product",
                    "ingredient_count": len(valid_ingredients),
                }
            else:
                # Preserve unresolved product evidence without assigning a
                # brand label or product RxCUI as a canonical molecule.
                identity_record["sources"]["rxnorm"] = {
                    "status": product_result.get(
                        "ingredient_resolution_status", "incomplete"
                    ),
                    "resolution_scope": "unresolved_product_ingredients",
                }
    except Exception as e:

        identity_record[
            "search_resolution"
        ] = {
            "status": "error",
            "message": safe_exception_message("Identity resolver", e)
        }

    # ========================================================
    # STEP 2 — PUBCHEM
    # ========================================================

    try:

        pubchem_search_name = None
        product_result = identity_record.get(
            "product_resolution",
            {}
        )

        # PubChem molecule-level properties must never be queried using a
        # brand/product label or an unresolved combination product. Only a
        # uniquely resolved ingredient is a safe molecule lookup key.
        if product_result:
            ingredients = product_result.get("ingredients", [])
            if (
                product_result.get("status") == "success"
                and len(ingredients) == 1
                and isinstance(ingredients[0], dict)
                and ingredients[0].get("name")
                and ingredients[0].get("rxnorm_id")
            ):
                pubchem_search_name = ingredients[0]["name"]

        elif (
            identity_record.get("search_resolution", {}).get("status") == "success"
            and identity_record.get("search_resolution", {}).get("type") == "ingredient"
        ):
            pubchem_search_name = (
                identity_record.get("canonical", {}).get("name")
                or medicine_name
            )

        if pubchem_search_name:
            pubchem_record = get_pubchem_record(pubchem_search_name)
            add_pubchem_identity(identity_record, pubchem_record)
            identity_record["sources"]["pubchem"]["search_name"] = pubchem_search_name
        else:
            identity_record["sources"]["pubchem"] = {
                "status": "not_applicable",
                "message": (
                    "PubChem molecule enrichment was skipped because a "
                    "single validated ingredient identity was not available."
                ),
                "search_name": None,
            }

    except Exception as e:

        identity_record[
            "sources"
        ]["pubchem"] = {
            "status": "error",
            "message": str(e)
        }

    return identity_record


# ============================================================
# CANONICAL IDENTITY
# ============================================================

def get_canonical_identity(
    identity_record
):

    return identity_record.get(
        "canonical",
        {}
    )


# ============================================================
# SOURCE IDENTIFIER
# ============================================================

def get_source_identifier(
    identity_record,
    source
):

    identifiers = identity_record.get(
        "identifiers",
        {}
    )

    return identifiers.get(
        source
    )