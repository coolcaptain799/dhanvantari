import requests


RXCLASS_BASE_URL = "https://rxnav.nlm.nih.gov/REST"
DEFAULT_TIMEOUT = 20


def _get_json(endpoint, params=None):
    url = f"{RXCLASS_BASE_URL}/{endpoint}"

    try:
        response = requests.get(
            url,
            params=params or {},
            timeout=DEFAULT_TIMEOUT,
        )
        response.raise_for_status()

        try:
            return {
                "status": "success",
                "data": response.json(),
            }
        except ValueError:
            return {
                "status": "error",
                "error": "invalid_json",
                "message": "RxClass returned a non-JSON response.",
            }

    except requests.Timeout:
        return {
            "status": "error",
            "error": "timeout",
            "message": "RxClass request timed out.",
        }

    except requests.RequestException as exc:
        return {
            "status": "error",
            "error": "request_error",
            "message": str(exc),
        }


def get_atc_classes_by_rxcui(rxcui):
    """
    Retrieve ATC1-4 classifications associated with an RxNorm RxCUI.

    Parameters
    ----------
    rxcui : str or int
        RxNorm Concept Unique Identifier.

    Returns
    -------
    dict
        Structured RxClass result preserving the NLM source.
    """

    if rxcui is None:
        return {
            "status": "no_evidence",
            "rxcui": None,
            "classes": [],
            "source": "RxClass",
            "source_url": None,
        }

    rxcui = str(rxcui).strip()

    if not rxcui:
        return {
            "status": "no_evidence",
            "rxcui": None,
            "classes": [],
            "source": "RxClass",
            "source_url": None,
        }

    result = _get_json(
        "rxclass/class/byRxcui.json",
        params={
            "rxcui": rxcui,
            "relaSource": "ATC",
        },
    )

    if result.get("status") != "success":
        return {
            "status": result.get("status", "error"),
            "error": result.get("error"),
            "message": result.get("message"),
            "rxcui": rxcui,
            "classes": [],
            "source": "RxClass",
            "source_url": (
                f"{RXCLASS_BASE_URL}/rxclass/class/byRxcui.json"
                f"?rxcui={rxcui}&relaSource=ATC"
            ),
        }

    data = result.get("data") or {}

    drug_info_list = (
        data.get("rxclassDrugInfoList", {})
        .get("rxclassDrugInfo", [])
    )

    if not isinstance(drug_info_list, list):
        drug_info_list = []

    classes = []
    seen = set()

    for item in drug_info_list:
        if not isinstance(item, dict):
            continue

        min_concept = item.get("minConcept") or {}
        class_item = item.get("rxclassMinConceptItem") or {}

        item_rxcui = str(min_concept.get("rxcui") or "").strip()
        class_id = str(class_item.get("classId") or "").strip()
        class_name = str(class_item.get("className") or "").strip()
        class_type = str(class_item.get("classType") or "").strip()
        rela_source = str(item.get("relaSource") or "").strip()

        if not class_id:
            continue

        # Keep the result tied to the requested RxCUI.
        # RxClass may also return combination products sharing
        # the requested ingredient. Those are not direct evidence
        # for the requested ingredient's ATC classification.
        if item_rxcui and item_rxcui != rxcui:
            continue

        key = (class_id, class_name, class_type)

        if key in seen:
            continue

        seen.add(key)

        classes.append(
            {
                "rxcui": item_rxcui or rxcui,
                "class_id": class_id,
                "class_name": class_name or None,
                "class_type": class_type or None,
                "rela": item.get("rela"),
                "rela_source": rela_source or "ATC",
            }
        )

    source_url = (
        f"{RXCLASS_BASE_URL}/rxclass/class/byRxcui.json"
        f"?rxcui={rxcui}&relaSource=ATC"
    )

    if not classes:
        return {
            "status": "no_evidence",
            "rxcui": rxcui,
            "classes": [],
            "source": "RxClass",
            "source_url": source_url,
        }

    return {
        "status": "success",
        "rxcui": rxcui,
        "classes": classes,
        "source": "RxClass",
        "source_url": source_url,
    }