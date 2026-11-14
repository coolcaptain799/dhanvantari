import io
import re
import unicodedata
import zipfile
import requests
from APIs.provider_errors import safe_exception_message
import xml.etree.ElementTree as ET
from difflib import unified_diff


DAILYMED_BASE_URL = (
    "https://dailymed.nlm.nih.gov/dailymed/services/v2"
)


def _get_json(url, timeout=20):
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("invalid response")
        return payload
    except Exception as exc:
        raise RuntimeError(safe_exception_message("DailyMed", exc)) from None


def _get_xml(url, timeout=20):
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        return response.text
    except Exception as exc:
        raise RuntimeError(safe_exception_message("DailyMed", exc)) from None
]