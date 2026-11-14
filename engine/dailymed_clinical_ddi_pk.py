import re
import xml.etree.ElementTree as ET

from engine.adme_evidence import ADMEEvidence


SOURCE = "DailyMed"
SOURCE_PRIORITY = 2
EVIDENCE_TYPE = "regulatory_label"


def _local_name(tag):
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1].lower()


def _clean_text(value):
    if value is None:
        return ""
    return " ".join(str(value).split())


def _element_text(element):
    return _clean_text("".join(element.itertext()))


def _text_excluding_footnotes(element):
    """Extract cell text while excluding footnote contents."""
    parts = []

    if element.text:
        parts.append(element.text)

    for child in element:
        if _local_name(child.tag) != "footnote":
            parts.append(_text_excluding_footnotes(child))

        if child.tail:
            parts.append(child.tail)

    return _clean_text(" ".join(parts))


def _get_cells(row):
    """Return direct table cells, excluding nested table cells."""
    return [
        child
        for child in row
        if _local_name(child.tag) in ("td", "th")
    ]


def _extract_analyte_scope(table):
    """
    Determine analyte scope from explicit table-caption evidence.

    Returns:
        combined_unbound_abrocitinib_active_metabolites
        parent_drug
        unknown

    Does not infer analyte composition from drug identity alone.
    """
    captions = [
        _element_text(element)
        for element in table.iter()
        if _local_name(element.tag) == "caption"
    ]

    caption = " ".join(captions).casefold()
    caption = _clean_text(caption)

    has_combined_exposure = "combined exposure" in caption
    has_abrocitinib = "abrocitinib" in caption
    has_m1 = re.search(r"\bm1\b", caption) is not None
    has_m2 = re.search(r"\bm2\b", caption) is not None
    has_active_metabolites = "active metabolite" in caption

    if (
        has_combined_exposure
        and has_abrocitinib
        and has_m1
        and has_m2
        and has_active_metabolites
    ):
        return "combined_unbound_abrocitinib_active_metabolites"

    explicit_parent_only = (
        "parent drug only" in caption
        or "parent compound only" in caption
        or "parent drug alone" in caption
        or "parent compound alone" in caption
    )

    if explicit_parent_only:
        return "parent_drug"

    return "unknown"


def _parse_ratio(value):
    """Parse a point estimate and its confidence interval."""
    if not isinstance(value, str):
        return None

    match = re.fullmatch(
        r"\s*(\d+(?:\.\d+)?)\s*"
        r"\(\s*(\d+(?:\.\d+)?)\s*"
        r"[-\u2010-\u2015\u2212]\s*"
        r"(\d+(?:\.\d+)?)\s*\)\s*",
        value,
    )

    if not match:
        return None

    estimate = float(match.group(1))
    lower = float(match.group(2))
    upper = float(match.group(3))

    if lower > upper:
        return None

    if not lower <= estimate <= upper:
        return None

    return {
        "value": estimate,
        "confidence_interval": {
            "lower": lower,
            "upper": upper,
            "confidence_level": 90,
        },
    }


def _classify_ratio_direction(value):
    """Classify measured exposure ratio direction by point estimate."""
    if value > 1:
        return "increased"

    if value < 1:
        return "decreased"

    return "unchanged"


def _contains_exact_drug_name(text, drug_name):
    """Match a drug name as a complete normalized token sequence."""
    if not isinstance(text, str) or not isinstance(drug_name, str):
        return False
    parts = re.findall(r"[a-z0-9]+", drug_name.casefold())
    if not parts:
        return False
    pattern = r"(?<![a-z0-9-])" + r"[^a-z0-9]+".join(
        re.escape(part) for part in parts
    ) + r"(?![a-z0-9-])"
    return re.search(pattern, text.casefold()) is not None


def _find_clinical_ddi_table(root, perpetrator_drug):
    """
    Find a table containing the expected Cmax,u/AUCinf,u
    interaction structure and requested perpetrator drug.
    """
    target = perpetrator_drug.casefold()

    for table in root.iter():
        if _local_name(table.tag) != "table":
            continue

        rows = [
            element
            for element in table.iter()
            if _local_name(element.tag) == "tr"
        ]

        if len(rows) < 3:
            continue

        first_cells = _get_cells(rows[0])
        second_cells = _get_cells(rows[1])

        if len(first_cells) < 4 or len(second_cells) < 2:
            continue

        first_headers = [
            _element_text(cell).casefold()
            for cell in first_cells
        ]

        second_headers = [
            _element_text(cell).casefold()
            for cell in second_cells
        ]

        has_drug_header = (
            "concomitant drugs" in first_headers[0]
        )

        has_ratio_header = any(
            "ratio" in header
            for header in first_headers
        )

        has_cmax = "cmax,u" in second_headers[0]
        has_auc = "aucinf,u" in second_headers[1]

        if not (
            has_drug_header
            and has_ratio_header
            and has_cmax
            and has_auc
        ):
            continue

        for row in rows[2:]:
            cells = _get_cells(row)

            if len(cells) != 5:
                continue

            drug_text = _element_text(cells[0])

            if not _contains_exact_drug_name(drug_text, target):
                continue

            return {
                "table": table,
                "row": row,
                "cells": cells,
                "headers": [
                    "concomitant_drug",
                    "concomitant_drug_dosage",
                    "affected_drug_dose",
                    "cmax,u",
                    "aucinf,u",
                ],
            }

    return None


def _make_evidence(
    value,
    perpetrator_drug,
    affected_drug,
    endpoint,
    analyte_scope,
    original_statement,
    setid=None,
    confidence_interval=None,
    outcome_measure=None,
    concomitant_drug=None,
    concomitant_drug_dosage=None,
    affected_drug_dose=None,
    source_url=None,
):
    """Construct one independent DailyMed clinical PK record."""
    evidence = {
        "source": SOURCE,
        "source_section": "Drug Interactions",
        "perpetrator_drug": perpetrator_drug,
        "affected_drug": affected_drug,
        "interaction_category": "pharmacokinetic",
        "endpoint": endpoint,
        "analyte_scope": analyte_scope,
        "outcome_value": value,
        "outcome_unit": "fold",
        "direction": _classify_ratio_direction(value),
        "original_statement": original_statement,
    }

    if setid:
        evidence["setid"] = setid
    if source_url:
        evidence["source_url"] = source_url
    if concomitant_drug:
        evidence["concomitant_drug"] = concomitant_drug
    if concomitant_drug_dosage:
        evidence["concomitant_drug_dosage"] = concomitant_drug_dosage
    if affected_drug_dose:
        evidence["affected_drug_dose"] = affected_drug_dose

    if confidence_interval is not None:
        evidence["confidence_interval"] = confidence_interval

    if outcome_measure is not None:
        evidence["outcome_measure"] = outcome_measure

    return ADMEEvidence(
        value=value,
        unit="fold",
        source=SOURCE,
        source_priority=SOURCE_PRIORITY,
        evidence_type=EVIDENCE_TYPE,
        evidence=evidence,
    )


def extract_dailymed_clinical_pk_evidence(
    raw_xml,
    perpetrator_drug,
    affected_drug,
    setid=None,
    source_url=None,
):
    """
    Extract explicit clinical PK findings from a DailyMed SPL.

    Supported findings:
        - Cmax,u ratio
        - AUCinf,u ratio
        - Explicit systemic-exposure fold-change footnote

    Analyte scope for table endpoints is determined from
    explicit table-caption evidence.

    Missing analyte composition is represented as unknown.
    No missing values or endpoints are inferred.
    """
    if not isinstance(raw_xml, str) or not raw_xml.strip():
        return {
            "status": "error",
            "reason": "raw_xml must be a non-empty string.",
            "individual_interactions": [],
        }

    if not perpetrator_drug or not affected_drug:
        return {
            "status": "error",
            "reason": "Both drug identities are required.",
            "individual_interactions": [],
        }

    try:
        root = ET.fromstring(raw_xml)

    except ET.ParseError as error:
        return {
            "status": "xml_parse_error",
            "reason": str(error),
            "individual_interactions": [],
        }

    matched = _find_clinical_ddi_table(
        root,
        perpetrator_drug,
    )

    if matched is None:
        return {
            "status": "no_matching_evidence",
            "source": SOURCE,
            "evidence_count": 0,
            "individual_interactions": [],
        }

    cells = matched["cells"]
    concomitant_drug_text = _element_text(cells[0])
    concomitant_drug_dosage = _element_text(cells[1])
    affected_drug_dose = _element_text(cells[2])

    analyte_scope = _extract_analyte_scope(
        matched["table"],
    )

    cmax_text = _text_excluding_footnotes(cells[3])
    auc_text = _text_excluding_footnotes(cells[4])

    cmax = _parse_ratio(cmax_text)
    auc = _parse_ratio(auc_text)

    evidence_records = []

    # CMAX,U
    if cmax is not None:
        evidence_records.append(
            _make_evidence(
                value=cmax["value"],
                perpetrator_drug=perpetrator_drug,
                affected_drug=affected_drug,
                endpoint="cmax,u",
                analyte_scope=analyte_scope,
                original_statement=f"Cmax,u ratio: {cmax_text}",
                setid=setid,
                source_url=source_url,
                confidence_interval=cmax["confidence_interval"],
                outcome_measure="Cmax,u",
                concomitant_drug=concomitant_drug_text,
                concomitant_drug_dosage=concomitant_drug_dosage,
                affected_drug_dose=affected_drug_dose,
            )
        )

    # AUCINF,U
    if auc is not None:
        evidence_records.append(
            _make_evidence(
                value=auc["value"],
                perpetrator_drug=perpetrator_drug,
                affected_drug=affected_drug,
                endpoint="aucinf,u",
                analyte_scope=analyte_scope,
                original_statement=f"AUCinf,u ratio: {auc_text}",
                setid=setid,
                source_url=source_url,
                confidence_interval=auc["confidence_interval"],
                outcome_measure="AUCinf,u",
                concomitant_drug=concomitant_drug_text,
                concomitant_drug_dosage=concomitant_drug_dosage,
                affected_drug_dose=affected_drug_dose,
            )
        )

    # SYSTEMIC EXPOSURE FOOTNOTE
    footnote_statements = []

    for element in cells[4].iter():
        if _local_name(element.tag) != "footnote":
            continue

        statement = _element_text(element)

        if (
            "systemic exposure" in statement.casefold()
            and perpetrator_drug.casefold() in statement.casefold()
        ):
            footnote_statements.append(statement)

    for statement in footnote_statements:
        match = re.search(
            r"systemic\s+exposure\s+of\s+"
            + re.escape(affected_drug)
            + r"\s+was\s+approximately\s+"
            r"(?P<value>\d+(?:\.\d+)?)-fold\s+higher",
            statement,
            flags=re.IGNORECASE,
        )

        if not match:
            continue

        value = float(match.group("value"))

        evidence_records.append(
            _make_evidence(
                value=value,
                perpetrator_drug=perpetrator_drug,
                affected_drug=affected_drug,
                endpoint="systemic_exposure",
                analyte_scope="parent_drug",
                original_statement=statement,
                setid=setid,
                source_url=source_url,
                outcome_measure="systemic_exposure",
                concomitant_drug=concomitant_drug_text,
                concomitant_drug_dosage=concomitant_drug_dosage,
                affected_drug_dose=affected_drug_dose,
            )
        )

    return {
        "status": (
            "success"
            if evidence_records
            else "no_matching_evidence"
        ),
        "source": SOURCE,
        "perpetrator_drug": perpetrator_drug,
        "affected_drug": affected_drug,
        "evidence_count": len(evidence_records),
        "individual_interactions": evidence_records,
    }


def _parse_reciprocal_ratio_cell(value):
    """
    Parse one or more ratios with comma-separated confidence intervals.

    Supports:
        0.93 (0.84, 1.04)
        EE: 1.07 (0.99, 1.15) LN: 0.86 (0.75, 0.97)

    Unrecognized or invalid measurements are not inferred.
    """
    if not isinstance(value, str):
        return []

    pattern = re.compile(
        r"(?:(?P<analyte>EE|LN)\s*:\s*)?"
        r"(?P<value>\d+(?:\.\d+)?)\s*"
        r"\(\s*(?P<lower>\d+(?:\.\d+)?)\s*,\s*"
        r"(?P<upper>\d+(?:\.\d+)?)\s*\)",
        flags=re.IGNORECASE,
    )

    results = []

    for match in pattern.finditer(value):
        estimate = float(match.group("value"))
        lower = float(match.group("lower"))
        upper = float(match.group("upper"))

        if lower > upper:
            continue

        if not lower <= estimate <= upper:
            continue

        results.append({
            "analyte": (
                match.group("analyte").upper()
                if match.group("analyte")
                else None
            ),
            "value": estimate,
            "confidence_interval": {
                "lower": lower,
                "upper": upper,
                "confidence_level": 90,
            },
            "raw_text": match.group(0).strip(),
        })

    return results


def _find_reciprocal_pk_table(root):
    """
    Identify the abrocitinib-to-concomitant-drug PK table.

    Requires explicit table-header evidence. Does not select a
    table merely because it contains familiar drug names.
    """
    for table in root.iter():
        if _local_name(table.tag) != "table":
            continue

        rows = [
            element
            for element in table.iter()
            if _local_name(element.tag) == "tr"
        ]

        if len(rows) < 3:
            continue

        header_cells = _get_cells(rows[0])
        endpoint_cells = _get_cells(rows[1])

        if len(header_cells) != 3 or len(endpoint_cells) != 2:
            continue

        header_text = [
            _text_excluding_footnotes(cell).casefold()
            for cell in header_cells
        ]

        endpoint_text = [
            _text_excluding_footnotes(cell)
            .casefold()
            .replace(" ", "")
            for cell in endpoint_cells
        ]

        valid_header = (
            "concomitant drugs" in header_text[0]
            and "dosage regimen of abrocitinib" in header_text[1]
            and "ratio" in header_text[2]
        )

        valid_endpoints = (
            "cmax" in endpoint_text[0]
            and "auc" in endpoint_text[1]
        )

        if valid_header and valid_endpoints:
            return {
                "table": table,
                "rows": rows,
                "heading": [
                    _text_excluding_footnotes(cell)
                    for cell in header_cells
                ],
            }

    return None


def extract_dailymed_reciprocal_pk_evidence(
    raw_xml,
    setid=None,
    spl_version=None,
):
    """
    Extract abrocitinib effects on concomitant-drug exposure.

    Direction:
        perpetrator = abrocitinib
        affected drug = concomitant drug

    Supported endpoints:
        Cmax
        AUCinf

    Multiple explicitly labelled analytes, such as EE and LN,
    are represented as separate evidence records.
    """
    if not isinstance(raw_xml, str) or not raw_xml.strip():
        return {
            "status": "error",
            "reason": "raw_xml must be a non-empty string.",
            "evidence_count": 0,
            "individual_interactions": [],
        }

    try:
        root = ET.fromstring(raw_xml)

    except ET.ParseError as error:
        return {
            "status": "xml_parse_error",
            "reason": str(error),
            "evidence_count": 0,
            "individual_interactions": [],
        }

    matched = _find_reciprocal_pk_table(root)

    if matched is None:
        return {
            "status": "no_matching_evidence",
            "source": SOURCE,
            "evidence_count": 0,
            "individual_interactions": [],
        }

    records = []

    for row_index, row_element in enumerate(
        matched["rows"][2:],
        start=2,
    ):
        cells = _get_cells(row_element)

        if len(cells) != 4:
            continue

        descriptor = _text_excluding_footnotes(cells[0])
        regimen = _text_excluding_footnotes(cells[1])
        cmax_text = _text_excluding_footnotes(cells[2])
        auc_text = _text_excluding_footnotes(cells[3])

        if not descriptor:
            continue

        if ":" in descriptor:
            interaction_category, affected_drug = (
                part.strip()
                for part in descriptor.split(":", 1)
            )
        else:
            interaction_category = None
            affected_drug = descriptor

        endpoints = (
            ("cmax", "Cmax", cmax_text),
            ("aucinf", "AUCinf", auc_text),
        )

        for endpoint, measure, cell_text in endpoints:
            measurements = _parse_reciprocal_ratio_cell(
                cell_text,
            )

            for measurement in measurements:
                record_affected_drug = {
                    "EE": "Ethinyl estradiol",
                    "LN": "Levonorgestrel",
                }.get(
                    measurement["analyte"],
                    affected_drug,
                )

                evidence = _make_evidence(
                    value=measurement["value"],
                    perpetrator_drug="abrocitinib",
                    affected_drug=record_affected_drug,
                    endpoint=endpoint,
                    analyte_scope="concomitant_drug",
                    original_statement=(
                        f"{measure} ratio for "
                        f"{record_affected_drug}: "
                        f"{measurement['raw_text']}"
                    ),
                    setid=setid,
                    confidence_interval=(
                        measurement["confidence_interval"]
                    ),
                    outcome_measure=measure,
                )

                evidence.evidence["source_section"] = (
                    "12.3 Pharmacokinetics"
                )
                evidence.evidence["spl_version"] = spl_version
                evidence.evidence["concomitant_drug_category"] = (
                    interaction_category
                )
                evidence.evidence["concomitant_drug_regimen"] = (
                    regimen
                )
                evidence.evidence["analyte"] = (
                    measurement["analyte"]
                )
                evidence.evidence["source_row_index"] = row_index
                evidence.evidence["source_table_heading"] = (
                    matched["heading"]
                )
                evidence.evidence["source_drug_descriptor"] = (
                    descriptor
                )
                evidence.evidence["source_cell"] = cell_text

                records.append(evidence)

    return {
        "status": (
            "success"
            if records
            else "no_matching_evidence"
        ),
        "source": SOURCE,
        "perpetrator_drug": "abrocitinib",
        "evidence_count": len(records),
        "individual_interactions": records,
    }


__all__ = [
    "SOURCE",
    "SOURCE_PRIORITY",
    "EVIDENCE_TYPE",
    "extract_dailymed_clinical_pk_evidence",
    "extract_dailymed_reciprocal_pk_evidence",
]
