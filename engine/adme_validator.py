from engine.adme_schema import ADME_SCHEMA


def _get_all_fields():
    fields = []

    for section, section_fields in ADME_SCHEMA.items():
        for field in section_fields:
            fields.append(f"{section}.{field}")

    return fields


def validate_field(field_name, field_data):
    """
    Validate one field from the final ADME structure.
    """

    issues = []
    warnings = []

    if field_data is None:
        issues.append("Missing field data")

        return {
            "field": field_name,
            "valid": False,
            "issues": issues,
            "warnings": warnings,
        }

    primary = field_data.get("primary")
    supporting = field_data.get("supporting", [])
    correlation_status = field_data.get("correlation_status")

    # Primary evidence
    if primary is None:
        warnings.append("No primary value available")

    else:
        if not isinstance(primary, dict):
            issues.append("Primary evidence is not a dictionary")

        else:
            value = primary.get("value")
            source = primary.get("source")
            evidence_type = primary.get("evidence_type")

            if value is None:
                warnings.append(
                    "Primary evidence contains no value"
                )

            if value is not None and not source:
                issues.append(
                    "Primary value exists without source"
                )

            if value is not None and not evidence_type:
                warnings.append(
                    "Primary value exists without evidence type"
                )

    # Supporting evidence
    if not isinstance(supporting, list):
        issues.append(
            "Supporting evidence is not a list"
        )

    else:
        for index, evidence in enumerate(supporting):

            if not isinstance(evidence, dict):
                issues.append(
                    f"Supporting evidence {index} "
                    "is not a dictionary"
                )
                continue

            if evidence.get("value") is None:
                warnings.append(
                    f"Supporting evidence {index} "
                    "contains no value"
                )

            if (
                evidence.get("value") is not None
                and not evidence.get("source")
            ):
                issues.append(
                    f"Supporting evidence {index} "
                    "has value without source"
                )

    # Correlation status
    allowed_statuses = {
        "no_evidence",
        "single_source",
        "agreement",
        "overlap",
        "difference",
        "incomparable",
        "mixed",
        "qualitative_agreement",
        "qualitative_difference",
        "qualitative_context_difference",
        "unit_context_incompatible",
    }

    if correlation_status is None:
        warnings.append(
            "No correlation status available"
        )

    elif correlation_status not in allowed_statuses:
        warnings.append(
            f"Unknown correlation status: "
            f"{correlation_status}"
        )

    # Correlation warnings
    if correlation_status == "difference":
        warnings.append(
            "Source values differ"
        )

    elif correlation_status == "mixed":
        warnings.append(
            "Sources show mixed agreement"
        )

    elif correlation_status == "unit_context_incompatible":
        warnings.append(
            "Sources cannot be directly compared "
            "because units or context are incompatible"
        )

    elif correlation_status == "qualitative_difference":
        warnings.append(
            "Qualitative source statements differ"
        )

    elif correlation_status == "overlap":
        warnings.append(
            "Source ranges or values overlap"
        )

    return {
        "field": field_name,
        "valid": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
    }


def validate_final_adme(final_adme):
    """
    Validate the complete final ADME profile.

    The validator follows the frozen 21-field ADME schema.
    """

    results = []

    total_fields = 0
    valid_fields = 0
    fields_with_warnings = 0
    fields_with_issues = 0

    for section, fields in ADME_SCHEMA.items():

        section_data = final_adme.get(section, {})

        if not isinstance(section_data, dict):

            for field in fields:

                total_fields += 1
                fields_with_issues += 1

                field_name = f"{section}.{field}"

                results.append(
                    {
                        "field": field_name,
                        "valid": False,
                        "issues": [
                            "Section data is not a dictionary"
                        ],
                        "warnings": [],
                    }
                )

            continue

        for field in fields:

            total_fields += 1

            field_name = f"{section}.{field}"

            field_data = section_data.get(field)

            result = validate_field(
                field_name,
                field_data,
            )

            results.append(result)

            if result["valid"]:
                valid_fields += 1
            else:
                fields_with_issues += 1

            if result["warnings"]:
                fields_with_warnings += 1

    return {
        "valid": fields_with_issues == 0,
        "total_fields": total_fields,
        "valid_fields": valid_fields,
        "fields_with_warnings": fields_with_warnings,
        "fields_with_issues": fields_with_issues,
        "results": results,
    }