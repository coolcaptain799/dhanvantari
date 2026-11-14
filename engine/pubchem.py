
import json
import re
from copy import deepcopy


def load_pubchem_adme_json(path):
    """Load a PubChem PUG-View JSON file."""
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def _unwrap_pubchem_record(data):
    """
    Return the actual PubChem Record.

    Supports:
        1. Raw Record
        2. {"Record": {...}}
        3. {"record": {...}}
    """
    if not isinstance(data, dict):
        return None

    for key in ("Record", "record"):
        candidate = data.get(key)
        if isinstance(candidate, dict):
            return candidate

    return data


def _build_reference_lookup(record):
    """
    Build a lookup from PubChem ReferenceNumber to
    its complete reference metadata.
    """
    lookup = {}

    if not isinstance(record, dict):
        return lookup

    references = record.get("Reference", [])

    if not isinstance(references, list):
        return lookup

    for reference in references:
        if not isinstance(reference, dict):
            continue

        number = reference.get("ReferenceNumber")

        if number is None:
            continue

        lookup[str(number)] = deepcopy(reference)

    return lookup


def _resolve_information_references(information, reference_lookup):
    """
    Preserve inline citations and resolve ReferenceNumber
    against the PubChem Record.Reference collection.
    """
    if not isinstance(information, dict):
        return None, [], []

    raw_references = information.get("Reference")

    if isinstance(raw_references, list):
        inline_references = deepcopy(raw_references)
    elif raw_references is not None:
        inline_references = [deepcopy(raw_references)]
    else:
        inline_references = []

    raw_numbers = information.get("ReferenceNumber")

    if isinstance(raw_numbers, (list, tuple)):
        reference_numbers = list(raw_numbers)
    elif raw_numbers is not None:
        reference_numbers = [raw_numbers]
    else:
        reference_numbers = []

    resolved_records = []

    for number in reference_numbers:
        resolved = reference_lookup.get(str(number))

        if resolved is not None:
            resolved_records.append(deepcopy(resolved))

    # Preserve both the original inline citations and
    # the resolved PubChem reference records.
    combined_references = []

    for reference in inline_references + resolved_records:
        if reference not in combined_references:
            combined_references.append(reference)

    return (
        combined_references or None,
        resolved_records,
        reference_numbers,
    )


def get_adme_section(data):
    """
    Locate:
        Pharmacology and Biochemistry
            Absorption, Distribution and Excretion
    """
    record = _unwrap_pubchem_record(data)

    if not isinstance(record, dict):
        return None

    sections = record.get("Section", [])

    if not isinstance(sections, list):
        return None

    for section in sections:
        if not isinstance(section, dict):
            continue

        if section.get("TOCHeading") != "Pharmacology and Biochemistry":
            continue

        subsections = section.get("Section", [])

        if not isinstance(subsections, list):
            continue

        for subsection in subsections:
            if not isinstance(subsection, dict):
                continue

            if (
                subsection.get("TOCHeading")
                == "Absorption, Distribution and Excretion"
            ):
                return subsection

    return None


def get_biological_half_life_section(data):
    """
    Locate:
        Pharmacology and Biochemistry
            Biological Half-Life
    """
    record = _unwrap_pubchem_record(data)

    if not isinstance(record, dict):
        return None

    sections = record.get("Section", [])

    if not isinstance(sections, list):
        return None

    for section in sections:
        if not isinstance(section, dict):
            continue

        if section.get("TOCHeading") != "Pharmacology and Biochemistry":
            continue

        subsections = section.get("Section", [])

        if not isinstance(subsections, list):
            continue

        for subsection in subsections:
            if not isinstance(subsection, dict):
                continue

            if subsection.get("TOCHeading") == "Biological Half-Life":
                return subsection

    return None


def _extract_text(information):
    """Extract plain text from PubChem StringWithMarkup."""
    if not isinstance(information, dict):
        return ""

    value = information.get("Value", {})

    if not isinstance(value, dict):
        return ""

    parts = value.get("StringWithMarkup", [])

    if not isinstance(parts, list):
        return ""

    texts = []

    for item in parts:
        if not isinstance(item, dict):
            continue

        text = item.get("String")

        if isinstance(text, str) and text.strip():
            texts.append(text.strip())

    return " ".join(texts).strip()


def _build_information_item(information, reference_lookup=None):
    """
    Convert a PubChem Information object into a normalized
    representation while preserving its reference lineage.
    """
    if not isinstance(information, dict):
        return None

    name = information.get("Name")
    text = _extract_text(information)

    if not text:
        return None

    if not isinstance(reference_lookup, dict):
        reference_lookup = {}

    references, reference_records, reference_numbers = (
        _resolve_information_references(
            information,
            reference_lookup,
        )
    )

    return {
        "name": name,
        "text": text,
        "references": references,
        "reference_records": reference_records,
        "reference_numbers": reference_numbers,
    }


def _append_information(result, key, item):
    """Append without overwriting previously extracted information."""
    if item is None:
        return

    if key not in result:
        result[key] = []

    result[key].append(item)


def _extract_half_life_from_text(text, source_item=None):
    """
    Extract an explicit half-life statement.

    When derived from another information block, retain
    that block's provenance.
    """
    if not isinstance(text, str) or not text.strip():
        return None

    pattern = re.compile(
        r"[^.!?]*\bhalf[-\s]?life\b[^.!?]*[.!?]?",
        re.IGNORECASE,
    )

    match = pattern.search(text)

    if not match:
        return None

    value = match.group(0).strip()

    if not value:
        return None

    item = {
        "name": "Biological Half-Life",
        "text": value,
        "references": None,
        "reference_records": [],
        "reference_numbers": [],
    }

    if isinstance(source_item, dict):
        for key in (
            "references",
            "reference_records",
            "reference_numbers",
        ):
            if key in source_item:
                item[key] = deepcopy(source_item[key])

    return item


def _process_information_list(
    result,
    information_list,
    reference_lookup=None,
):
    """
    Process PubChem Information blocks from ADME sections.
    """
    if not isinstance(information_list, list):
        return

    for information in information_list:
        item = _build_information_item(
            information,
            reference_lookup,
        )

        if item is None:
            continue

        name = item.get("name")

        if name == "Absorption":
            _append_information(result, "absorption", item)

        elif name == "Route of Elimination":
            _append_information(
                result,
                "route_of_elimination",
                item,
            )

        elif name == "Volume of Distribution":
            _append_information(
                result,
                "volume_of_distribution",
                item,
            )

        elif name == "Clearance":
            _append_information(result, "clearance", item)

        elif name in ("Biological Half-Life", "Half-Life"):
            _append_information(result, "half_life", item)

        else:
            result["supporting_information"].append(item)

        # Retain the original provenance if a half-life
        # statement is extracted from another information block.
        if name not in ("Biological Half-Life", "Half-Life"):
            half_life_item = _extract_half_life_from_text(
                item.get("text", ""),
                item,
            )

            if half_life_item is not None:
                _append_information(
                    result,
                    "half_life",
                    half_life_item,
                )


def _process_biological_half_life_section(
    result,
    section,
    reference_lookup=None,
):
    """
    Process the dedicated Biological Half-Life section.
    Preserve separate information blocks and their references.
    """
    if not isinstance(section, dict):
        return

    information_list = section.get("Information", [])

    if not isinstance(information_list, list):
        return

    for information in information_list:
        item = _build_information_item(
            information,
            reference_lookup,
        )

        if item is None:
            continue

        item["name"] = "Biological Half-Life"

        _append_information(
            result,
            "half_life",
            item,
        )


def extract_pubchem_adme(data):
    """
    Extract PubChem ADME information.

    Extraction only:
        - Does not interpret pharmacokinetics.
        - Does not choose the best scientific statement.
        - Does not assign source priority.
        - Does not merge unrelated information blocks.
        - Preserves original reference lineage.

    Returns the established six-category structure.
    """
    record = _unwrap_pubchem_record(data)

    result = {
        "absorption": [],
        "route_of_elimination": [],
        "volume_of_distribution": [],
        "clearance": [],
        "half_life": [],
        "supporting_information": [],
    }

    if not isinstance(record, dict):
        return result

    reference_lookup = _build_reference_lookup(record)

    section = get_adme_section(record)

    if section is not None:
        information_list = section.get("Information", [])

        _process_information_list(
            result,
            information_list,
            reference_lookup,
        )

        nested_sections = section.get("Section", [])

        if isinstance(nested_sections, list):
            for subsection in nested_sections:
                if not isinstance(subsection, dict):
                    continue

                nested_information = subsection.get(
                    "Information",
                    [],
                )

                _process_information_list(
                    result,
                    nested_information,
                    reference_lookup,
                )

    half_life_section = get_biological_half_life_section(record)

    _process_biological_half_life_section(
        result,
        half_life_section,
        reference_lookup,
    )

    return result

def extract_pubchem_physicochemical_annotations(data):
    """
    Extract PubChem physicochemical annotation blocks without
    interpreting or numerically normalizing their contents.

    Currently targets sections explicitly headed with pKa or
    dissociation-constant terminology. Each source Information
    block is retained separately with its section path and
    original PubChem reference lineage.

    This function is intentionally separate from extract_pubchem_adme().
    """
    record = _unwrap_pubchem_record(data)
    result = {
        "dissociation_constants": [],
        "physical_property_annotations": [],
    }

    if not isinstance(record, dict):
        return result

    reference_lookup = _build_reference_lookup(record)

    heading_pattern = re.compile(
        r"\b(?:p\s*K\s*a|dissociation\s+constants?|"
        r"acid\s+dissociation\s+constants?|"
        r"ionization\s+constants?)\b",
        re.IGNORECASE,
    )
    physical_property_patterns = {
        "solubility": re.compile(r"\bsolubilit(?:y|ies)\b", re.I),
        "melting_point": re.compile(r"\bmelting\s+points?\b", re.I),
        "boiling_point": re.compile(r"\bboiling\s+points?\b", re.I),
        "density": re.compile(r"\b(?:density|specific\s+gravity)\b", re.I),
        "vapor_pressure": re.compile(r"\b(?:vapor|vapour)\s+pressure\b", re.I),
        "thermodynamic": re.compile(
            r"\b(?:enthalpy|entropy|gibbs\s+free\s+energy|"
            r"heat\s+capacity|thermodynamic)\b", re.I
        ),
    }

    def walk_sections(sections, parent_path=()):
        if not isinstance(sections, list):
            return

        for section in sections:
            if not isinstance(section, dict):
                continue

            heading = section.get("TOCHeading")
            if not isinstance(heading, str):
                heading = ""

            current_path = parent_path + ((heading,) if heading else ())
            matching_section = bool(heading_pattern.search(heading))
            physical_categories = [
                category for category, pattern in physical_property_patterns.items()
                if pattern.search(heading)
            ]

            information_list = section.get("Information", [])
            if isinstance(information_list, list):
                for information in information_list:
                    item = _build_information_item(
                        information,
                        reference_lookup,
                    )
                    if item is None:
                        continue
                    item["section_path"] = list(current_path)
                    item["source_section_heading"] = heading
                    if matching_section:
                        result["dissociation_constants"].append(dict(item))
                    for category in physical_categories:
                        physical_item = dict(item)
                        physical_item["property_category"] = category
                        result["physical_property_annotations"].append(
                            physical_item
                        )

            walk_sections(section.get("Section", []), current_path)

    walk_sections(record.get("Section", []))
    return result

def extract_pubchem_toxicology_annotations(data):
    """Extract toxicology-related PubChem PUG-View annotations.

    Evidence-preserving extraction only: no hazard classification, clinical
    risk inference, dose threshold inference, or safety conclusion is made.
    Original text, section path and PubChem references are retained.
    """
    record = _unwrap_pubchem_record(data)
    result = {
        "status": "not_assessed",
        "source": "PubChem PUG-View",
        "annotations": [],
        "annotation_count": 0,
        "coverage_by_domain": {},
    }
    if not isinstance(record, dict):
        result["status"] = "invalid_source_payload"
        return result

    reference_lookup = _build_reference_lookup(record)
    patterns = {
        "general_toxicity": re.compile(r"\btoxicit(?:y|ies)|toxicolog(?:y|ical)\b", re.I),
        "acute_toxicity": re.compile(r"\bacute\s+(?:oral|dermal|inhalation)?\s*toxicit(?:y|ies)\b", re.I),
        "carcinogenicity": re.compile(r"\bcarcinogen(?:icity|ic)?\b", re.I),
        "genotoxicity": re.compile(r"\b(?:geno|muta)toxicit(?:y|ies)|mutagen(?:icity|ic)\b", re.I),
        "reproductive_developmental_toxicity": re.compile(
            r"\b(?:reproductive|developmental|teratogenic)\s+toxicit(?:y|ies)|embryo(?:nic)?\s+fet(?:al|otoxicity)\b", re.I
        ),
        "organ_toxicity": re.compile(r"\b(?:hepato|nephro|cardio|neuro)toxicit(?:y|ies)\b", re.I),
    }

    def walk(sections, parent_path=()):
        if not isinstance(sections, list):
            return
        for section in sections:
            if not isinstance(section, dict):
                continue
            heading = section.get("TOCHeading")
            heading = heading.strip() if isinstance(heading, str) else ""
            path = parent_path + ((heading,) if heading else ())
            heading_domains = [name for name, pattern in patterns.items() if pattern.search(heading)]
            information_list = section.get("Information", [])
            if isinstance(information_list, list):
                for information in information_list:
                    item = _build_information_item(information, reference_lookup)
                    if item is None:
                        continue
                    text = item.get("text", "")
                    domains = list(heading_domains)
                    for name, pattern in patterns.items():
                        if pattern.search(text) and name not in domains:
                            domains.append(name)
                    if not domains:
                        continue
                    result["annotations"].append({
                        "domain": domains,
                        "text": text,
                        "source": "PubChem PUG-View",
                        "evidence_type": "unknown",
                        "section_path": list(path),
                        "references": item.get("references"),
                        "reference_records": item.get("reference_records", []),
                        "reference_numbers": item.get("reference_numbers", []),
                        "interpretation_status": "source_text_only",
                    })
                    for name in domains:
                        result["coverage_by_domain"][name] = result["coverage_by_domain"].get(name, 0) + 1
            walk(section.get("Section", []), path)

    walk(record.get("Section", []))
    result["annotation_count"] = len(result["annotations"])
    result["status"] = "available" if result["annotations"] else "no_matching_annotations"
    return result
