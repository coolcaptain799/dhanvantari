import requests

from APIs.provider_errors import classify_provider_exception


RXCLASS_BASE_URL = "https://rxnav.nlm.nih.gov/REST"
DEFAULT_TIMEOUT = 20


def _get_json(endpoint, params=None):
    url = f"{RXCLASS_BASE_URL}/{endpoint}"
    try:
        response = requests.get(url, params=params or {}, timeout=DEFAULT_TIMEOUT)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            return {"status": "error", "error": "invalid_response", "message": "RxClass returned an unexpected response format.", "retryable": False}
        return {"status": "success", "data": payload}
    except Exception as exc:
        return classify_provider_exception("RxClass", exc)
}