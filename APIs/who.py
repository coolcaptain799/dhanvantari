import re
import requests
from bs4 import BeautifulSoup

from APIs.provider_errors import safe_exception_message


WHO_BASE_URL = "https://atcddd.fhi.no"


def _get_html(url):
    try:
        response = requests.get(
            url,
            timeout=20,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        response.raise_for_status()

        return {
            "status": "success",
            "url": url,
            "data": response.text
        }

    except requests.RequestException as exc:
        return {
            "status": "error",
            "message": safe_exception_message("WHO ATC/DDD", exc),
            "url": url
        }


def _clean_text(value):
    if value is None:
        return ""

    value = str(value)
    value = value.replace("\xa0", " ")
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def _extract_rows(html):
    soup = BeautifulSoup(html, "html.parser")

    rows = []

    for table in soup.find_all("table"):

        for tr in table.find_all("tr"):

            cells = tr.find_all(["th", "td"])

            if not cells:
                continue

            row = []

            for cell in cells:
                text = _clean_text(
                    cell.get_text(" ", strip=True)
                )

                row.append(text)

            if row:
                rows.append(row)

    return rows


def _extract_text_lines(html):
    soup = BeautifulSoup(html, "html.parser")

    lines = []

    for element in soup.find_all(
        ["a", "span", "div", "td", "th", "p"]
    ):

        text = _clean_text(
            element.get_text(" ", strip=True)
        )

        if text:
            lines.append(text)

    return lines


def _parse_ddd_rows(rows):
    ddd_entries = []

    if not rows:
        return ddd_entries

    for row in rows:

        if len(row) < 5:
            continue

        atc_code = _clean_text(row[0])
        name = _clean_text(row[1])
        ddd_value = _clean_text(row[2])
        unit = _clean_text(row[3])
        route = _clean_text(row[4])

        if atc_code.lower() == "atc code":
            continue

        if not ddd_value:
            continue

        entry = {
            "value": ddd_value,
            "unit": unit,
            "administration_route": route
        }

        if atc_code:
            entry["atc_code"] = atc_code

        if name:
            entry["name"] = name

        ddd_entries.append(entry)

    return ddd_entries


def _extract_hierarchy(html):
    """
    Extract the actual WHO ATC hierarchy.

    We specifically ignore the WHO
    "Show text from Guidelines" link.
    """

    soup = BeautifulSoup(html, "html.parser")

    hierarchy = []

    code_pattern = re.compile(
        r"^[A-Z](?:\d{2})?(?:[A-Z]){0,2}(?:\d{2})?$"
    )

    for link in soup.find_all("a", href=True):

        href = str(link.get("href", ""))

        text = _clean_text(
            link.get_text(" ", strip=True)
        )

        if not text:
            continue

        # Ignore the guideline link.
        if "guideline" in text.lower():
            continue

        # Find ATC code in the link URL.
        match = re.search(
            r"(?:\?|&)code=([A-Z](?:\d{2})?(?:[A-Z]){0,2}(?:\d{2})?)",
            href,
            re.IGNORECASE
        )

        if not match:
            continue

        code = match.group(1).upper()

        if not code_pattern.match(code):
            continue

        # Keep the first valid description for each code,
        # unless the existing description is the guideline text.
        existing = None

        for item in hierarchy:
            if item["code"] == code:
                existing = item
                break

        if existing:

            if (
                existing["description"].lower()
                .startswith("show text from guidelines")
            ):
                existing["description"] = text

            continue

        hierarchy.append(
            {
                "code": code,
                "description": text
            }
        )

    return hierarchy


def _build_classification(hierarchy):
    classification = []

    for item in hierarchy:

        code = item.get("code")
        description = item.get("description")

        if not code:
            continue

        classification.append(
            {
                "code": code,
                "description": description
            }
        )

    return classification


def get_who_record_by_atc(atc_code):

    if not atc_code:
        return {
            "status": "error",
            "message": "ATC code is required"
        }

    atc_code = str(atc_code).strip().upper()

    url = (
        WHO_BASE_URL
        + "/atc_ddd_index/"
        + "?code="
        + atc_code
        + "&showdescription=no"
    )

    page = _get_html(url)

    if page.get("status") != "success":

        return {
            "status": "error",
            "message": page.get(
                "message",
                "Unable to retrieve WHO page"
            ),
            "atc_code": atc_code,
            "source_url": url
        }

    html = page["data"]

    rows = _extract_rows(html)

    ddd_entries = _parse_ddd_rows(rows)

    hierarchy = _extract_hierarchy(html)

    classification = _build_classification(
        hierarchy
    )

    medicine_name = None

    for row in rows:

        if len(row) < 2:
            continue

        code = _clean_text(row[0])
        name = _clean_text(row[1])

        if code.upper() == atc_code and name:

            medicine_name = name

            break

    if not medicine_name:

        for item in reversed(hierarchy):

            if item["code"] == atc_code:

                medicine_name = item["description"]

                break

    return {
        "status": "success",
        "source": "WHO ATC/DDD Index",
        "source_url": url,
        "medicine_name": medicine_name,
        "atc_code": atc_code,
        "atc_classification": classification,
        "ddd": ddd_entries
    }


def get_who_reference(medicine_name, atc_code=None):

    if not atc_code:

        return {
            "status": "not_found",
            "message": (
                "WHO ATC/DDD lookup requires a validated "
                "ATC code. No ATC code was supplied."
            ),
            "medicine_name": medicine_name
        }

    record = get_who_record_by_atc(atc_code)

    if record.get("status") != "success":
        return record

    requested_name = _clean_text(
        medicine_name
    ).lower()

    who_name = _clean_text(
        record.get("medicine_name")
    ).lower()

    name_matches = False

    if requested_name and who_name:

        name_matches = (
            requested_name == who_name
        )

        if not name_matches:

            name_matches = (
                requested_name in who_name
                or who_name in requested_name
            )

    record["name_match"] = name_matches

    return record


def is_ddd_available(who_record):

    if not who_record:
        return False

    ddd = who_record.get("ddd")

    if not ddd:
        return False

    return True


def explain_ddd(who_record):

    if not who_record:

        return {
            "status": "not_available",
            "message": "No WHO record was supplied."
        }

    ddd_entries = who_record.get("ddd", [])

    if not ddd_entries:

        return {
            "status": "not_available",
            "message": (
                "WHO does not provide a DDD value "
                "in this record."
            )
        }

    explanations = []

    for entry in ddd_entries:

        value = entry.get("value")
        unit = entry.get("unit")
        route = entry.get("administration_route")

        explanations.append(
            {
                "ddd": (
                    str(value)
                    + " "
                    + str(unit)
                ),
                "administration_route": route,
                "explanation": (
                    "WHO-defined Defined Daily Dose "
                    "for the specified administration route."
                )
            }
        )

    return {
        "status": "success",
        "atc_code": who_record.get("atc_code"),
        "medicine_name": who_record.get("medicine_name"),
        "entries": explanations
    }


def get_who_search_url(atc_code):

    if not atc_code:
        return None

    atc_code = str(atc_code).strip().upper()

    return (
        WHO_BASE_URL
        + "/atc_ddd_index/"
        + "?code="
        + atc_code
        + "&showdescription=no"
    )


def get_who_status():

    return {
        "status": "ready",
        "source": "WHO ATC/DDD Index",
        "base_url": WHO_BASE_URL,
        "supports": [
            "ATC classification",
            "ATC hierarchy",
            "DDD",
            "administration routes"
        ]
    }