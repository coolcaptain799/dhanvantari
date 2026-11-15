import io
import re
import unicodedata
import zipfile
import requests
import xml.etree.ElementTree as ET
from difflib import unified_diff

from APIs.provider_errors import safe_exception_message


DAILYMED_BASE_URL = (
    "https://dailymed.nlm.nih.gov/dailymed/services/v2"
)


def _get_json(url, timeout=20):
    response = requests.get(
        url,
        timeout=timeout
    )
    response.raise_for_status()
    return response.json()


def _get_xml(url, timeout=20):
    response = requests.get(
        url,
        timeout=timeout
    )
    response.raise_for_status()
    return response.text


def _local_name(tag):
    """Return an XML tag name without its namespace."""
    return tag.rsplit("}", 1)[-1].lower()


def _extract_xml_text(label):
    """
    Return XML text from a successful DailyMed label response.

    Accepts the response dictionary returned by get_spl_by_setid()
    and compatible dictionaries containing XML data.
    """
    if not isinstance(label, dict):
        return None, "Label must be a dictionary."

    if label.get("status") != "success":
        return None, label.get("message", "Invalid DailyMed label.")

    data = label.get("data")
    if not data:
        return None, "DailyMed label contains no data."

    if isinstance(data, str):
        return data, None

    if isinstance(data, dict):
        xml_text = (
            data.get("xml")
            or data.get("content")
            or data.get("label")
        )
        if xml_text:
            return xml_text, None

        xml_url = data.get("xml_url") or data.get("xmlUrl")
        if xml_url:
            try:
                return _get_xml(xml_url), None
            except Exception as exc:
                return None, safe_exception_message("DailyMed", exc)

    return None, "No XML content found in DailyMed label."


def _parse_xml(label):
    xml_text, error = _extract_xml_text(label)
    if error:
        return None, error

    try:
        return ET.fromstring(xml_text), None
    except (ET.ParseError, TypeError, ValueError) as exc:
        return None, f"Invalid DailyMed XML: {exc}"


def _metadata_from_root(root, fallback_set_id=None):
    metadata = {
        "set_id": fallback_set_id,
        "spl_version": None,
        "effective_date": None,
        "document_id": None,
    }

    for element in root:
        tag = _local_name(element.tag)

        if tag == "setid":
            metadata["set_id"] = element.attrib.get(
                "root", metadata["set_id"]
            )
        elif tag == "versionnumber":
            metadata["spl_version"] = element.attrib.get("value")
        elif tag == "effectivetime":
            metadata["effective_date"] = element.attrib.get("value")
        elif tag == "id":
            metadata["document_id"] = element.attrib.get("root")

    return metadata


def get_spls_by_rxcui(rxnorm_id, page=1, page_size=20):
    """
    Retrieve DailyMed SPL label candidates associated with an RxNorm ID.
    """
    if not rxnorm_id:
        return {
            "status": "error",
            "message": "RxNorm ID cannot be empty.",
            "data": []
        }

    try:
        url = (
            DAILYMED_BASE_URL
            + "/spls.json"
            + "?rxcui="
            + requests.utils.quote(str(rxnorm_id))
            + "&page="
            + str(page)
            + "&pagesize="
            + str(page_size)
        )
        result = _get_json(url)

        return {
            "status": "success",
            "search_type": "rxcui",
            "search_value": str(rxnorm_id),
            "data": result.get("data", []),
            "meta": result.get("metadata")
        }
    except Exception as exc:
        return {
            "status": "error",
            "search_type": "rxcui",
            "search_value": str(rxnorm_id),
            "message": safe_exception_message("DailyMed", exc),
            "data": []
        }


def search_spls_by_generic_name(generic_name, page=1, page_size=20):
    """Search DailyMed SPL labels using a generic drug name."""
    if not generic_name or not generic_name.strip():
        return {
            "status": "error",
            "message": "Generic name cannot be empty.",
            "data": []
        }

    generic_name = generic_name.strip()

    try:
        url = (
            DAILYMED_BASE_URL
            + "/spls.json"
            + "?drug_name="
            + requests.utils.quote(generic_name)
            + "&page="
            + str(page)
            + "&pagesize="
            + str(page_size)
        )
        result = _get_json(url)

        return {
            "status": "success",
            "search_type": "generic_name",
            "search_value": generic_name,
            "data": result.get("data", []),
            "meta": result.get("metadata")
        }
    except Exception as exc:
        return {
            "status": "error",
            "search_type": "generic_name",
            "search_value": generic_name,
            "message": safe_exception_message("DailyMed", exc),
            "data": []
        }


def get_spl_by_setid(set_id):
    """
    Retrieve the current DailyMed SPL XML document for a SET ID.

    The returned metadata is read from the retrieved XML. The XML
    effectiveTime is deliberately named effective_date; it is not
    represented as a publication date.
    """
    if not set_id:
        return {
            "status": "error",
            "message": "SET ID cannot be empty."
        }

    try:
        url = (
            DAILYMED_BASE_URL
            + "/spls/"
            + requests.utils.quote(str(set_id))
            + ".xml"
        )
        xml_text = _get_xml(url)
        response = {
            "status": "success",
            "set_id": str(set_id),
            "data": xml_text,
            "source_url": url
        }

        try:
            root = ET.fromstring(xml_text)
            response["label_metadata"] = _metadata_from_root(
                root, fallback_set_id=str(set_id)
            )
        except ET.ParseError:
            response["label_metadata"] = {
                "set_id": str(set_id),
                "spl_version": None,
                "effective_date": None,
                "document_id": None,
            }

        return response

    except Exception as exc:
        return {
            "status": "error",
            "set_id": str(set_id),
            "message": safe_exception_message("DailyMed", exc)
        }



def get_spl_version_history(set_id, page=1, page_size=100):
    """
    Retrieve the published SPL version history for a DailyMed SET ID.

    DailyMed history records include SPL version numbers and published
    dates. Publication dates are kept distinct from XML effective dates.
    """
    if not set_id:
        return {
            "status": "error",
            "message": "SET ID cannot be empty.",
            "data": [],
        }

    try:
        url = (
            DAILYMED_BASE_URL
            + "/spls/"
            + requests.utils.quote(str(set_id))
            + "/history.json"
        )
        params = {
            "page": page,
            "pagesize": min(max(int(page_size), 1), 100),
        }
        response = requests.get(url, params=params, timeout=20)
        response.raise_for_status()
        payload = response.json()

        data_block = payload.get("data", {})
        history = data_block.get("history", [])

        return {
            "status": "success",
            "set_id": str(set_id),
            "data": history if isinstance(history, list) else [],
            "spl": data_block.get("spl"),
            "meta": payload.get("metadata"),
            "source_url": response.url,
        }
    except Exception as exc:
        return {
            "status": "error",
            "set_id": str(set_id),
            "message": safe_exception_message("DailyMed", exc),
            "data": [],
        }


def get_spl_version_by_setid(set_id, version):
    """
    Download and extract a specific historical SPL version.

    DailyMed documents older-version downloads as ZIP files using
    getFile.cfm?type=zip&setid={setid}&version={version}.
    The returned object follows the same basic shape as get_spl_by_setid.
    """
    if not set_id:
        return {
            "status": "error",
            "message": "SET ID cannot be empty.",
        }

    if version is None or str(version).strip() == "":
        return {
            "status": "error",
            "set_id": str(set_id),
            "message": "SPL version cannot be empty.",
        }

    url = "https://dailymed.nlm.nih.gov/dailymed/getFile.cfm"
    params = {
        "type": "zip",
        "setid": str(set_id),
        "version": str(version),
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=30,
        )
        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "").lower()
        if "html" in content_type:
            return {
                "status": "error",
                "set_id": str(set_id),
                "spl_version": str(version),
                "message": (
                    "DailyMed returned HTML instead of an SPL ZIP archive."
                ),
                "source_url": response.url,
            }

        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            xml_names = [
                name for name in archive.namelist()
                if name.lower().endswith(".xml")
            ]

            if not xml_names:
                return {
                    "status": "error",
                    "set_id": str(set_id),
                    "spl_version": str(version),
                    "message": "No XML document found in the SPL ZIP archive.",
                    "source_url": response.url,
                }

            # Prefer the largest XML file; ancillary XML files, if any,
            # are usually smaller than the actual SPL document.
            xml_name = max(
                xml_names,
                key=lambda name: archive.getinfo(name).file_size,
            )
            xml_text = archive.read(xml_name).decode(
                "utf-8-sig",
                errors="replace",
            )

        result = {
            "status": "success",
            "set_id": str(set_id),
            "data": xml_text,
            "source_url": response.url,
            "requested_spl_version": str(version),
            "archive_member": xml_name,
        }

        try:
            root = ET.fromstring(xml_text)
            result["label_metadata"] = _metadata_from_root(
                root,
                fallback_set_id=str(set_id),
            )
        except ET.ParseError as exc:
            return {
                "status": "error",
                "set_id": str(set_id),
                "spl_version": str(version),
                "message": f"Downloaded archive XML is invalid: {exc}",
                "source_url": response.url,
            }

        actual_version = result["label_metadata"].get("spl_version")
        if actual_version and str(actual_version) != str(version):
            result["version_warning"] = (
                "Requested SPL version does not match the version "
                "inside the downloaded XML."
            )

        return result

    except zipfile.BadZipFile:
        return {
            "status": "error",
            "set_id": str(set_id),
            "spl_version": str(version),
            "message": "DailyMed response was not a valid ZIP archive.",
        }
    except Exception as exc:
        return {
            "status": "error",
            "set_id": str(set_id),
            "spl_version": str(version),
            "message": safe_exception_message("DailyMed", exc),
        }


def compare_dailymed_versions(
    set_id,
    previous_version,
    current_version=None,
):
    """
    Retrieve and compare two versions of the same DailyMed SPL.

    If current_version is omitted, the latest version listed by DailyMed's
    history endpoint is used. The requested previous version is downloaded
    from DailyMed's archived-version ZIP endpoint.
    """
    history_result = get_spl_version_history(set_id)

    if history_result.get("status") != "success":
        return {
            "status": "error",
            "stage": "version_history",
            "message": history_result.get(
                "message", "Unable to retrieve SPL version history."
            ),
        }

    history = history_result.get("data", [])
    if not history:
        return {
            "status": "error",
            "stage": "version_history",
            "message": "DailyMed returned no SPL version history.",
            "history": history_result,
        }

    available_versions = [
        str(item.get("spl_version"))
        for item in history
        if isinstance(item, dict) and item.get("spl_version") is not None
    ]

    if current_version is None:
        current_version = available_versions[0] if available_versions else None

    if current_version is None:
        return {
            "status": "error",
            "stage": "version_selection",
            "message": "No current SPL version could be identified.",
            "available_versions": available_versions,
        }

    if str(previous_version) not in available_versions:
        return {
            "status": "error",
            "stage": "version_selection",
            "message": "Requested previous version was not found in DailyMed history.",
            "requested_previous_version": str(previous_version),
            "available_versions": available_versions,
        }

    if str(current_version) not in available_versions:
        return {
            "status": "error",
            "stage": "version_selection",
            "message": "Requested current version was not found in DailyMed history.",
            "requested_current_version": str(current_version),
            "available_versions": available_versions,
        }

    previous_label = get_spl_version_by_setid(
        set_id,
        previous_version,
    )
    if previous_label.get("status") != "success":
        return {
            "status": "error",
            "stage": "previous_version_download",
            "message": previous_label.get(
                "message", "Unable to download previous SPL version."
            ),
            "available_versions": available_versions,
        }

    if str(current_version) == str(available_versions[0]):
        current_label = get_spl_by_setid(set_id)
    else:
        current_label = get_spl_version_by_setid(
            set_id,
            current_version,
        )

    if current_label.get("status") != "success":
        return {
            "status": "error",
            "stage": "current_version_download",
            "message": current_label.get(
                "message", "Unable to download current SPL version."
            ),
            "available_versions": available_versions,
        }

    comparison = compare_spl_labels(
        previous_label,
        current_label,
    )

    if comparison.get("status") != "success":
        return comparison

    comparison["version_history"] = history
    comparison["available_versions"] = available_versions
    comparison["requested_previous_version"] = str(previous_version)
    comparison["requested_current_version"] = str(current_version)

    return comparison

def extract_spl_metadata(label):
    """
    Extract SET ID, SPL version, effective date and document ID.

    This function does not infer a publication date.
    """
    root, error = _parse_xml(label)
    if error:
        return {
            "status": "error",
            "message": error,
            "metadata": None
        }

    fallback_set_id = label.get("set_id") if isinstance(label, dict) else None
    return {
        "status": "success",
        "metadata": _metadata_from_root(root, fallback_set_id)
    }


def _extract_sections_from_root(root):
    """Extract section titles and full section text from an SPL root."""
    sections = []

    for section in root.iter():
        if not _local_name(section.tag).endswith("section"):
            continue

        title_element = None
        for child in section.iter():
            if _local_name(child.tag).endswith("title"):
                title_element = child
                break

        if title_element is None:
            continue

        title = " ".join("".join(title_element.itertext()).split())
        text = " ".join("".join(section.itertext()).split())

        if title and text:
            sections.append({
                "title": title,
                "text": text
            })

    return sections


def compare_spl_labels(previous_label, current_label):
    """
    Compare two already-retrieved DailyMed SPL label documents.

    Compares sections by normalized title and reports added, removed
    and changed sections. It does not claim that either document is
    the latest label; callers must supply the two intended versions.
    """
    previous_root, previous_error = _parse_xml(previous_label)
    if previous_error:
        return {
            "status": "error",
            "message": "Previous label: " + previous_error
        }

    current_root, current_error = _parse_xml(current_label)
    if current_error:
        return {
            "status": "error",
            "message": "Current label: " + current_error
        }

    previous_set_id = (
        previous_label.get("set_id")
        if isinstance(previous_label, dict) else None
    )
    current_set_id = (
        current_label.get("set_id")
        if isinstance(current_label, dict) else None
    )

    previous_metadata = _metadata_from_root(
        previous_root, previous_set_id
    )
    current_metadata = _metadata_from_root(
        current_root, current_set_id
    )

    def normalize_title(title):
        return re.sub(r"\s+", " ", title).strip().casefold()

    previous_sections = _extract_sections_from_root(previous_root)
    current_sections = _extract_sections_from_root(current_root)

    previous_map = {}
    current_map = {}

    for section in previous_sections:
        key = normalize_title(section["title"])
        previous_map.setdefault(key, []).append(section)

    for section in current_sections:
        key = normalize_title(section["title"])
        current_map.setdefault(key, []).append(section)

    added = []
    removed = []
    changed = []
    unchanged = []

    all_keys = sorted(set(previous_map) | set(current_map))

    for key in all_keys:
        old_items = previous_map.get(key, [])
        new_items = current_map.get(key, [])

        if not old_items:
            for item in new_items:
                added.append(item)
            continue

        if not new_items:
            for item in old_items:
                removed.append(item)
            continue

        # Preserve duplicate section headings by comparing in document order.
        paired_count = min(len(old_items), len(new_items))

        for index in range(paired_count):
            old_item = old_items[index]
            new_item = new_items[index]

            if old_item["text"] == new_item["text"]:
                unchanged.append({
                    "title": new_item["title"]
                })
            else:
                diff_lines = list(unified_diff(
                    old_item["text"].split(),
                    new_item["text"].split(),
                    fromfile="previous",
                    tofile="current",
                    lineterm=""
                ))
                changed.append({
                    "title": new_item["title"],
                    "previous_text": old_item["text"],
                    "current_text": new_item["text"],
                    "text_diff": diff_lines
                })

        for item in old_items[paired_count:]:
            removed.append(item)

        for item in new_items[paired_count:]:
            added.append(item)

    return {
        "status": "success",
        "previous_metadata": previous_metadata,
        "current_metadata": current_metadata,
        "same_set_id": (
            previous_metadata.get("set_id")
            == current_metadata.get("set_id")
        ),
        "version_changed": (
            previous_metadata.get("spl_version")
            != current_metadata.get("spl_version")
        ),
        "effective_date_changed": (
            previous_metadata.get("effective_date")
            != current_metadata.get("effective_date")
        ),
        "summary": {
            "previous_section_count": len(previous_sections),
            "current_section_count": len(current_sections),
            "added_section_count": len(added),
            "removed_section_count": len(removed),
            "changed_section_count": len(changed),
            "unchanged_section_count": len(unchanged),
        },
        "added_sections": added,
        "removed_sections": removed,
        "changed_sections": changed,
        "unchanged_sections": unchanged,
    }


def extract_spl_text(label):
    """Extract readable text from a DailyMed SPL XML label."""
    root, error = _parse_xml(label)
    if error:
        return {
            "status": "error",
            "message": error
        }

    text_parts = []
    for element in root.iter():
        if element.text:
            text = element.text.strip()
            if text:
                text_parts.append(text)

    return {
        "status": "success",
        "text": "\n".join(text_parts)
    }


def extract_spl_sections(label):
    """Extract structured section titles and text from a DailyMed SPL."""
    root, error = _parse_xml(label)
    if error:
        return {
            "status": "error",
            "message": error
        }

    return {
        "status": "success",
        "sections": _extract_sections_from_root(root)
    }


def extract_spl_product_metadata(label):
    """
    Extract structured product-level route and dosage form
    from a DailyMed SPL XML label.

    Does not infer route from product title or narrative PK text.
    """
    root, error = _parse_xml(label)

    if error:
        return {
            "status": "error",
            "message": error,
            "routes": [],
            "dosage_forms": [],
        }

    routes = []
    dosage_forms = []

    for consumed_in in root.iter():
        if _local_name(consumed_in.tag) != "consumedin":
            continue

        for element in consumed_in.iter():
            if _local_name(element.tag) != "routecode":
                continue

            code = element.attrib.get("code")
            display_name = element.attrib.get("displayName")

            if code or display_name:
                record = {
                    "code": code,
                    "code_system": element.attrib.get("codeSystem"),
                    "display_name": display_name,
                }

                if record not in routes:
                    routes.append(record)

    for element in root.iter():
        if _local_name(element.tag) != "formcode":
            continue

        code = element.attrib.get("code")
        display_name = element.attrib.get("displayName")

        if code or display_name:
            record = {
                "code": code,
                "code_system": element.attrib.get("codeSystem"),
                "display_name": display_name,
            }

            if record not in dosage_forms:
                dosage_forms.append(record)

    return {
        "status": (
            "success"
            if routes or dosage_forms
            else "not_found"
        ),
        "routes": routes,
        "dosage_forms": dosage_forms,
    }

__all__ = [
    "DAILYMED_BASE_URL",
    "get_spls_by_rxcui",
    "search_spls_by_generic_name",
    "get_spl_by_setid",
    "get_spl_version_history",
    "get_spl_version_by_setid",
    "compare_spl_labels",
    "compare_dailymed_versions",
    "extract_spl_metadata",
    "extract_spl_text",
    "extract_spl_sections",
]


def _classify_spl_content(title):
    """Classify SPL content by section title without inferring clinical meaning."""
    value = (title or "").casefold()
    rules = [
        ("drug_interactions", ("drug interactions", "interactions")),
        ("dosage_and_administration", ("dosage", "administration", "dose")),
        ("contraindications", ("contraindications",)),
        ("warnings_and_precautions", ("warning", "precaution", "boxed warning")),
        ("adverse_reactions", ("adverse reactions", "side effects")),
        ("use_in_specific_populations", ("use in specific populations", "pregnancy", "lactation")),
        ("clinical_pharmacology", ("clinical pharmacology", "pharmacokinetics", "mechanism of action")),
    ]
    for category, terms in rules:
        if any(term in value for term in terms):
            return category
    return "other"


def _element_text(element):
    return " ".join(" ".join(element.itertext()).split())



def _extract_spl_tables(root):
    """Extract SPL tables with section context and complete cell structure."""
    tables = []

    def walk(node, current_section=""):
        node_name = _local_name(node.tag)
        section_title = current_section

        if node_name == "section":
            direct_title = next(
                (
                    child for child in list(node)
                    if _local_name(child.tag) == "title"
                ),
                None,
            )
            if direct_title is not None:
                section_title = _element_text(direct_title)

        if node_name == "table":
            rows = []
            cell_types = []
            cell_attributes = []

            for row in node.iter():
                if _local_name(row.tag) in ("tr", "row"):
                    cells = []
                    types = []
                    attributes = []

                    for cell in list(row):
                        if _local_name(cell.tag) in ("td", "th", "entry"):
                            cells.append(_element_text(cell))
                            types.append(_local_name(cell.tag))
                            attributes.append(dict(cell.attrib))

                    if cells:
                        rows.append(cells)
                        cell_types.append(types)
                        cell_attributes.append(attributes)

            if rows:
                tables.append({
                    "section_title": section_title or "Unassigned section",
                    "category": _classify_spl_content(section_title),
                    "table_index": len(tables) + 1,
                    "rows": rows,
                    "row_cell_types": cell_types,
                    "row_cell_attributes": cell_attributes,
                })

            return

        for child in list(node):
            walk(child, section_title)

    walk(root)
    return tables

def _expand_spl_table_grid(rows, row_cell_attributes=None):
    """Expand merged SPL table cells using rowspan and colspan."""
    if not isinstance(rows, list):
        raise TypeError("rows must be a list.")

    if row_cell_attributes is None:
        row_cell_attributes = [[] for _ in rows]

    if len(row_cell_attributes) != len(rows):
        raise ValueError("Row and attribute counts do not match.")

    grid_rows = []
    active_spans = {}

    for row_index, row in enumerate(rows):
        if not isinstance(row, list):
            raise TypeError(f"Row {row_index + 1} must be a list.")

        attributes = row_cell_attributes[row_index]

        if len(attributes) != len(row):
            raise ValueError(
                f"Cell and attribute counts differ in row {row_index + 1}."
            )

        current_grid = {}
        next_spans = {}

        for column, (value, remaining) in active_spans.items():
            current_grid[column] = value
            if remaining > 1:
                next_spans[column] = (value, remaining - 1)

        cursor = 0

        for cell_index, value in enumerate(row):
            cell_attributes = attributes[cell_index] or {}

            try:
                colspan = int(cell_attributes.get("colspan", 1))
                rowspan = int(cell_attributes.get("rowspan", 1))
            except (TypeError, ValueError):
                raise ValueError(
                    f"Invalid span in row {row_index + 1}, "
                    f"cell {cell_index + 1}."
                )

            if colspan < 1 or rowspan < 1:
                raise ValueError("Cell spans must be positive integers.")

            while any(
                column in current_grid
                for column in range(cursor, cursor + colspan)
            ):
                cursor += 1

            for column in range(cursor, cursor + colspan):
                current_grid[column] = value

                if rowspan > 1:
                    next_spans[column] = (value, rowspan - 1)

            cursor += colspan

        grid_rows.append(current_grid)
        active_spans = next_spans

    width = max(
        (max(row.keys()) + 1 for row in grid_rows if row),
        default=0,
    )

    return [
        [row.get(column, "") for column in range(width)]
        for row in grid_rows
    ]


def _parse_spl_ratio_cell(value):
    """Extract a PK ratio, confidence interval, and explanatory text."""
    text = str(value or "").strip()

    ratio_match = re.match(
        r"^\s*(\d+(?:\.\d+)?)",
        text
    )

    interval_matches = re.findall(
        r"\(\s*(\d+(?:\.\d+)?)\s*[-–—]\s*"
        r"(\d+(?:\.\d+)?)\s*\)",
        text
    )

    remaining_text = re.sub(
        r"^\s*\d+(?:\.\d+)?",
        "",
        text,
        count=1
    )

    remaining_text = re.sub(
        r"\(\s*\d+(?:\.\d+)?\s*[-–—]\s*"
        r"\d+(?:\.\d+)?\s*\)",
        "",
        remaining_text
    ).strip()

    return {
        "value": ratio_match.group(1) if ratio_match else None,
        "confidence_interval": (
            {
                "lower": interval_matches[-1][0],
                "upper": interval_matches[-1][1],
            }
            if interval_matches else None
        ),
        "explanatory_text": remaining_text or None,
        "raw_text": text,
    }

def _extract_spl_pk_interaction_table(table):
    """Extract structured PK interaction evidence from an SPL table."""
    rows = table.get("rows", [])
    attributes = table.get("row_cell_attributes", [])

    grid = _expand_spl_table_grid(rows, attributes)

    if len(grid) < 3 or len(grid[0]) < 5:
        return {
            "status": "unsupported_table_structure",
            "message": "Expected a two-row header and five data columns.",
            "records": [],
        }

    records = []

    for row_index, row in enumerate(grid[2:], start=3):
        if len(row) < 5 or not any(str(cell).strip() for cell in row):
            continue

        descriptor = str(row[0]).strip()

        note_match = re.search(
            r"\b(Refer to|Based on|Drug interactions? with|"
            r"Drug interaction with)\b",
            descriptor,
            flags=re.IGNORECASE,
        )

        drug_descriptor = (
            descriptor[:note_match.start()].strip()
            if note_match else descriptor
        )

        explanatory_note = (
            descriptor[note_match.start():].strip()
            if note_match else None
        )

        drug_descriptor = re.sub(
            r"\[.*?\]",
            "",
            drug_descriptor
        ).strip()

        if ":" in drug_descriptor:
            interaction_category, drug_name = (
                part.strip()
                for part in drug_descriptor.split(":", 1)
            )
        else:
            interaction_category = None
            drug_name = drug_descriptor

        records.append({
            "source_section": table.get("section_title"),
            "source_table_index": table.get("table_index"),
            "source_row_index": row_index,
            "interaction_category": interaction_category,
            "drug_name": drug_name,
            "drug_descriptor": descriptor,
            "explanatory_note": explanatory_note,
            "concomitant_drug_regimen": str(row[1]).strip(),
            "abrocitinib_dose": str(row[2]).strip(),
            "cmax_ratio": _parse_spl_ratio_cell(row[3]),
            "auc_ratio": _parse_spl_ratio_cell(row[4]),
            "source_row": row,
        })

    return {
        "status": "success",
        "source_section": table.get("section_title"),
        "source_table_index": table.get("table_index"),
        "record_count": len(records),
        "records": records,
    }



def compare_spl_pk_interaction_tables(previous_table, current_table):
    """Compare drug-specific PK interaction evidence between two SPL tables."""

    previous = _extract_spl_pk_interaction_table(previous_table)
    current = _extract_spl_pk_interaction_table(current_table)

    if previous.get("status") != "success":
        return {
            "status": "previous_extraction_failed",
            "previous_result": previous,
            "records": {},
        }

    if current.get("status") != "success":
        return {
            "status": "current_extraction_failed",
            "current_result": current,
            "records": {},
        }

    previous_records = {
        record["drug_name"].strip().casefold(): record
        for record in previous["records"]
    }

    current_records = {
        record["drug_name"].strip().casefold(): record
        for record in current["records"]
    }

    previous_names = set(previous_records)
    current_names = set(current_records)

    added = [
        current_records[name]
        for name in sorted(current_names - previous_names)
    ]

    removed = [
        previous_records[name]
        for name in sorted(previous_names - current_names)
    ]

    numeric_changes = []
    explanatory_text_changes = []
    interaction_metadata_changes = []
    regimen_changes = []
    unchanged = []

    def ratio_measurements(record, field):
        ratio = record.get(field) or {}
        return {
            "value": ratio.get("value"),
            "confidence_interval": ratio.get("confidence_interval"),
        }

    def ratio_explanations(record, field):
        ratio = record.get(field) or {}
        return ratio.get("explanatory_text")

    for name in sorted(previous_names & current_names):
        old_record = previous_records[name]
        new_record = current_records[name]

        drug_result = {
            "drug_name": new_record["drug_name"],
            "changes": {},
            "previous_source_row": old_record.get("source_row"),
            "current_source_row": new_record.get("source_row"),
        }

        for field in ("cmax_ratio", "auc_ratio"):
            old_measurement = ratio_measurements(old_record, field)
            new_measurement = ratio_measurements(new_record, field)

            if old_measurement != new_measurement:
                drug_result["changes"][field] = {
                    "previous": old_measurement,
                    "current": new_measurement,
                }

        if drug_result["changes"]:
            numeric_changes.append(drug_result)

        text_result = {
            "drug_name": new_record["drug_name"],
            "changes": {},
            "previous_source_row": old_record.get("source_row"),
            "current_source_row": new_record.get("source_row"),
        }

        for field in ("cmax_ratio", "auc_ratio"):
            old_text = ratio_explanations(old_record, field)
            new_text = ratio_explanations(new_record, field)

            if old_text != new_text:
                text_result["changes"][field] = {
                    "previous": old_text,
                    "current": new_text,
                }

        if text_result["changes"]:
            explanatory_text_changes.append(text_result)

        metadata_fields = (
            "interaction_category",
            "explanatory_note",
        )

        metadata_result = {
            "drug_name": new_record["drug_name"],
            "changes": {},
            "previous_source_row": old_record.get("source_row"),
            "current_source_row": new_record.get("source_row"),
        }

        for field in metadata_fields:
            if old_record.get(field) != new_record.get(field):
                metadata_result["changes"][field] = {
                    "previous": old_record.get(field),
                    "current": new_record.get(field),
                }

        if metadata_result["changes"]:
            interaction_metadata_changes.append(metadata_result)

        regimen_fields = (
            "concomitant_drug_regimen",
            "abrocitinib_dose",
        )

        regimen_result = {
            "drug_name": new_record["drug_name"],
            "changes": {},
            "previous_source_row": old_record.get("source_row"),
            "current_source_row": new_record.get("source_row"),
        }

        for field in regimen_fields:
            if old_record.get(field) != new_record.get(field):
                regimen_result["changes"][field] = {
                    "previous": old_record.get(field),
                    "current": new_record.get(field),
                }

        if regimen_result["changes"]:
            regimen_changes.append(regimen_result)

        if not any((
            drug_result["changes"],
            text_result["changes"],
            metadata_result["changes"],
            regimen_result["changes"],
        )):
            unchanged.append({
                "drug_name": new_record["drug_name"],
                "record": new_record,
            })

    changed_names = {
        item["drug_name"].casefold()
        for category in (
            numeric_changes,
            explanatory_text_changes,
            interaction_metadata_changes,
            regimen_changes,
        )
        for item in category
    }

    return {
        "status": "success",
        "previous_source_section": previous.get("source_section"),
        "current_source_section": current.get("source_section"),
        "previous_record_count": len(previous_records),
        "current_record_count": len(current_records),
        "added_count": len(added),
        "removed_count": len(removed),
        "changed_count": len(changed_names),
        "unchanged_count": len(unchanged),
        "added_records": added,
        "removed_records": removed,
        "numeric_changes": numeric_changes,
        "explanatory_text_changes": explanatory_text_changes,
        "interaction_metadata_changes": interaction_metadata_changes,
        "regimen_changes": regimen_changes,
        "unchanged_records": unchanged,
    }


def _extract_spl_ddi_interactions(table):
    """Extract structured drug interaction evidence from a DailyMed SPL table."""

    section_title = table.get("section_title", "")
    rows = table.get("rows", [])

    section_key = str(section_title).casefold()

    if "7.1" in section_key:
        interaction_direction = "other_drug_to_index_drug"
    elif "7.2" in section_key:
        interaction_direction = "index_drug_to_other_drug"
    else:
        return {
            "status": "unsupported_section",
            "message": "Expected DailyMed interaction section 7.1 or 7.2.",
            "records": [],
        }

    records = []
    current_record = None

    for row_index, row in enumerate(rows, start=1):

        if not isinstance(row, list) or not row:
            continue

        cells = [str(cell or "").strip() for cell in row]

        if len(cells) == 1:
            if current_record is not None:
                records.append(current_record)

            current_record = {
                "interaction_direction": interaction_direction,
                "interaction_category": cells[0],
                "clinical_impact": None,
                "intervention": None,
                "additional_fields": {},
                "source_section": section_title,
                "source_table_index": table.get("table_index"),
                "source_row_indices": [row_index],
                "source_rows": [row],
            }

            continue

        if len(cells) >= 2 and current_record is not None:

            field_name = cells[0].strip().casefold()
            field_value = cells[1].strip()

            if field_name == "clinical impact":
                current_record["clinical_impact"] = field_value

            elif field_name == "intervention":
                current_record["intervention"] = field_value

            else:
                current_record["additional_fields"][cells[0]] = field_value

            current_record["source_row_indices"].append(row_index)
            current_record["source_rows"].append(row)

    if current_record is not None:
        records.append(current_record)

    if not records:
        return {
            "status": "no_interaction_records",
            "source_section": section_title,
            "records": [],
        }

    return {
        "status": "success",
        "source_section": section_title,
        "interaction_direction": interaction_direction,
        "record_count": len(records),
        "records": records,
    }


def compare_spl_ddi_interactions(previous_table, current_table):
    """Compare structured DailyMed DDI evidence across SPL versions."""

    previous = _extract_spl_ddi_interactions(previous_table)
    current = _extract_spl_ddi_interactions(current_table)

    if previous.get("status") != "success":
        return {
            "status": "previous_extraction_failed",
            "previous_result": previous,
        }

    if current.get("status") != "success":
        return {
            "status": "current_extraction_failed",
            "current_result": current,
        }

    def category_key(record):
        text = " ".join((
            record.get("interaction_category", ""),
            record.get("clinical_impact", ""),
        )).casefold()

        if "antiplatelet" in text:
            return "antiplatelet_therapy"

        if "p-gp" in text or "p glycoprotein" in text:
            return "p_gp_substrates"

        if "cyp2c19" in record.get("interaction_category", "").casefold():
            return "cyp2c19_substrates"

        if "cyp2c19" in text and "substrate" in text:
            return "cyp2c19_substrates"

        if "cyp2c9" in record.get("interaction_category", "").casefold():
            return "cyp2c9_interactions"

        return _normalize_spl_key(
            record.get("interaction_category", "")
        )

    previous_records = {
        category_key(record): record
        for record in previous["records"]
    }

    current_records = {
        category_key(record): record
        for record in current["records"]
    }

    previous_keys = set(previous_records)
    current_keys = set(current_records)

    added = [
        current_records[key]
        for key in sorted(current_keys - previous_keys)
    ]

    removed = [
        previous_records[key]
        for key in sorted(previous_keys - current_keys)
    ]

    renamed = []
    clinical_impact_changes = []
    intervention_changes = []
    unchanged = []

    for key in sorted(previous_keys & current_keys):

        old = previous_records[key]
        new = current_records[key]

        result = {
            "interaction_category": new["interaction_category"],
            "canonical_category_key": key,
            "changes": {},
            "previous_source_rows": old.get("source_rows"),
            "current_source_rows": new.get("source_rows"),
        }

        if (
            _normalize_spl_key(old.get("interaction_category", ""))
            != _normalize_spl_key(new.get("interaction_category", ""))
        ):
            result["changes"]["interaction_category"] = {
                "previous": old.get("interaction_category"),
                "current": new.get("interaction_category"),
            }
            renamed.append(result)

        if old.get("clinical_impact") != new.get("clinical_impact"):
            result["changes"]["clinical_impact"] = {
                "previous": old.get("clinical_impact"),
                "current": new.get("clinical_impact"),
            }
            clinical_impact_changes.append(result)

        if old.get("intervention") != new.get("intervention"):
            result["changes"]["intervention"] = {
                "previous": old.get("intervention"),
                "current": new.get("intervention"),
            }
            intervention_changes.append(result)

        if not result["changes"]:
            unchanged.append({
                "interaction_category": new["interaction_category"],
                "record": new,
            })

    changed_keys = {
        item["canonical_category_key"]
        for category in (
            renamed,
            clinical_impact_changes,
            intervention_changes,
        )
        for item in category
    }

    return {
        "status": "success",
        "previous_source_section": previous.get("source_section"),
        "current_source_section": current.get("source_section"),
        "previous_record_count": previous.get("record_count"),
        "current_record_count": current.get("record_count"),
        "added_count": len(added),
        "removed_count": len(removed),
        "renamed_count": len(renamed),
        "clinical_impact_change_count": len(clinical_impact_changes),
        "intervention_change_count": len(intervention_changes),
        "changed_count": len(changed_keys),
        "unchanged_count": len(unchanged),
        "added_records": added,
        "removed_records": removed,
        "renamed_categories": renamed,
        "clinical_impact_changes": clinical_impact_changes,
        "intervention_changes": intervention_changes,
        "unchanged_records": unchanged,
    }

def _normalize_spl_key(value):
    """Normalize superficial XML text differences without changing values."""
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().casefold()


def _normalize_spl_cell(value):
    """Comparison normalization; retains clinically meaningful punctuation."""
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _extract_numeric_measurements(value):
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text)

    number = r"[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
    unit = (
        r"%|mg(?:/kg|/m2|/m²)?|mcg(?:/kg)?|µg(?:/kg)?|μg(?:/kg)?|"
        r"g(?:/kg)?|kg|mL|ml|L|mmol/L|mEq/L|ng/mL|µmol/L|umol/L|"
        r"hours?|hrs?|minutes?|mins?|days?|weeks?|years?|"
        r"fold|times|x"
    )

    matches = []
    unit_pattern = re.compile(
        rf"(?<![A-Za-z0-9]){number}(?:\s*(?:to|[-–])\s*{number})?\s*"
        rf"(?:{unit})(?![A-Za-z])",
        re.IGNORECASE,
    )

    for match in unit_pattern.finditer(text):
        token = re.sub(r"\s+", " ", match.group(0)).strip()
        token = re.sub(r"\s*%", "%", token)
        matches.append(token.casefold())

    parameter_pattern = re.compile(
        rf"\b(?:AUC|Cmax|Cmin|Tmax|T1/2|half[- ]life|"
        rf"eGFR|INR|QTc)\b[^0-9]{{0,24}}({number})",
        re.IGNORECASE,
    )

    unit_spans = [match.span() for match in unit_pattern.finditer(text)]

    for match in parameter_pattern.finditer(text):
        value_span = match.span(1)

        if any(
            start <= value_span[0] and value_span[1] <= end
            for start, end in unit_spans
        ):
            continue

        token = re.sub(r"\s+", " ", match.group(1)).strip()
        matches.append(token.casefold())

    return list(dict.fromkeys(matches))
def _classify_numeric_evidence(section_title, cell_text):
    """Classify the context of numerical evidence in a DailyMed table cell."""
    section = str(section_title or "").casefold()
    text = str(cell_text or "").casefold()

    if any(term in text for term in (
        "cmax", "cmin", "auc", "tmax", "half-life",
        "half life", "clearance", "bioavailability"
    )):
        return "pk_measurement"

    if any(term in section for term in (
        "dosage", "dose", "administration"
    )) or any(term in text for term in (
        "mg", "mcg", "microgram", "once daily",
        "twice daily", "every 12 hours", "every 24 hours"
    )):
        return "dosage"

    if any(term in text for term in (
        "response rate", "clinical response", "remission",
        "placebo", "efficacy", "survival", "risk reduction"
    )):
        return "clinical_outcome"

    if any(term in text for term in (
        "pbpk", "physiologically-based pharmacokinetic",
        "exposure", "enzyme induction", "enzyme inhibition"
    )):
        return "explanatory_quantitative"

    return "unclassified"

def _compare_spl_table_cells(
    previous_rows,
    current_rows,
    previous_types=None,
    current_types=None,
    section_title=None,
):
    """Compare table cells and distinguish header wording from content changes."""
    previous_types = previous_types or []
    current_types = current_types or []
    old_rows = previous_rows or []
    new_rows = current_rows or []
    row_matcher = __import__("difflib").SequenceMatcher(
        a=[" | ".join(_normalize_spl_cell(c) for c in row) for row in old_rows],
        b=[" | ".join(_normalize_spl_cell(c) for c in row) for row in new_rows],
        autojunk=False,
    )

    cell_changes = []
    added_rows, removed_rows, changed_row_groups = [], [], []

    for tag, i1, i2, j1, j2 in row_matcher.get_opcodes():
        if tag == "equal":
            continue
        if tag == "insert":
            added_rows.extend(new_rows[j1:j2])
            for offset, row in enumerate(new_rows[j1:j2]):
                for col_index, value in enumerate(row):
                    cell_changes.append({
                        "change_type": "cell_added",
                        "row_index": j1 + offset + 1,
                        "column_index": col_index + 1,
                        "previous_value": None,
                        "current_value": value,
                        "previous_numeric_values": [],
"current_numeric_values": _extract_numeric_measurements(value),
"numeric_evidence_type": (
    _classify_numeric_evidence(section_title, value)
    if _extract_numeric_measurements(value)
    else None
),
"is_header": (j1 + offset == 0),
                    })
            continue
        if tag == "delete":
            removed_rows.extend(old_rows[i1:i2])
            for offset, row in enumerate(old_rows[i1:i2]):
                for col_index, value in enumerate(row):
                    cell_changes.append({
                        "change_type": "cell_removed",
                        "row_index": i1 + offset + 1,
                        "column_index": col_index + 1,
                        "previous_value": value,
                        "current_value": None,
                        "previous_numeric_values": _extract_numeric_measurements(value),
"current_numeric_values": [],
"numeric_evidence_type": (
    _classify_numeric_evidence(section_title, value)
    if _extract_numeric_measurements(value)
    else None
),
"is_header": (i1 + offset == 0),
                    })
            continue

        old_group = old_rows[i1:i2]
        new_group = new_rows[j1:j2]
        changed_row_groups.append({
            "previous_rows": [" | ".join(row) for row in old_group],
            "current_rows": [" | ".join(row) for row in new_group],
        })

        # Pair rows in the replaced block by order; retain all raw values.
        for row_offset in range(max(len(old_group), len(new_group))):
            old_row = old_group[row_offset] if row_offset < len(old_group) else []
            new_row = new_group[row_offset] if row_offset < len(new_group) else []
            for col_index in range(max(len(old_row), len(new_row))):
                old_value = old_row[col_index] if col_index < len(old_row) else None
                new_value = new_row[col_index] if col_index < len(new_row) else None
                if old_value is not None and new_value is not None:
                    if _normalize_spl_cell(old_value) == _normalize_spl_cell(new_value):
                        continue
                    change_type = "cell_modified"
                elif old_value is None:
                    change_type = "cell_added"
                else:
                    change_type = "cell_removed"

                old_nums = _extract_numeric_measurements(old_value) if old_value is not None else []
                new_nums = _extract_numeric_measurements(new_value) if new_value is not None else []
                old_row_index = i1 + row_offset
                new_row_index = j1 + row_offset
                old_cell_type = (
                    previous_types[old_row_index][col_index]
                    if old_row_index < len(previous_types)
                    and col_index < len(previous_types[old_row_index]) else ""
                )
                new_cell_type = (
                    current_types[new_row_index][col_index]
                    if new_row_index < len(current_types)
                    and col_index < len(current_types[new_row_index]) else ""
                )
                is_header = (
                    old_row_index == 0 or new_row_index == 0
                    or old_cell_type == "th" or new_cell_type == "th"
                )
                cell_changes.append({
                    "change_type": change_type,
                    "row_index": new_row_index + 1,
                    "previous_row_index": old_row_index + 1,
                    "column_index": col_index + 1,
                    "previous_value": old_value,
                    "current_value": new_value,
                    "previous_numeric_values": old_nums,
                    "current_numeric_values": new_nums,
                    "numeric_values_changed": old_nums != new_nums,
"numeric_evidence_type": (
    _classify_numeric_evidence(
        section_title,
        str(old_value or "") + " " + str(new_value or ""),
    )
    if old_nums or new_nums
    else None
),
"is_header": is_header,
                })

    header_changes = [x for x in cell_changes if x.get("is_header")]
    content_changes = [x for x in cell_changes if not x.get("is_header")]
    numeric_changes = [x for x in content_changes if x.get("numeric_values_changed")]

    if cell_changes and not content_changes:
        table_change_type = "header_wording_only"
    elif numeric_changes:
        table_change_type = "quantitative_content_change"
    elif content_changes:
        table_change_type = "table_content_change"
    else:
        table_change_type = "row_structure_change"

    return {
        "added_rows": [" | ".join(row) for row in added_rows],
        "removed_rows": [" | ".join(row) for row in removed_rows],
        "changed_row_groups": changed_row_groups,
        "cell_changes": cell_changes,
        "header_changes": header_changes,
        "content_changes": content_changes,
        "numeric_changes": numeric_changes,
        "table_change_type": table_change_type,
        "header_only_change": bool(cell_changes) and not content_changes,
    }


def _compare_spl_table_rows(previous_rows, current_rows):
    """Backward-compatible row comparator enriched with cell-level results."""
    return _compare_spl_table_cells(previous_rows, current_rows)


def _build_spl_narrative_changes(base_comparison):
    """
    Compare SPL narrative content at sentence level.

    Sentence identity is normalized for Unicode, punctuation, spacing, and
    hyphenation. Matching is duplicate-aware and independent of sentence order.
    Unmatched sentences are paired conservatively as possible revisions so
    that edits such as a dose change are reported as complete old/new sentences.

    This is a textual comparison aid, not a clinical-significance classifier.
    """
    from collections import Counter
    from difflib import SequenceMatcher

    records = []

    def normalized_tokens(text):
        value = unicodedata.normalize("NFKC", str(text or "")).casefold()
        value = value.replace("\u00a0", " ")
        value = re.sub(r"[\u2010-\u2015\u2212]", "-", value)
        value = value.replace("-", " ")
        return re.findall(r"[^\W_]+(?:['’][^\W_]+)?", value, flags=re.UNICODE)

    def sentence_key(sentence):
        return " ".join(normalized_tokens(sentence))

    def split_sentences(text):
        """
        Split collapsed SPL text conservatively at sentence-ending punctuation.
        Keep the original sentence wording for the resulting evidence.
        """
        value = " ".join(str(text or "").split()).strip()
        if not value:
            return []

        # Protect common abbreviations that occur inside label prose.
        protected = {
            "e.g.": "eg<ABBR>",
            "i.e.": "ie<ABBR>",
            "etc.": "etc<ABBR>",
            "vs.": "vs<ABBR>",
            "dr.": "dr<ABBR>",
            "fig.": "fig<ABBR>",
            "no.": "no<ABBR>",
            "approx.": "approx<ABBR>",
        }
        for original, replacement in protected.items():
            value = re.sub(
                re.escape(original),
                replacement,
                value,
                flags=re.IGNORECASE,
            )

        pieces = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])", value)
        sentences = []
        for piece in pieces:
            piece = piece.strip()
            if not piece:
                continue
            for original, replacement in protected.items():
                piece = re.sub(
                    re.escape(replacement),
                    original,
                    piece,
                    flags=re.IGNORECASE,
                )
            sentences.append(piece)
        return sentences

    def unique_phrases(phrases):
        # Preserve duplicate sentence multiplicity: do not deduplicate here.
        return [" ".join(str(x or "").split()).strip()
                for x in phrases if str(x or "").strip()]

    def add_record(title, category, change_type, previous_text, current_text,
                   added_phrases=None, removed_phrases=None):
        records.append({
            "section_title": title,
            "category": category,
            "change_type": change_type,
            "previous_text": previous_text,
            "current_text": current_text,
            "added_phrases": unique_phrases(added_phrases or []),
            "removed_phrases": unique_phrases(removed_phrases or []),
        })

    def compare_sentence_lists(old_sentences, new_sentences):
        """
        Match identical normalized sentences regardless of position, while
        respecting duplicate counts. Then pair only sufficiently similar
        leftovers as sentence revisions.
        """
        old_remaining = list(old_sentences)
        new_remaining = list(new_sentences)

        old_counts = Counter(sentence_key(x) for x in old_remaining)
        new_counts = Counter(sentence_key(x) for x in new_remaining)

        # Remove the shared multiplicity of each normalized sentence.
        shared = {
            key: min(count, new_counts.get(key, 0))
            for key, count in old_counts.items()
        }
        for key, count in shared.items():
            if count:
                old_to_remove = count
                kept = []
                for sentence in old_remaining:
                    if old_to_remove and sentence_key(sentence) == key:
                        old_to_remove -= 1
                    else:
                        kept.append(sentence)
                old_remaining = kept

                new_to_remove = count
                kept = []
                for sentence in new_remaining:
                    if new_to_remove and sentence_key(sentence) == key:
                        new_to_remove -= 1
                    else:
                        kept.append(sentence)
                new_remaining = kept

        # Find conservative one-to-one matches for edited sentences.
        candidates = []
        for old_index, old_sentence in enumerate(old_remaining):
            old_key = sentence_key(old_sentence)
            old_set = set(old_key.split())
            for new_index, new_sentence in enumerate(new_remaining):
                new_key = sentence_key(new_sentence)
                new_set = set(new_key.split())
                if not old_key or not new_key:
                    continue
                ratio = SequenceMatcher(
                    None, old_key.split(), new_key.split(), autojunk=False
                ).ratio()
                common = len(old_set & new_set)
                # Avoid pairing unrelated sentences just because both are short.
                if ratio >= 0.60 and (common >= 2 or ratio >= 0.85):
                    candidates.append((ratio, common, old_index, new_index))

        candidates.sort(reverse=True)
        used_old, used_new = set(), set()
        paired_old, paired_new = set(), set()
        paired_indices = []
        for _ratio, _common, old_index, new_index in candidates:
            if old_index in used_old or new_index in used_new:
                continue
            used_old.add(old_index)
            used_new.add(new_index)
            paired_old.add(old_index)
            paired_new.add(new_index)
            paired_indices.append((old_index, new_index))

        removed = [
            sentence for index, sentence in enumerate(old_remaining)
            if index not in paired_old
        ]
        added = [
            sentence for index, sentence in enumerate(new_remaining)
            if index not in paired_new
        ]

        # A paired revision is represented by the complete new and old sentence.
        for old_index, new_index in paired_indices:
            removed.append(old_remaining[old_index])
            added.append(new_remaining[new_index])

        return added, removed

    for item in base_comparison.get("changed_sections", []):
        old_text = item.get("previous_text", "")
        new_text = item.get("current_text", "")
        added, removed = compare_sentence_lists(
            split_sentences(old_text),
            split_sentences(new_text),
        )
        add_record(
            item.get("title", "Untitled section"),
            _classify_spl_content(item.get("title")),
            "modified",
            old_text,
            new_text,
            added,
            removed,
        )

    for item in base_comparison.get("added_sections", []):
        text = item.get("text", "")
        add_record(
            item.get("title", "Untitled section"),
            _classify_spl_content(item.get("title")),
            "section_added",
            "",
            text,
            split_sentences(text) or ([text] if text else []),
            [],
        )

    for item in base_comparison.get("removed_sections", []):
        text = item.get("text", "")
        add_record(
            item.get("title", "Untitled section"),
            _classify_spl_content(item.get("title")),
            "section_removed",
            text,
            "",
            [],
            split_sentences(text) or ([text] if text else []),
        )

    category_summary = {}
    for item in records:
        category = item["category"]
        category_summary[category] = category_summary.get(category, 0) + 1

    return {
        "summary": {
            "modified_section_count": sum(
                x["change_type"] == "modified" for x in records
            ),
            "added_section_count": sum(
                x["change_type"] == "section_added" for x in records
            ),
            "removed_section_count": sum(
                x["change_type"] == "section_removed" for x in records
            ),
            "added_phrase_count": sum(
                len(x["added_phrases"]) for x in records
            ),
            "removed_phrase_count": sum(
                len(x["removed_phrases"]) for x in records
            ),
        },
        "category_summary": category_summary,
        "changes": records,
        "scope_note": (
            "Reports sentence-level additions and removals after normalized, "
            "order-independent matching within matched SPL sections. Duplicate "
            "sentence counts are preserved. Similar unmatched sentences may be "
            "paired as revisions and are reported using complete original "
            "sentences. These results do not establish clinical significance "
            "or recommended action."
        ),
    }

def classify_spl_change_relevance(change):
    """Rule-based review triage; never a clinical significance determination."""
    text_parts = [
        change.get("section_title", ""),
        change.get("previous_text", ""),
        change.get("current_text", ""),
        change.get("section_title", ""),
    ]
    for key in ("added_phrases", "removed_phrases", "added_rows", "removed_rows"):
        value = change.get(key, [])
        if isinstance(value, list):
            text_parts.extend(str(x) for x in value)
        elif value:
            text_parts.append(str(value))
    for key in ("changed_row_groups",):
        for group in change.get(key, []) or []:
            text_parts.extend(str(x) for x in group.get("previous_rows", []))
            text_parts.extend(str(x) for x in group.get("current_rows", []))
    text = " ".join(str(x) for x in text_parts).casefold()

    domains = {
        "dose_and_administration": r"\b(dose|dosage|administer|administration|mg/kg|mcg/kg|titration|dose adjustment|reduce the dose|increase the dose)\b",
        "contraindications": r"\b(contraindicat|must not be used|do not use|should not be used)\b",
        "warnings_and_precautions": r"\b(warning|precaution|boxed warning|serious risk|life-threatening)\b",
        "drug_interactions": r"\b(interaction|concomitant|coadministr|co-admin|cyp\d|inhibitor|inducer|substrate|exposure|auc|cmax)\b",
        "monitoring": r"\b(monitor|monitoring|serum level|therapeutic drug|laboratory test|liver function|renal function)\b",
        "adverse_reactions": r"\b(adverse reaction|adverse event|side effect|toxicity|hemorrhage|bleeding|rash|infection)\b",
        "special_populations": r"\b(pregnan|lactation|breastfeed|pediatric|paediatric|geriatric|renal impairment|hepatic impairment)\b",
    }
    matched = [name for name, pattern in domains.items() if re.search(pattern, text)]
    category = str(change.get("category", "")).casefold()
    if category and category not in ("other", "uncategorized", "unknown") and category not in matched:
        matched.append(category)

    if matched:
        level = "priority_clinical_review"
        rationale = "Change text or section context matches one or more clinically important label domains. Human review is required; this is not a clinical conclusion."
    else:
        level = "general_review"
        rationale = "No configured clinical-domain terms were detected. This does not prove the change is editorial or clinically irrelevant."

    return {
        "review_priority": level,
        "potential_domains": matched,
        "automated_clinical_conclusion": False,
        "rationale": rationale,
    }


def _attach_spl_change_relevance(narrative_comparison, structured_comparison):
    narrative_changes = narrative_comparison.get("changes", [])
    for item in narrative_changes:
        item["clinical_relevance"] = classify_spl_change_relevance(item)

    structured = structured_comparison
    table_items = []
    table_items.extend(structured.get("changed_tables", []))
    table_items.extend(structured.get("added_tables", []))
    table_items.extend(structured.get("removed_tables", []))
    for item in table_items:
        if item.get("header_only_change"):
            item["clinical_relevance"] = {
                "review_priority": "general_review",
                "potential_domains": [],
                "automated_clinical_conclusion": False,
                "rationale": (
                    "Only table header wording changed; no body-cell content "
                    "difference was detected. This is a structural/textual "
                    "classification, not proof of clinical irrelevance."
                ),
            }
        else:
            # Classify only changed body cells and the section context, rather
            # than every word in the complete table.
            relevance_input = {
                "section_title": item.get("section_title", ""),
                "category": item.get("category", ""),
                "changed_row_groups": item.get("changed_row_groups", []),
                "added_rows": item.get("added_rows", []),
                "removed_rows": item.get("removed_rows", []),
                "added_phrases": [
                    x.get("current_value", "") for x in item.get("content_changes", [])
                ],
                "removed_phrases": [
                    x.get("previous_value", "") for x in item.get("content_changes", [])
                ],
            }
            item["clinical_relevance"] = classify_spl_change_relevance(relevance_input)

    all_changes = narrative_changes + table_items
    priority_count = sum(
        1 for item in all_changes
        if item.get("clinical_relevance", {}).get("review_priority") == "priority_clinical_review"
    )
    structured["clinical_relevance_summary"] = {
        "total_detected_change_items": len(all_changes),
        "priority_clinical_review_items": priority_count,
        "general_review_items": len(all_changes) - priority_count,
        "automated_clinical_conclusions": 0,
        "scope_note": "Keyword-based triage only. It does not determine whether a change is clinically meaningful, recommend treatment, or replace pharmacist/clinician review.",
    }


def compare_spl_structured_labels(previous_label, current_label):
    """Compare section content and structured tables in two retrieved SPL labels."""
    base = compare_spl_labels(previous_label, current_label)
    if base.get("status") != "success":
        return base

    previous_root, error = _parse_xml(previous_label)
    if error:
        return {"status": "error", "message": "Previous label: " + error}
    current_root, error = _parse_xml(current_label)
    if error:
        return {"status": "error", "message": "Current label: " + error}

    old_tables = _extract_spl_tables(previous_root)
    new_tables = _extract_spl_tables(current_root)

    def group_tables(items):
        grouped = {}
        for item in items:
            key = _normalize_spl_key(item["section_title"])
            grouped.setdefault(key, []).append(item)
        return grouped

    old_groups = group_tables(old_tables)
    new_groups = group_tables(new_tables)
    table_changes = []
    table_added = []
    table_removed = []
    table_unchanged = 0

    for key in sorted(set(old_groups) | set(new_groups)):
        old_items = old_groups.get(key, [])
        new_items = new_groups.get(key, [])
        for index in range(max(len(old_items), len(new_items))):
            old_item = old_items[index] if index < len(old_items) else None
            new_item = new_items[index] if index < len(new_items) else None
            if old_item is None:
                table_added.append(new_item)
            elif new_item is None:
                table_removed.append(old_item)
            elif (
                [
                    [_normalize_spl_cell(cell) for cell in row]
                    for row in old_item["rows"]
                ]
                == [
                    [_normalize_spl_cell(cell) for cell in row]
                    for row in new_item["rows"]
                ]
            ):
                table_unchanged += 1
            else:
                table_changes.append({
                    "section_title": new_item["section_title"],
                    "category": new_item["category"],
                    "table_index_in_section": index + 1,
                    "previous_table_index": old_item.get("table_index"),
                    "current_table_index": new_item.get("table_index"),
                    "previous_rows": old_item["rows"],
                    "current_rows": new_item["rows"],
                    **_compare_spl_table_cells(
    old_item["rows"],
    new_item["rows"],
    old_item.get("row_cell_types"),
    new_item.get("row_cell_types"),
    section_title=new_item["section_title"],
),
                })

    category_changes = {}
    for item in base.get("changed_sections", []):
        category = _classify_spl_content(item.get("title"))
        category_changes.setdefault(category, []).append(item["title"])

    for item in table_changes:
        category_changes.setdefault(item["category"], []).append(item["section_title"])
    for item in table_added:
        category_changes.setdefault(item["category"], []).append(item["section_title"])
    for item in table_removed:
        category_changes.setdefault(item["category"], []).append(item["section_title"])

    base["narrative_comparison"] = _build_spl_narrative_changes(base)
    base["structured_comparison"] = {
        "table_summary": {
            "previous_table_count": len(old_tables),
            "current_table_count": len(new_tables),
            "added_table_count": len(table_added),
            "removed_table_count": len(table_removed),
            "changed_table_count": len(table_changes),
            "unchanged_table_count": table_unchanged,
        },
        "added_tables": table_added,
        "removed_tables": table_removed,
        "changed_tables": table_changes,
        "category_changes": category_changes,
        "scope_note": (
            "Compares extracted SPL section text and XML tables. It does not "
            "determine clinical significance or guarantee coverage of every "
            "structured SPL component. Review source wording before clinical use."
        ),
    }
    _attach_spl_change_relevance(base["narrative_comparison"], base["structured_comparison"])
    return base


def build_compact_spl_change_report(comparison, max_items=20):
    """
    Build a concise, display-safe summary without discarding source evidence.

    The full comparison object remains unchanged; this helper returns only
    summary fields and a bounded sample of clinically reviewable changes.
    """
    if not isinstance(comparison, dict) or comparison.get("status") != "success":
        return {
            "status": "error",
            "message": (comparison or {}).get("message", "Invalid comparison result.")
            if isinstance(comparison, dict) else "Invalid comparison result.",
        }

    narrative = comparison.get("narrative_comparison", {}) or {}
    structured = comparison.get("structured_comparison", {}) or {}
    items = []

    for item in narrative.get("changes", []) or []:
        relevance = item.get("clinical_relevance", {}) or {}
        items.append({
            "source_type": "narrative",
            "section_title": item.get("section_title"),
            "category": item.get("category"),
            "review_priority": relevance.get("review_priority"),
            "potential_domains": relevance.get("potential_domains", []),
            "change_type": item.get("change_type"),
            "added_phrases": (item.get("added_phrases") or [])[:3],
            "removed_phrases": (item.get("removed_phrases") or [])[:3],
        })

    for item in structured.get("changed_tables", []) or []:
        relevance = item.get("clinical_relevance", {}) or {}
        cell_changes = item.get("cell_changes", []) or []
        # Keep only a small, useful sample; omit unchanged numeric tokens.
        sample = []
        for cell in cell_changes:
            if cell.get("is_header") and item.get("header_only_change"):
                continue
            sample.append({
                "change_type": cell.get("change_type"),
                "row_index": cell.get("row_index"),
                "column_index": cell.get("column_index"),
                "previous_value": cell.get("previous_value"),
                "current_value": cell.get("current_value"),
                "numeric_values_changed": cell.get("numeric_values_changed", False),
                "is_header": cell.get("is_header", False),
            })
        items.append({
            "source_type": "table",
            "section_title": item.get("section_title"),
            "table_index_in_section": item.get("table_index_in_section"),
            "table_change_type": item.get("table_change_type"),
            "header_only_change": item.get("header_only_change", False),
            "review_priority": relevance.get("review_priority"),
            "potential_domains": relevance.get("potential_domains", []),
            "cell_change_count": len(cell_changes),
            "cell_changes": sample[:3],
        })

    priority_items = [
        item for item in items
        if item.get("review_priority") == "priority_clinical_review"
    ]
    return {
        "status": "success",
        "previous_metadata": comparison.get("previous_metadata"),
        "current_metadata": comparison.get("current_metadata"),
        "narrative_summary": narrative.get("summary", {}),
        "table_summary": structured.get("table_summary", {}),
        "clinical_review_summary": structured.get("clinical_relevance_summary", {}),
        "priority_change_count": len(priority_items),
        "change_item_count": len(items),
        "priority_changes": priority_items[:max(0, int(max_items))],
        "scope_note": (
            "Compact triage view only. Consult the full comparison evidence and "
            "original SPL labels before interpreting any change clinically."
        ),
    }


def compare_dailymed_structured_versions(set_id, previous_version, current_version=None):
    """Download two DailyMed SPL versions and compare sections plus XML tables."""
    history_result = get_spl_version_history(set_id)
    if history_result.get("status") != "success":
        return {"status": "error", "stage": "version_history", "message": history_result.get("message")}
    history = history_result.get("data", [])
    versions = [str(item.get("spl_version")) for item in history if isinstance(item, dict) and item.get("spl_version") is not None]
    if current_version is None:
        current_version = versions[0] if versions else None
    if str(previous_version) not in versions or str(current_version) not in versions:
        return {"status": "error", "stage": "version_selection", "available_versions": versions, "message": "Requested version is not present in DailyMed history."}

    old_label = get_spl_version_by_setid(set_id, previous_version)
    if old_label.get("status") != "success":
        return {"status": "error", "stage": "previous_version_download", "message": old_label.get("message")}
    new_label = get_spl_by_setid(set_id) if str(current_version) == versions[0] else get_spl_version_by_setid(set_id, current_version)
    if new_label.get("status") != "success":
        return {"status": "error", "stage": "current_version_download", "message": new_label.get("message")}

    result = compare_spl_structured_labels(old_label, new_label)
    if result.get("status") == "success":
        result["version_history"] = history
        result["requested_previous_version"] = str(previous_version)
        result["requested_current_version"] = str(current_version)
    return result


__all__ = [
    "search_spls_by_generic_name",
    "get_spl_by_setid",
    "extract_spl_sections",
    "extract_spl_product_metadata",
]