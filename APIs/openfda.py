import urllib.request
import urllib.parse
import json

from APIs.provider_errors import classify_provider_exception


OPENFDA_BASE_URL = (
    "https://api.fda.gov/drug/label.json"
)


# ============================================================
# JSON REQUEST
# ============================================================

def _get_json(url, timeout=10):
    """Request JSON data from openFDA with sanitized failures."""
    try:
        response = urllib.request.urlopen(url, timeout=timeout)
        payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict):
            return {"status": "error", "error": "invalid_response", "message": "openFDA returned an unexpected response format.", "retryable": False}
        return {"status": "success", "data": payload}
    except Exception as exc:
        return classify_provider_exception("openFDA", exc)


# ============================================================
# SEARCH BY GENERIC NAME
# ============================================================

def search_by_generic_name(
    generic_name,
    limit=10
):
    """
    Search openFDA Drug Label records
    using the generic drug name.
    """

    if not generic_name or not generic_name.strip():
        return {
            "status": "error",
            "message": "Generic name cannot be empty."
        }

    generic_name = generic_name.strip()

    try:

        search_value = urllib.parse.quote(
            generic_name
        )

        url = (
            OPENFDA_BASE_URL
            + "?search=openfda.generic_name:"
            + search_value
            + "&limit="
            + str(int(limit))
        )

        response = _get_json(url, timeout=10)
        if response.get("status") != "success":
            return response
        result = response["data"]
        results = result.get("results", [])

        return {
            "status": "success",
            "search_type": "generic_name",
            "search_value": generic_name,
            "result_count": len(results),
            "results": results,
            "meta": result.get("meta")
        }

    except Exception as e:

        return {
            "status": "error",
            "search_type": "generic_name",
            "search_value": generic_name,
            "message": "openFDA lookup could not be completed."
        }


# ============================================================
# SEARCH BY BRAND NAME
# ============================================================

def search_by_brand_name(
    brand_name,
    limit=10
):
    """
    Search openFDA Drug Label records
    using a brand name.
    """

    if not brand_name or not brand_name.strip():
        return {
            "status": "error",
            "message": "Brand name cannot be empty."
        }

    brand_name = brand_name.strip()

    try:

        search_value = urllib.parse.quote(
            brand_name
        )

        url = (
            OPENFDA_BASE_URL
            + "?search=openfda.brand_name:"
            + search_value
            + "&limit="
            + str(int(limit))
        )

        response = _get_json(url, timeout=10)
        if response.get("status") != "success":
            return response
        result = response["data"]
        results = result.get("results", [])

        return {
            "status": "success",
            "search_type": "brand_name",
            "search_value": brand_name,
            "result_count": len(results),
            "results": results,
            "meta": result.get("meta")
        }

    except Exception as e:

        return {
            "status": "error",
            "search_type": "brand_name",
            "search_value": brand_name,
            "message": "openFDA lookup could not be completed."
        }


# ============================================================
# EXTRACT IMPORTANT FDA INFORMATION
# ============================================================

def extract_label_record(label_record):
    """
    Extract important structured information
    from one openFDA Drug Label record.
    """

    if not label_record:
        return {
            "status": "error",
            "message": "Label record cannot be empty."
        }

    openfda = label_record.get(
        "openfda",
        {}
    )

    return {
        "status": "success",

        "application_number": openfda.get(
            "application_number",
            []
        ),

        "brand_name": openfda.get(
            "brand_name",
            []
        ),

        "generic_name": openfda.get(
            "generic_name",
            []
        ),

        "manufacturer_name": openfda.get(
            "manufacturer_name",
            []
        ),

        "product_type": openfda.get(
            "product_type",
            []
        ),

        "route": openfda.get(
            "route",
            []
        ),

        "substance_name": openfda.get(
            "substance_name",
            []
        ),

        "rxcui": openfda.get(
            "rxcui",
            []
        ),

        "product_ndc": openfda.get(
            "product_ndc",
            []
        ),

        "package_ndc": openfda.get(
            "package_ndc",
            []
        ),

        "spl_set_id": openfda.get(
            "spl_set_id",
            []
        ),

        "unii": openfda.get(
            "unii",
            []
        ),

        "pharm_class_moa": openfda.get(
            "pharm_class_moa",
            []
        ),

        "pharm_class_cs": openfda.get(
            "pharm_class_cs",
            []
        ),

        "pharm_class_epc": openfda.get(
            "pharm_class_epc",
            []
        ),

        "active_ingredient": label_record.get(
            "active_ingredient",
            []
        ),

        "purpose": label_record.get(
            "purpose",
            []
        ),

        "indications_and_usage": label_record.get(
            "indications_and_usage",
            []
        ),

        "warnings": label_record.get(
            "warnings",
            []
        ),

        # Preserve additional regulatory safety sections for downstream
        # structured safety intelligence. Original label wording is retained.
        "boxed_warning": label_record.get("boxed_warning", []),
        "contraindications": label_record.get("contraindications", []),
        "warnings_and_precautions": label_record.get("warnings_and_precautions", []),
        "precautions": label_record.get("precautions", []),
        "adverse_reactions": label_record.get("adverse_reactions", []),
        "pregnancy": label_record.get("pregnancy", []),
        "lactation": label_record.get("lactation", []),
        "pediatric_use": label_record.get("pediatric_use", []),
        "geriatric_use": label_record.get("geriatric_use", []),
        "use_in_specific_populations": label_record.get("use_in_specific_populations", []),
        "overdosage": label_record.get("overdosage", []),

        "do_not_use": label_record.get(
            "do_not_use",
            []
        ),

        "ask_doctor": label_record.get(
            "ask_doctor",
            []
        ),

        "ask_doctor_or_pharmacist": label_record.get(
            "ask_doctor_or_pharmacist",
            []
        ),

        "when_using": label_record.get(
            "when_using",
            []
        ),

        "stop_use": label_record.get(
            "stop_use",
            []
        ),

        "pregnancy_or_breast_feeding": label_record.get(
            "pregnancy_or_breast_feeding",
            []
        ),

        "dosage_and_administration": label_record.get(
            "dosage_and_administration",
            []
        ),

        "storage_and_handling": label_record.get(
            "storage_and_handling",
            []
        ),

        "inactive_ingredient": label_record.get(
            "inactive_ingredient",
            []
        ),

        "questions": label_record.get(
            "questions",
            []
        ),

        "set_id": label_record.get(
            "set_id"
        ),

        "id": label_record.get(
            "id"
        ),

        "effective_time": label_record.get(
            "effective_time"
        ),

        "version": label_record.get(
            "version"
        ),

        "raw_record": label_record
    }


# ============================================================
# HIGH-LEVEL GENERIC NAME LOOKUP
# ============================================================

def get_fda_label_by_generic_name(
    generic_name,
    limit=10
):
    """
    Search openFDA by generic name and
    return structured label records.
    """

    result = search_by_generic_name(
        generic_name,
        limit=limit
    )

    if result.get("status") != "success":
        return result

    extracted_records = []

    for label_record in result.get(
        "results",
        []
    ):

        extracted_records.append(
            extract_label_record(
                label_record
            )
        )

    return {
        "status": "success",
        "search_type": "generic_name",
        "search_value": generic_name,
        "result_count": len(extracted_records),
        "labels": extracted_records,
        "meta": result.get("meta")
    }


# ============================================================
# HIGH-LEVEL BRAND NAME LOOKUP
# ============================================================

def get_fda_label_by_brand_name(
    brand_name,
    limit=10
):
    """
    Search openFDA by brand name and
    return structured label records.
    """

    result = search_by_brand_name(
        brand_name,
        limit=limit
    )

    if result.get("status") != "success":
        return result

    extracted_records = []

    for label_record in result.get(
        "results",
        []
    ):

        extracted_records.append(
            extract_label_record(
                label_record
            )
        )

    return {
        "status": "success",
        "search_type": "brand_name",
        "search_value": brand_name,
        "result_count": len(extracted_records),
        "labels": extracted_records,
        "meta": result.get("meta")
    }