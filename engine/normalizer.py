import urllib.request
import urllib.parse
import json
import re

from APIs.provider_errors import safe_exception_message
from APIs.rxnorm import search_medicine


RXNORM_BASE_URL = "https://rxnav.nlm.nih.gov/REST"


# ============================================================
# LOW-LEVEL HTTP FUNCTION
# ============================================================

def _get_json(url, timeout=5):
    """
    Request JSON data from an RxNorm API endpoint.

    A short timeout prevents the application from appearing
    frozen when the external service is temporarily unavailable.
    """

    response = urllib.request.urlopen(
        url,
        timeout=timeout
    )

    data = response.read().decode("utf-8")

    return json.loads(data)


# ============================================================
# MEDICINE NORMALIZATION
# ============================================================

def normalize_medicine(medicine_name):
    """
    Normalize a medicine name using RxNorm.

    This is the CORE identity operation.

    Returns:
        - normalized medicine name
        - RxCUI
        - source
    """

    if not medicine_name or not medicine_name.strip():

        return {
            "status": "error",
            "message": "Medicine name cannot be empty."
        }

    medicine_name = medicine_name.strip()

    try:

        result = search_medicine(
            medicine_name
        )

        if result["status"] != "success":

            return {
                "status": result["status"],
                "input_name": medicine_name,
                "message": result.get(
                    "message",
                    "Medicine normalization failed."
                )
            }

        return {
            "status": "success",
            "input_name": medicine_name,
            "normalized_name": result["name"],
            "rxnorm_id": result["rxnorm_id"],
            "normalization_source": "RxNorm"
        }

    except Exception as e:

        return {
            "status": "error",
            "input_name": medicine_name,
            "message": safe_exception_message("RxNorm", e)
        }


# ============================================================
# MEDICINE INPUT PARSER
# ============================================================

DOSAGE_FORM_ALIASES = {
    "tablet": "tablet",
    "tablets": "tablet",
    "tab": "tablet",
    "tabs": "tablet",

    "capsule": "capsule",
    "capsules": "capsule",
    "cap": "capsule",
    "caps": "capsule",

    "syrup": "syrup",
    "syp": "syrup",
    "oral syrup": "syrup",

    "oral solution": "solution",
    "solution": "solution",
    "soln": "solution",

    "suspension": "suspension",

    "injection": "injection",
    "injectable": "injection",
    "inj": "injection",

    "cream": "cream",
    "ointment": "ointment",
    "gel": "gel",
    "lotion": "lotion",

    "drops": "drops",
    "drop": "drops",
    "eye drops": "eye drops",
    "ear drops": "ear drops",

    "nasal spray": "nasal spray",
    "spray": "spray",

    "inhaler": "inhaler",
    "patch": "patch",

    "suppository": "suppository",
    "powder": "powder",
    "granules": "granules",
    "lozenge": "lozenge",
    "mouthwash": "mouthwash"
}


def parse_medicine_input(user_input):
    """
    Parse a medicine search into basic components.

    This function detects:
        - medicine/product text
        - strength
        - dosage form

    It does NOT determine the final medicine identity.
    """

    if not isinstance(user_input, str) or not user_input.strip():

        return {
            "status": "error",
            "message": "Medicine search must be a non-empty text value."
        }

    original_input = user_input.strip()

    working_text = original_input

    detected_strength = None
    detected_dosage_form = None

    # --------------------------------------------------------
    # STEP 1: Detect strength
    # --------------------------------------------------------

    strength_pattern = re.compile(
        r"\b\d+(?:\.\d+)?\s*"
        r"(?:mg|g|mcg|µg|ug|ng|mL|ml|L|%|IU|units?|mEq|mmol)"
        r"(?:\s*/\s*(?:\d+(?:\.\d+)?\s*)?"
        r"(?:mL|ml|L|mg|g|units?|IU|mEq|mmol))?"
        r"\b",
        re.IGNORECASE
    )

    # Capture all strength expressions, not just the first one. Combination
    # products commonly express strengths as "500 mg + 125 mg" or
    # "500 mg/125 mg"; retain every component and remove it from the search name.
    strength_matches = list(strength_pattern.finditer(working_text))

    if strength_matches:
        detected_strength = " + ".join(
            match.group(0).strip() for match in strength_matches
        )
        for match in reversed(strength_matches):
            working_text = (
                working_text[:match.start()] + " " + working_text[match.end():]
            )
        # Remove a separator left between the medicine name and the first
        # strength (for example the '+' in "drug 500 mg + 125 mg").
        working_text = re.sub(r"[\s+/,;-]+$", "", working_text)

    # --------------------------------------------------------
    # STEP 2: Detect dosage form
    # --------------------------------------------------------

    lower_text = working_text.lower()

    matched_forms = sorted(
        DOSAGE_FORM_ALIASES.keys(),
        key=len,
        reverse=True
    )

    for form in matched_forms:

        pattern = (
            r"\b"
            + re.escape(form)
            + r"\b"
        )

        match = re.search(
            pattern,
            lower_text
        )

        if match:

            detected_dosage_form = (
                DOSAGE_FORM_ALIASES[form]
            )

            working_text = (
                working_text[
                    :match.start()
                ]
                + " "
                + working_text[
                    match.end():
                ]
            )

            break

    # --------------------------------------------------------
    # STEP 3: Remaining medicine/product text
    # --------------------------------------------------------

    detected_name = re.sub(
        r"\s+",
        " ",
        working_text
    ).strip()
    detected_name = re.sub(r"[\s+/,;-]+$", "", detected_name)

    # --------------------------------------------------------
    # STEP 4: Return result
    # --------------------------------------------------------

    return {
        "status": "success",
        "original_input": original_input,
        "detected_components": {
            "name_or_product": (
                detected_name
                if detected_name
                else None
            ),
            "strength": detected_strength,
            "dosage_form": detected_dosage_form
        }
    }


# ============================================================
# NORMALIZATION CHECK
# ============================================================

def is_normalized(record):
    """
    Check whether a medicine was successfully normalized.
    """

    return (
        record.get("status") == "success"
        and record.get("normalized_name") is not None
        and record.get("rxnorm_id") is not None
    )


# ============================================================
# RXNORM PROPERTIES
# ============================================================

def get_rxnorm_properties(rxnorm_id):
    """
    Retrieve RxNorm properties for an RxCUI.

    This is enrichment data.

    If RxNorm is temporarily unavailable, the function
    returns an error record instead of crashing the program.
    """

    if not rxnorm_id:

        return {
            "status": "error",
            "message": "RxNorm ID cannot be empty."
        }

    try:

        url = (
            RXNORM_BASE_URL
            + "/rxcui/"
            + urllib.parse.quote(
                str(rxnorm_id)
            )
            + "/properties.json"
        )

        result = _get_json(
            url,
            timeout=5
        )

        properties = result.get(
            "properties",
            {}
        )

        if not properties:

            return {
                "status": "not_found",
                "rxnorm_id": str(rxnorm_id),
                "message": "RxNorm properties not found."
            }

        return {
            "status": "success",
            "rxnorm_id": properties.get(
                "rxcui"
            ),
            "name": properties.get(
                "name"
            ),
            "synonym": properties.get(
                "synonym"
            ),
            "tty": properties.get(
                "tty"
            ),
            "language": properties.get(
                "language"
            ),
            "suppress": properties.get(
                "suppress"
            ),
            "umlscui": properties.get(
                "umlscui"
            )
        }

    except Exception as e:

        return {
            "status": "error",
            "rxnorm_id": str(rxnorm_id),
            "message": str(e)
        }


# ============================================================
# RXNORM RELATED CONCEPTS
# ============================================================

def get_related_rxnorm_concepts(
    rxnorm_id,
    tty=None
):
    """
    Retrieve RxNorm concepts related to a specific RxCUI.

    Example:

        SBD 209459
            ->
        IN 161 acetaminophen

    The optional TTY parameter can restrict the
    returned relationship to a specific RxNorm
    term type.
    """

    if not rxnorm_id:

        return {
            "status": "error",
            "message": "RxNorm ID cannot be empty."
        }

    try:

        url = (
            RXNORM_BASE_URL
            + "/rxcui/"
            + urllib.parse.quote(
                str(rxnorm_id)
            )
            + "/related.json"
        )

        if tty:

            url += (
                "?tty="
                + urllib.parse.quote(
                    str(tty)
                )
            )

        result = _get_json(
            url,
            timeout=5
        )

        related_group = result.get(
            "relatedGroup",
            {}
        )

        concept_groups = related_group.get(
            "conceptGroup",
            []
        )

        related_concepts = []

        for group in concept_groups:

            group_tty = group.get(
                "tty"
            )

            properties_list = group.get(
                "conceptProperties",
                []
            )

            for properties in properties_list:

                related_concepts.append({

                    "rxnorm_id": properties.get(
                        "rxcui"
                    ),

                    "name": properties.get(
                        "name"
                    ),

                    "synonym": properties.get(
                        "synonym"
                    ),

                    "tty": properties.get(
                        "tty",
                        group_tty
                    ),

                    "language": properties.get(
                        "language"
                    ),

                    "suppress": properties.get(
                        "suppress"
                    ),

                    "umlscui": properties.get(
                        "umlscui"
                    )
                })

        if not related_concepts:

            return {
                "status": "not_found",
                "source_rxnorm_id": str(
                    rxnorm_id
                ),
                "related_concepts": []
            }

        return {
            "status": "success",
            "source_rxnorm_id": str(
                rxnorm_id
            ),
            "related_concepts": related_concepts
        }

    except Exception as e:

        return {
            "status": "error",
            "source_rxnorm_id": str(
                rxnorm_id
            ),
            "message": str(e)
        }


# ============================================================
# RXNORM DRUG CONCEPTS
# ============================================================

def get_drug_concepts(medicine_name):
    """
    Retrieve RxNorm drug concepts associated with a medicine name.

    These concepts are NOT automatically treated as synonyms.

    They may represent:

        IN   = ingredient
        PIN  = precise ingredient
        SCD  = clinical drug
        SBD  = branded drug
        GPCK = generic pack
        BPCK = branded pack
        etc.
    """

    if not medicine_name or not medicine_name.strip():

        return {
            "status": "error",
            "message": "Medicine name cannot be empty."
        }

    medicine_name = medicine_name.strip()

    try:

        encoded_name = urllib.parse.quote(
            medicine_name
        )

        url = (
            RXNORM_BASE_URL
            + "/drugs.json?name="
            + encoded_name
        )

        result = _get_json(
            url,
            timeout=5
        )

        drug_group = result.get(
            "drugGroup",
            {}
        )

        concept_groups = drug_group.get(
            "conceptGroup",
            []
        )

        concepts = []

        for group in concept_groups:

            tty = group.get(
                "tty"
            )

            properties_list = group.get(
                "conceptProperties",
                []
            )

            for properties in properties_list:

                concepts.append({

                    "rxnorm_id": properties.get(
                        "rxcui"
                    ),

                    "name": properties.get(
                        "name"
                    ),

                    "synonym": properties.get(
                        "synonym"
                    ),

                    "tty": properties.get(
                        "tty",
                        tty
                    ),

                    "language": properties.get(
                        "language"
                    ),

                    "suppress": properties.get(
                        "suppress"
                    ),

                    "umlscui": properties.get(
                        "umlscui"
                    )
                })

        return {
            "status": "success",
            "input_name": medicine_name,
            "concept_count": len(concepts),
            "concepts": concepts
        }

    except Exception as e:

        return {
            "status": "error",
            "input_name": medicine_name,
            "message": str(e)
        }


# ============================================================
# RXNORM TERM TYPE CLASSIFICATION
# ============================================================

def classify_concept_tty(tty):
    """
    Classify an RxNorm Term Type (TTY).
    """

    tty = (tty or "").upper()

    if tty == "IN":
        return "ingredient"

    if tty == "PIN":
        return "precise_ingredient"

    if tty == "SCD":
        return "clinical_drug"

    if tty == "SBD":
        return "branded_drug"

    if tty == "GPCK":
        return "generic_pack"

    if tty == "BPCK":
        return "branded_pack"

    if tty == "MIN":
        return "multiple_ingredients"

    if tty == "BN":
        return "brand_name"

    if tty == "DF":
        return "dose_form"

    if tty == "SCDC":
        return "clinical_drug_component"

    if tty == "SBDC":
        return "branded_drug_component"

    return "other"


# ============================================================
# ORGANIZE RXNORM CONCEPTS
# ============================================================

def organize_drug_concepts(concepts):
    """
    Organize RxNorm concepts into meaningful categories.

    A product name is NOT automatically a synonym.
    """

    organized = {

        "ingredients": [],

        "precise_ingredients": [],

        "clinical_drugs": [],

        "branded_drugs": [],

        "generic_packs": [],

        "branded_packs": [],

        "multiple_ingredients": [],

        "brand_names": [],

        "dose_forms": [],

        "clinical_drug_components": [],

        "branded_drug_components": [],

        "other": []
    }

    for concept in concepts:

        category = classify_concept_tty(
            concept.get("tty")
        )

        if category == "ingredient":

            organized["ingredients"].append(
                concept
            )

        elif category == "precise_ingredient":

            organized["precise_ingredients"].append(
                concept
            )

        elif category == "clinical_drug":

            organized["clinical_drugs"].append(
                concept
            )

        elif category == "branded_drug":

            organized["branded_drugs"].append(
                concept
            )

        elif category == "generic_pack":

            organized["generic_packs"].append(
                concept
            )

        elif category == "branded_pack":

            organized["branded_packs"].append(
                concept
            )

        elif category == "multiple_ingredients":

            organized["multiple_ingredients"].append(
                concept
            )

        elif category == "brand_name":

            organized["brand_names"].append(
                concept
            )

        elif category == "dose_form":

            organized["dose_forms"].append(
                concept
            )

        elif category == "clinical_drug_component":

            organized[
                "clinical_drug_components"
            ].append(
                concept
            )

        elif category == "branded_drug_component":

            organized[
                "branded_drug_components"
            ].append(
                concept
            )

        else:

            organized["other"].append(
                concept
            )

    return organized


# ============================================================
# EXPLICIT RXNORM SYNONYM
# ============================================================

def get_explicit_synonym(properties):
    """
    Get the explicit synonym from the main RxNorm concept.

    We do NOT collect every product name returned by
    get_drug_concepts() and call them synonyms.
    """

    if not properties:

        return None

    synonym = properties.get(
        "synonym"
    )

    if not synonym:

        return None

    synonym = synonym.strip()

    if not synonym:

        return None

    return synonym


# ============================================================
# BUILD RXNORM IDENTITY RECORD
# ============================================================

def build_identity_record(
    medicine_name,
    include_enrichment=False
):
    """
    Build a unified RxNorm identity record.

    Core identity:
        - normalized name
        - RxCUI

    Optional enrichment:
        - RxNorm properties
        - related drug concepts
        - explicit synonym

    By default, enrichment is disabled.

    This is intentional.

    The core medication identity should not depend on
    additional RxNorm requests being available.
    """

    # --------------------------------------------------------
    # STEP 1: CORE NORMALIZATION
    # --------------------------------------------------------

    normalized = normalize_medicine(
        medicine_name
    )

    if normalized["status"] != "success":

        return normalized

    rxnorm_id = normalized["rxnorm_id"]

    # --------------------------------------------------------
    # CORE RECORD
    # --------------------------------------------------------

    identity_record = {

        "status": "success",

        "input_name": normalized[
            "input_name"
        ],

        "normalized_name": normalized[
            "normalized_name"
        ],

        "rxnorm_id": rxnorm_id,

        "normalization_source": "RxNorm",

        "rxnorm_properties": {
            "status": "not_requested"
        },

        "synonyms": [],

        "related_concepts": {},

        "concept_count": 0
    }

    # --------------------------------------------------------
    # STEP 2: OPTIONAL ENRICHMENT
    # --------------------------------------------------------

    if not include_enrichment:

        return identity_record

    # --------------------------------------------------------
    # RxNorm properties
    # --------------------------------------------------------

    properties = get_rxnorm_properties(
        rxnorm_id
    )

    identity_record[
        "rxnorm_properties"
    ] = properties

    # --------------------------------------------------------
    # Explicit synonym
    # --------------------------------------------------------

    if properties.get(
        "status"
    ) == "success":

        explicit_synonym = (
            get_explicit_synonym(
                properties
            )
        )

        if explicit_synonym:

            identity_record[
                "synonyms"
            ] = [
                explicit_synonym
            ]

    # --------------------------------------------------------
    # Related concepts
    # --------------------------------------------------------

    drug_result = get_drug_concepts(
        normalized[
            "normalized_name"
        ]
    )

    if drug_result.get(
        "status"
    ) == "success":

        concepts = drug_result.get(
            "concepts",
            []
        )

        identity_record[
            "related_concepts"
        ] = organize_drug_concepts(
            concepts
        )

        identity_record[
            "concept_count"
        ] = len(concepts)

    return identity_record


# ============================================================
# SIMPLE RXNORM ID LOOKUP
# ============================================================

def get_rxnorm_id(medicine_name):
    """
    Return only the RxCUI for a medicine.
    """

    result = normalize_medicine(
        medicine_name
    )

    if result["status"] == "success":

        return result["rxnorm_id"]

    return None