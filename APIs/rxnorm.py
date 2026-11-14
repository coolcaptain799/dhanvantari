import urllib.request
import urllib.parse
import json

from APIs.provider_errors import safe_exception_message


RXNORM_BASE_URL = (
    "https://rxnav.nlm.nih.gov/REST"
)


def _get_json(url, timeout=8):
    """Request RxNorm JSON with bounded timeout and sanitized errors."""
    try:
        response = urllib.request.urlopen(url, timeout=timeout)
        payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("invalid response shape")
        return payload
    except Exception as exc:
        raise RuntimeError(safe_exception_message("RxNorm", exc)) from None


def search_medicine(medicine_name):
    """
    Search RxNorm and return the RxCUI.

    The RxCUI is the primary identity anchor.

    The additional RxNorm name lookup is treated as
    optional enrichment. If that request fails,
    the original input name is retained rather than
    failing the entire normalization process.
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
            + "/rxcui.json"
            + "?name="
            + encoded_name
        )

        result = _get_json(
            url,
            timeout=8
        )

        id_group = result.get(
            "idGroup",
            {}
        )

        rxnorm_ids = id_group.get(
            "rxnormId",
            []
        )

        if not rxnorm_ids:

            return {
                "status": "not_found",
                "input_name": medicine_name,
                "message": (
                    "Medicine not found in RxNorm."
                )
            }

        # RxNorm can return more than one RxCUI for a search.
        # Never silently select the first candidate: downstream
        # chemistry, labeling, and safety sources depend on this ID.
        candidate_ids = list(dict.fromkeys(str(value) for value in rxnorm_ids if value))

        if len(candidate_ids) == 1:
            rxnorm_id = candidate_ids[0]
            try:
                official_name = get_medicine_name(rxnorm_id)
            except Exception:
                official_name = None

            return {
                "status": "success",
                "input_name": medicine_name,
                "name": official_name or medicine_name,
                "rxnorm_id": rxnorm_id
            }

        # For multiple candidates, accept only one unique exact
        # official-name match. Similar/fuzzy matches are insufficient
        # to establish a canonical medication identity.
        candidates = []
        exact_matches = []
        for candidate_id in candidate_ids:
            try:
                candidate_name = get_medicine_name(candidate_id)
            except Exception:
                candidate_name = None

            candidate = {
                "rxnorm_id": candidate_id,
                "name": candidate_name
            }
            candidates.append(candidate)

            if (
                candidate_name
                and " ".join(str(candidate_name).casefold().split())
                == " ".join(medicine_name.casefold().split())
            ):
                exact_matches.append(candidate)

        if len(exact_matches) == 1:
            selected = exact_matches[0]
            return {
                "status": "success",
                "input_name": medicine_name,
                "name": selected["name"],
                "rxnorm_id": selected["rxnorm_id"],
                "resolution_method": "unique_exact_official_name_match"
            }

        return {
            "status": "ambiguous",
            "input_name": medicine_name,
            "candidate_count": len(candidates),
            "candidates": candidates,
            "message": (
                "RxNorm returned multiple candidates and no unique exact "
                "official-name match could be established."
            )
        }

    except Exception as e:

        return {
            "status": "error",
            "input_name": medicine_name,
            "message": "RxNorm lookup could not be completed."
        }


def get_medicine_name(rxnorm_id):
    """
    Get the official RxNorm name using an RxCUI.

    This is an enrichment operation and is not required
    for the basic RxNorm identity.
    """

    if not rxnorm_id:

        return None

    url = (
        RXNORM_BASE_URL
        + "/rxcui/"
        + str(rxnorm_id)
        + "/property.json"
        + "?propName=RxNorm%20Name"
    )

    result = _get_json(
        url,
        timeout=5
    )

    property_group = result.get(
        "propConceptGroup",
        {}
    )

    properties = property_group.get(
        "propConcept",
        []
    )

    if not properties:

        return None

    return properties[0].get(
        "propValue"
    )


def get_rxnorm_id(medicine_name):
    """
    Return only the RxCUI for a medicine.

    This is the simplest RxNorm identity lookup.
    """

    result = search_medicine(
        medicine_name
    )

    if result["status"] == "success":

        return result["rxnorm_id"]

    return None