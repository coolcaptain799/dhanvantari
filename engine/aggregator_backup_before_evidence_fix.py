from database.drug_record import DrugRecord

from engine.identity_resolver import (
    resolve_medication_identity
)

from engine.moa_aggregator import (
    build_chembl_pharmacodynamics,
    build_moa_record,
)

from engine.dailymed_pharmacodynamics import (
    get_pharmacodynamics_from_sections
)

from engine.dailymed_selector import (
    get_retrievable_sections
)

from engine.pharmacokinetics import (
    extract_adme_from_sections
)

from engine.dailymed_mapper import (
    map_dailymed_to_adme,
    map_dailymed_to_evidence,
)

from engine.pubchem import (
    extract_pubchem_adme,
)

from engine.pubchem_mapper import (
    map_pubchem_to_adme,
)

from engine.pubchem_evidence import (
    map_pubchem_to_evidence,
)
from engine.dailymed_ddi import (
    extract_dailymed_ddi_evidence
)

from engine.evidence_engine import (
    build_evidence_report
)

from APIs.pubchem import (
    get_pubchem_record,
    get_pug_view_record_by_cid,
)

from APIs.who import (
    get_who_reference,
    get_who_record_by_atc
)

from APIs.rxclass import (
    get_atc_classes_by_rxcui
)

from APIs.chembl import (
    get_chembl_record
)

from APIs.openfda import (
    get_fda_label_by_generic_name
)


def _safe_call(function, *args, **kwargs):

    try:
        return function(*args, **kwargs)

    except Exception as e:

        return {
            "status": "error",
            "message": str(e)
        }


def _add_source(record, source_name, result):

    source_entry = {
        "source": source_name,
        "status": (
            result.get("status")
            if isinstance(result, dict)
            else "unknown"
        )
    }

    if isinstance(result, dict):

        if result.get("source_url"):

            source_entry["source_url"] = result.get(
                "source_url"
            )

        if result.get("message"):

            source_entry["message"] = result.get(
                "message"
            )

    record.evidence["sources"].append(
        source_entry
    )


def _store_adme_evidence(
    pharmacokinetics,
    evidence_by_field
):
    """
    Store source-specific ADME evidence without
    overwriting evidence from other sources.
    """

    if not isinstance(
        pharmacokinetics,
        dict
    ):
        return

    if not isinstance(
        evidence_by_field,
        dict
    ):
        return

    existing_evidence = pharmacokinetics.get(
        "evidence"
    )

    if not isinstance(
        existing_evidence,
        dict
    ):
        existing_evidence = {}

        pharmacokinetics[
            "evidence"
        ] = existing_evidence

    for field_name, evidence_items in evidence_by_field.items():

        if not isinstance(
            field_name,
            str
        ):
            continue

        if not isinstance(
            evidence_items,
            list
        ):
            continue

        field_records = existing_evidence.get(
            field_name
        )

        if not isinstance(
            field_records,
            list
        ):
            field_records = []

            existing_evidence[
                field_name
            ] = field_records

        for item in evidence_items:

            if hasattr(item, "to_dict") and callable(item.to_dict):

                evidence_record = item.to_dict()

            elif isinstance(item, dict):

                evidence_record = item.copy()

            else:

                continue

            if not all(
                evidence_record.get(key)
                for key in [
                    "source",
                    "evidence_type"
                ]
            ):
                continue

            if "value" not in evidence_record:
                continue

            if evidence_record not in field_records:

                field_records.append(
                    evidence_record
                )



def _merge_pubchem_adme_into_pk(
    pharmacokinetics,
    mapped_adme
):
    """
    Merge normalized PubChem ADME values into the DrugRecord PK schema.

    Existing values (including DailyMed values) are preserved.
    Source-specific evidence is stored separately by _store_adme_evidence.
    """

    if not isinstance(pharmacokinetics, dict):
        return

    if not isinstance(mapped_adme, dict):
        return

    def set_if_missing(section, field, value):
        if value is None:
            return

        if isinstance(value, str) and not value.strip():
            return

        current = section.get(field)

        if current is None or current == []:
            section[field] = value

    def append_information(section, value, label=None):
        if value is None:
            return

        values = value if isinstance(value, list) else [value]

        information = section.setdefault("other_information", [])

        if not isinstance(information, list):
            return

        for item in values:
            if item is None:
                continue

            if isinstance(item, str) and not item.strip():
                continue

            entry = f"{label}: {item}" if label else item

            if entry not in information:
                information.append(entry)

    def merge_list(section, field, value):
        if value is None:
            return

        values = value if isinstance(value, list) else [value]
        current = section.setdefault(field, [])

        if not isinstance(current, list):
            return

        for item in values:
            if item is not None and item not in current:
                current.append(item)

    # ABSORPTION
    source = mapped_adme.get("absorption", {})
    target = pharmacokinetics.setdefault("absorption", {})

    if isinstance(source, dict) and isinstance(target, dict):
        set_if_missing(
            target,
            "bioavailability",
            source.get("bioavailability")
        )
        set_if_missing(
            target,
            "time_to_peak_concentration",
            source.get("tmax")
        )
        append_information(
            target,
            source.get("food_effect"),
            "Food effect"
        )
        append_information(
            target,
            source.get("cmax"),
            "Cmax"
        )
        append_information(
            target,
            source.get("absorption_rate_mechanism"),
            "Absorption mechanism"
        )

    # DISTRIBUTION
    source = mapped_adme.get("distribution", {})
    target = pharmacokinetics.setdefault("distribution", {})

    if isinstance(source, dict) and isinstance(target, dict):
        for field in (
            "plasma_protein_binding",
            "volume_of_distribution",
            "tissue_distribution"
        ):
            set_if_missing(target, field, source.get(field))

        append_information(
            target,
            source.get("bbb_penetration"),
            "BBB penetration"
        )
        append_information(
            target,
            source.get("other_distribution_information")
        )

    # METABOLISM
    source = mapped_adme.get("metabolism", {})
    target = pharmacokinetics.setdefault("metabolism", {})

    if isinstance(source, dict) and isinstance(target, dict):
        merge_list(
            target,
            "metabolic_pathways",
            source.get("metabolic_pathways")
        )
        merge_list(
            target,
            "metabolizing_enzymes",
            source.get("metabolizing_enzymes")
        )

        metabolites = []
        for field in ("active_metabolites", "inactive_metabolites"):
            value = source.get(field)
            if value:
                metabolites.extend(
                    value if isinstance(value, list) else [value]
                )

        merge_list(target, "metabolites", metabolites)

        append_information(
            target,
            source.get("drug_drug_metabolism_interactions"),
            "Drug interaction metabolism information"
        )
        append_information(
            target,
            source.get("metabolism_evidence"),
            "Metabolism evidence"
        )

    # ELIMINATION maps to the DrugRecord's EXCRETION domain.
    source = mapped_adme.get(
        "elimination",
        mapped_adme.get("excretion", {})
    )
    target = pharmacokinetics.setdefault("excretion", {})

    if isinstance(source, dict) and isinstance(target, dict):
        set_if_missing(
            target,
            "renal_excretion",
            source.get("renal_excretion")
        )
        set_if_missing(
            target,
            "fecal_excretion",
            source.get("fecal_biliary_excretion")
        )
        set_if_missing(
            target,
            "fraction_excreted_unchanged",
            source.get("percent_excreted_unchanged")
        )

        merge_list(
            target,
            "route_of_elimination",
            source.get("route_of_elimination")
        )

        append_information(
            target,
            source.get("half_life"),
            "Half-life"
        )
        append_information(
            target,
            source.get("clearance"),
            "Clearance"
        )


def _finalize_evidence_assessment(record):
    """
    Attach an evidence inventory to the medicine record.

    API retrieval success remains a retrieval metric; it is not converted
    into a clinical confidence label.
    """
    report = build_evidence_report(record)
    record.evidence["assessment"] = report
    record.evidence["confidence"] = "not_assigned"
    return report


def _first_value(value):

    if isinstance(value, list):

        if value:
            return value[0]

        return None

    return value


def _populate_identity(record, identity):

    if not isinstance(identity, dict):
        return

    if identity.get("status") != "success":
        return

    record.identity["generic_name"] = identity.get(
        "name"
    )

    record.identity["preferred_name"] = identity.get(
        "name"
    )

    record.identity["product_name"] = identity.get(
        "product_name"
    )

    record.identity["strength"] = identity.get(
        "strength"
    )

    record.identity["dosage_form"] = identity.get(
        "dosage_form"
    )

    record.identity["route"] = identity.get(
        "route"
    )

    record.identity["rxnorm_id"] = identity.get(
        "rxnorm_id"
    )

    ingredients = identity.get("ingredients")

    if isinstance(ingredients, list):

        record.identity["ingredients"] = ingredients

    brand_names = identity.get("brand_names")

    if isinstance(brand_names, list):

        record.identity["brand_names"] = brand_names

    synonyms = identity.get("synonyms")

    if isinstance(synonyms, list):

        record.identity["synonyms"] = synonyms


def _populate_pubchem(record, pubchem):

    if not isinstance(pubchem, dict):
        return

    if pubchem.get("status") != "success":
        return

    if not record.chemistry.get(
        "molecular_formula"
    ):

        record.chemistry[
            "molecular_formula"
        ] = pubchem.get(
            "molecular_formula"
        )

    if not record.chemistry.get(
        "molecular_weight"
    ):

        record.chemistry[
            "molecular_weight"
        ] = pubchem.get(
            "molecular_weight"
        )

    if not record.chemistry.get(
        "smiles"
    ):

        record.chemistry[
            "smiles"
        ] = pubchem.get(
            "canonical_smiles"
        )

    if not record.chemistry.get(
        "inchi"
    ):

        record.chemistry[
            "inchi"
        ] = pubchem.get(
            "inchi"
        )

    if not record.chemistry.get(
        "inchikey"
    ):

        record.chemistry[
            "inchikey"
        ] = pubchem.get(
            "inchikey"
        )

    cid = pubchem.get("cid")

    if cid:

        record.chemistry[
            "other_identifiers"
        ]["pubchem_cid"] = cid


def _populate_chembl(record, chembl):

    if not isinstance(chembl, dict):
        return

    if chembl.get("status") != "success":
        return

    molecule = chembl.get("molecule")

    if isinstance(molecule, dict):

        if not record.chemistry.get(
            "molecular_formula"
        ):

            record.chemistry[
                "molecular_formula"
            ] = molecule.get(
                "molecular_formula"
            )

        if not record.chemistry.get(
            "molecular_weight"
        ):

            record.chemistry[
                "molecular_weight"
            ] = molecule.get(
                "molecular_weight"
            )

        if not record.chemistry.get(
            "smiles"
        ):

            record.chemistry[
                "smiles"
            ] = molecule.get(
                "canonical_smiles"
            )

        if not record.chemistry.get(
            "inchi"
        ):

            record.chemistry[
                "inchi"
            ] = molecule.get(
                "standard_inchi"
            )

        if not record.chemistry.get(
            "inchikey"
        ):

            record.chemistry[
                "inchikey"
            ] = molecule.get(
                "standard_inchi_key"
            )

        chembl_id = molecule.get(
            "chembl_id"
        )

        if chembl_id:

            record.chemistry[
                "other_identifiers"
            ]["chembl_id"] = chembl_id

        atc_codes = molecule.get(
            "atc_classifications"
        )

        if isinstance(atc_codes, list):

            record.classification[
                "chembl_atc_codes"
            ] = atc_codes

        if molecule.get(
            "first_approval"
        ) is not None:

            record.evidence[
                "chembl_first_approval"
            ] = molecule.get(
                "first_approval"
            )

        if molecule.get(
            "max_phase"
        ) is not None:

            record.evidence[
                "chembl_max_phase"
            ] = molecule.get(
                "max_phase"
            )


def _populate_pharmacodynamics_targets(
    record,
    pharmacodynamics
):

    if not isinstance(
        pharmacodynamics,
        dict
    ):
        return

    mechanisms = pharmacodynamics.get(
        "mechanisms"
    )

    if not isinstance(
        mechanisms,
        list
    ):
        return

    concise_targets = []

    for mechanism in mechanisms:

        if not isinstance(
            mechanism,
            dict
        ):
            continue

        target = mechanism.get(
            "target"
        )

        if not isinstance(
            target,
            dict
        ):
            continue

        if target.get(
            "status"
        ) != "success":
            continue

        target_id = target.get(
            "target_chembl_id"
        )

        preferred_name = target.get(
            "preferred_name"
        )

        if not target_id and not preferred_name:
            continue

        concise_target = {
            "target_chembl_id": target_id,
            "preferred_name": preferred_name,
            "target_type": target.get(
                "target_type"
            ),
            "organism": target.get(
                "organism"
            ),
            "tax_id": target.get(
                "tax_id"
            ),
            "status": target.get(
                "status"
            )
        }

        if concise_target not in concise_targets:

            concise_targets.append(
                concise_target
            )

    if concise_targets:

        record.pharmacology[
            "targets"
        ] = concise_targets


def _populate_who(record, who):

    if not isinstance(who, dict):
        return

    if who.get("status") != "success":
        return

    atc_code = who.get(
        "atc_code"
    )

    if atc_code:

        record.classification[
            "atc_code"
        ] = atc_code

    if who.get(
        "atc_classification"
    ) is not None:

        record.classification[
            "atc_classification"
        ] = who.get(
            "atc_classification"
        )

    if who.get(
        "ddd"
    ) is not None:

        record.classification[
            "who_ddd"
        ] = who.get(
            "ddd"
        )


def _normalize_classification_text(value):

    if not isinstance(value, str):
        return ""

    value = value.strip().lower()

    replacements = {
        "acetaminophen": "paracetamol",
    }

    return replacements.get(
        value,
        value
    )


def _collect_identity_names(
    medicine_name,
    identity,
    pubchem
):

    names = []

    if isinstance(medicine_name, str):
        names.append(medicine_name)

    if isinstance(identity, dict):

        for key in [
            "name",
            "preferred_name",
            "generic_name",
            "product_name"
        ]:

            value = identity.get(key)

            if isinstance(value, str):
                names.append(value)

        for key in [
            "synonyms",
            "brand_names"
        ]:

            values = identity.get(key)

            if isinstance(values, list):

                for value in values:

                    if isinstance(value, str):
                        names.append(value)

                    elif isinstance(value, list):

                        for nested in value:

                            if isinstance(
                                nested,
                                str
                            ):
                                names.append(nested)

    if isinstance(pubchem, dict):

        for key in [
            "synonyms",
            "synonym_list"
        ]:

            values = pubchem.get(key)

            if isinstance(values, list):

                for value in values:

                    if isinstance(value, str):
                        names.append(value)

    normalized = []

    for name in names:

        cleaned = _normalize_classification_text(
            name
        )

        if cleaned and cleaned not in normalized:

            normalized.append(cleaned)

    return normalized


def _who_name_matches_identity(
    who,
    identity_names
):

    if not isinstance(who, dict):
        return False

    who_name = _normalize_classification_text(
        who.get("medicine_name")
    )

    if not who_name:
        return False

    return who_name in identity_names


def _extract_atc4_codes(rxclass):

    if not isinstance(rxclass, dict):
        return []

    if rxclass.get("status") != "success":
        return []

    classes = rxclass.get("classes")

    if not isinstance(classes, list):
        return []

    codes = []

    for item in classes:

        if not isinstance(item, dict):
            continue

        class_id = item.get("class_id")

        class_type = item.get("class_type")

        if not isinstance(
            class_id,
            str
        ):
            continue

        class_id = class_id.strip()

        if not class_id:
            continue

        if class_type and class_type != "ATC1-4":
            continue

        if len(class_id) != 5:
            continue

        if class_id not in codes:

            codes.append(class_id)

    return codes


def _select_who_from_atc_branch(
    record,
    medicine_name,
    identity,
    pubchem,
    atc4_codes
):

    if not isinstance(
        atc4_codes,
        list
    ):
        return None

    identity_names = _collect_identity_names(
        medicine_name,
        identity,
        pubchem
    )

    validated_atc4_codes = []
    validated_atc5_codes = []
    matching_who = []

    for atc4_code in atc4_codes:

        if not isinstance(
            atc4_code,
            str
        ):
            continue

        atc4_code = atc4_code.strip()

        if len(atc4_code) != 5:
            continue

        who_branch = _safe_call(
            get_who_record_by_atc,
            atc4_code
        )

        if not isinstance(
            who_branch,
            dict
        ):
            continue

        if who_branch.get(
            "status"
        ) != "success":
            continue

        validated_atc4_codes.append(
            atc4_code
        )

        classification = who_branch.get(
            "atc_classification"
        )

        if not isinstance(
            classification,
            list
        ):
            continue

        candidate_codes = []

        for item in classification:

            if not isinstance(
                item,
                dict
            ):
                continue

            code = item.get("code")
            description = item.get(
                "description"
            )

            if not isinstance(
                code,
                str
            ):
                continue

            code = code.strip()

            if len(code) != 7:
                continue

            candidate_codes.append(
                {
                    "code": code,
                    "description": description
                }
            )

        for candidate in candidate_codes:

            code = candidate["code"]

            who = _safe_call(
                get_who_reference,
                medicine_name,
                code
            )

            if not isinstance(
                who,
                dict
            ):
                continue

            if who.get(
                "status"
            ) != "success":
                continue

            validated_atc5_codes.append(
                code
            )

            if _who_name_matches_identity(
                who,
                identity_names
            ):

                matching_who.append(
                    who
                )

    primary_who = None

    if matching_who:

        primary_who = matching_who[0]

    if primary_who:

        _populate_who(
            record,
            primary_who
        )

    if validated_atc4_codes:

        record.classification[
            "who_validated_atc4_codes"
        ] = validated_atc4_codes

    if validated_atc5_codes:

        record.classification[
            "who_validated_atc_codes"
        ] = list(
            dict.fromkeys(
                validated_atc5_codes
            )
        )

    return primary_who


def _populate_who_from_rxclass(
    record,
    medicine_name,
    identity,
    pubchem
):

    if not isinstance(
        identity,
        dict
    ):
        return None, None

    rxnorm_id = identity.get(
        "rxnorm_id"
    )

    if not rxnorm_id:
        return None, None

    rxclass = _safe_call(
        get_atc_classes_by_rxcui,
        rxnorm_id
    )

    atc4_codes = _extract_atc4_codes(
        rxclass
    )

    who = _select_who_from_atc_branch(
        record,
        medicine_name,
        identity,
        pubchem,
        atc4_codes
    )

    return who, rxclass


def _populate_fda(record, fda):

    if not isinstance(
        fda,
        dict
    ):
        return

    if fda.get(
        "status"
    ) != "success":
        return

    labels = fda.get(
        "labels",
        []
    )

    if not isinstance(
        labels,
        list
    ):
        return

    for label in labels:

        if not isinstance(
            label,
            dict
        ):
            continue

        if not record.identity.get(
            "brand_names"
        ):

            brand_name = label.get(
                "brand_name"
            )

            if brand_name:

                record.identity[
                    "brand_names"
                ] = [
                    brand_name
                ]

        if not record.identity.get(
            "route"
        ):

            record.identity[
                "route"
            ] = _first_value(
                label.get(
                    "route"
                )
            )

        if not record.clinical_information[
            "indications"
        ]:

            indications = label.get(
                "indications_and_usage"
            )

            if indications:

                record.clinical_information[
                    "indications"
                ] = indications

        if not record.clinical_information[
            "administration_instructions"
        ]:

            dosage = label.get(
                "dosage_and_administration"
            )

            if dosage:

                record.clinical_information[
                    "administration_instructions"
                ] = dosage

        if not record.clinical_information[
            "warnings"
        ]:

            warnings = label.get(
                "warnings"
            )

            if warnings:

                record.clinical_information[
                    "warnings"
                ] = warnings

        if not record.special_populations[
            "pregnancy"
        ]:

            pregnancy = label.get(
                "pregnancy_or_breast_feeding"
            )

            if pregnancy:

                record.special_populations[
                    "pregnancy"
                ] = pregnancy

        if not record.safety[
            "storage"
        ]:

            storage = label.get(
                "storage_and_handling"
            )

            if storage:

                record.safety[
                    "storage"
                ] = storage

        inactive = label.get(
            "inactive_ingredient"
        )

        if inactive:

            record.safety[
                "inactive_ingredients"
            ] = inactive

        fda_rxcui = label.get(
            "rxcui"
        )

        if fda_rxcui:

            record.identity[
                "other_identifiers"
            ]["fda_rxcui"] = fda_rxcui

        product_ndc = label.get(
            "product_ndc"
        )

        if product_ndc:

            record.identity[
                "other_identifiers"
            ]["product_ndc"] = product_ndc

        unii = label.get(
            "unii"
        )

        if unii:

            record.identity[
                "other_identifiers"
            ]["unii"] = unii

        manufacturer = label.get(
            "manufacturer_name"
        )

        if manufacturer:

            record.identity[
                "other_identifiers"
            ]["manufacturer"] = manufacturer

        pharm_class_moa = label.get(
            "pharm_class_moa"
        )

        if pharm_class_moa:

            if pharm_class_moa not in record.classification[
                "pharmacological_class"
            ]:

                record.classification[
                    "pharmacological_class"
                ].append(
                    pharm_class_moa
                )

        # Do not promote FDA pharm_class_cs into the
        # medicine-level chemical_class field.
        #
        # The field is product-label classification data
        # and previously produced the suspicious:
        #
        #     Xanthines [CS]
        #
        # for acetaminophen.
        #
        # Until a validated chemical-class source is integrated,
        # absence of chemical-class evidence is preferable to
        # storing an unverified classification.


def _populate_dailymed(
    record,
    sections_result
):

    if not isinstance(
        sections_result,
        dict
    ):
        return

    if sections_result.get(
        "status"
    ) != "success":
        return

    sections = sections_result.get(
        "sections",
        []
    )

    if not isinstance(
        sections,
        list
    ):
        return

    section_map = {}

    for section in sections:

        if not isinstance(
            section,
            dict
        ):
            continue

        title = section.get(
            "title"
        )

        text = section.get(
            "text"
        )

        if title and text:

            section_map[
                title.strip().lower()
            ] = text

    if not record.clinical_information[
        "indications"
    ]:

        for key in [
            "indications and usage",
            "uses"
        ]:

            if key in section_map:

                record.clinical_information[
                    "indications"
                ] = section_map[
                    key
                ]

                break

    if not record.clinical_information[
        "contraindications"
    ]:

        if "contraindications" in section_map:

            record.clinical_information[
                "contraindications"
            ] = section_map[
                "contraindications"
            ]

    if not record.clinical_information[
        "warnings"
    ]:

        if "warnings" in section_map:

            record.clinical_information[
                "warnings"
            ] = section_map[
                "warnings"
            ]

    if not record.clinical_information[
        "precautions"
    ]:

        if "precautions" in section_map:

            record.clinical_information[
                "precautions"
            ] = section_map[
                "precautions"
            ]

    if not record.clinical_information[
        "adverse_reactions"
    ]:

        if "adverse reactions" in section_map:

            record.clinical_information[
                "adverse_reactions"
            ] = section_map[
                "adverse reactions"
            ]

    if not record.clinical_information[
        "administration_instructions"
    ]:

        for key in [
            "dosage and administration",
            "directions"
        ]:

            if key in section_map:

                record.clinical_information[
                    "administration_instructions"
                ] = section_map[
                    key
                ]

                break

    if not record.safety[
        "storage"
    ]:

        for key in [
            "storage and handling",
            "other information"
        ]:

            if key in section_map:

                record.safety[
                    "storage"
                ] = section_map[
                    key
                ]

                break

    if not record.safety[
        "inactive_ingredients"
    ]:

        if "inactive ingredients" in section_map:

            record.safety[
                "inactive_ingredients"
            ] = section_map[
                "inactive ingredients"
            ]

    # ---------------------------------------------
    # DailyMed Pregnancy and Lactation Mapping
    # Supports numbered SPL headings such as
    # "8.1 Pregnancy" and "8.2 Lactation".
    # Original section text is preserved.
    # ---------------------------------------------

    if not record.special_populations["pregnancy"]:
        for key, text in section_map.items():
            normalized = key.strip().lower()

            if normalized == "pregnancy" or normalized.endswith(" pregnancy"):
                record.special_populations["pregnancy"] = text.strip()
                break

    if not record.special_populations["lactation"]:
        for key, text in section_map.items():
            normalized = key.strip().lower()

            if (
                normalized in ("lactation", "nursing mothers")
                or normalized.endswith(" lactation")
            ):
                record.special_populations["lactation"] = text.strip()
                break

    # ---------------------------------------------
    # Additional DailyMed Clinical Safety Domains
    # ---------------------------------------------

    safety_section_mapping = {
        "pediatric": {
            "destination": record.special_populations,
            "field": "pediatric",
            "headings": [
                "pediatric use",
                "pediatric patients",
                "use in pediatric patients",
            ],
        },
        "geriatric": {
            "destination": record.special_populations,
            "field": "geriatric",
            "headings": [
                "geriatric use",
                "geriatric patients",
                "use in geriatric patients",
            ],
        },
        "renal": {
            "destination": record.special_populations,
            "field": "renal",
            "headings": [
                "renal impairment",
                "use in patients with renal impairment",
                "renal insufficiency",
            ],
        },
        "hepatic": {
            "destination": record.special_populations,
            "field": "hepatic",
            "headings": [
                "hepatic impairment",
                "use in patients with hepatic impairment",
                "hepatic insufficiency",
            ],
        },
        "overdose": {
            "destination": record.safety,
            "field": "overdose",
            "headings": [
                "overdosage",
                "overdose",
            ],
        },
        "toxicity": {
            "destination": record.safety,
            "field": "toxicity",
            "headings": [
                "toxicity",
            ],
        },
    }

    for domain, config in safety_section_mapping.items():

        destination = config["destination"]
        field = config["field"]

        if destination.get(field) not in (None, "", [], {}):
            continue

        for heading in config["headings"]:

            text = section_map.get(heading)

            if isinstance(text, str) and text.strip():

                destination[field] = text.strip()
                break

    # Boxed warnings are retained separately from general warnings.
    boxed_warning_text = section_map.get("boxed warning")

    if (
        isinstance(boxed_warning_text, str)
        and boxed_warning_text.strip()
    ):
        if not record.safety["important_warnings"]:
            record.safety["important_warnings"] = [
                boxed_warning_text.strip()
            ]


    # ---------------------------------------------
    # Verified pharmacokinetics pipeline
    # ---------------------------------------------

    extracted_adme = _safe_call(
        extract_adme_from_sections,
        sections
    )

    if isinstance(
        extracted_adme,
        dict
    ):

        mapped_adme = _safe_call(
            map_dailymed_to_adme,
            extracted_adme
        )

        if isinstance(
            mapped_adme,
            dict
        ):

            existing_pk = record.pharmacology.get(
                "pharmacokinetics"
            )

            if not isinstance(
                existing_pk,
                dict
            ):

                existing_pk = {}

                record.pharmacology[
                    "pharmacokinetics"
                ] = existing_pk

            # Preserve the verified ADME mapper output
            # as the medicine-level DailyMed PK evidence.
            #
            # This replaces the previous incorrect behavior
            # that merely appended the entire PK section to
            # absorption.other_information.

            for section_name in [
                "absorption",
                "distribution",
                "metabolism",
                "elimination",
                "excretion"
            ]:

                mapped_section = mapped_adme.get(
                    section_name
                )

                if not isinstance(
                    mapped_section,
                    dict
                ):
                    continue

                if (
                    section_name == "elimination"
                    and "excretion" in existing_pk
                    and "excretion" not in mapped_adme
                ):

                    target_section_name = "excretion"

                else:

                    target_section_name = section_name

                existing_pk[
                    target_section_name
                ] = mapped_section

            if mapped_adme.get(
                "source"
            ):

                existing_pk[
                    "source"
                ] = mapped_adme.get(
                    "source"
                )

            if mapped_adme.get(
                "status"
            ):

                existing_pk[
                    "status"
                ] = mapped_adme.get(
                    "status"
                )

            if mapped_adme.get(
                "pharmacokinetics_source_found"
            ) is not None:

                existing_pk[
                    "pharmacokinetics_source_found"
                ] = mapped_adme.get(
                    "pharmacokinetics_source_found"
                )
            # Store field-level DailyMed ADME evidence
            dailymed_evidence = _safe_call(
                map_dailymed_to_evidence,
                mapped_adme,
                sections
            )

            if isinstance(
                dailymed_evidence,
                dict
            ):

                _store_adme_evidence(
                    existing_pk,
                    dailymed_evidence
                )
    # ---------------------------------------------
    # Pharmacodynamics
    # ---------------------------------------------

    dailymed_pharmacodynamics = (
        get_pharmacodynamics_from_sections(
            sections
        )
    )

    if isinstance(
        dailymed_pharmacodynamics,
        dict
    ):

        pharmacodynamics = record.pharmacology.get(
            "pharmacodynamics"
        )

        if isinstance(
            pharmacodynamics,
            dict
        ):

            pharmacodynamics[
                "dailymed"
            ] = dailymed_pharmacodynamics

        else:

            record.pharmacology[
                "pharmacodynamics"
            ] = {
                "dailymed":
                    dailymed_pharmacodynamics
            }

    # ---------------------------------------------
    # DailyMed Drug-Drug Interaction Evidence
    # ---------------------------------------------

    dailymed_ddi = _safe_call(
        extract_dailymed_ddi_evidence,
        sections,
        raw_xml=sections_result.get("raw_xml")
    )

    if isinstance(dailymed_ddi, dict):

        ddi_records = record.interactions.get(
            "drug_drug"
        )

        if not isinstance(ddi_records, list):
            ddi_records = []
            record.interactions["drug_drug"] = ddi_records

        for category in (
            "sections",
            "individual_interactions",
            "class_level_interactions"
        ):

            records = dailymed_ddi.get(category, [])

            if isinstance(records, list):
                ddi_records.extend(records)


def aggregate_medicine(
    medicine_name
):

    record = DrugRecord()

    # ---------------------------------------------
    # 1. Canonical identity
    # ---------------------------------------------

    identity = _safe_call(
        resolve_medication_identity,
        medicine_name
    )

    _add_source(
        record,
        "RxNorm / Identity Resolver",
        identity
    )

    _populate_identity(
        record,
        identity
    )

    if not isinstance(
        identity,
        dict
    ):
        _finalize_evidence_assessment(record)
        return record

    if identity.get(
        "status"
    ) != "success":

        _finalize_evidence_assessment(record)
        return record

    canonical_name = (
        identity.get(
            "name"
        )
        or medicine_name
    )

    # ---------------------------------------------
    # 2. PubChem
    # ---------------------------------------------

    pubchem = _safe_call(
        get_pubchem_record,
        canonical_name
    )

    _add_source(
        record,
        "PubChem",
        pubchem
    )

    _populate_pubchem(
        record,
        pubchem
    )

    # ---------------------------------------------
    # 3. ChEMBL
    # ---------------------------------------------

    chembl = _safe_call(
        get_chembl_record,
        canonical_name
    )

    _add_source(
        record,
        "ChEMBL",
        chembl
    )

    _populate_chembl(
        record,
        chembl
    )

    # ---------------------------------------------
    # 3A. Pharmacodynamics
    # ---------------------------------------------

    pharmacodynamics = build_chembl_pharmacodynamics(
        chembl
    )

    record.pharmacology[
        "pharmacodynamics"
    ] = {
        "chembl": pharmacodynamics
    }

    _populate_pharmacodynamics_targets(
        record,
        pharmacodynamics
    )

    # ---------------------------------------------
    # 4. WHO
    #
    # Primary architecture:
    #
    # RxNorm → RxClass → WHO
    #
    # ChEMBL is NOT required for WHO.
    # ---------------------------------------------

    who, rxclass = _populate_who_from_rxclass(
        record,
        canonical_name,
        identity,
        pubchem
    )

    if isinstance(
        rxclass,
        dict
    ):

        _add_source(
            record,
            "RxClass",
            rxclass
        )

    _add_source(
        record,
        "WHO ATC/DDD Index",
        who
    )

    # ---------------------------------------------
    # 5. openFDA
    # ---------------------------------------------

    fda = _safe_call(
        get_fda_label_by_generic_name,
        canonical_name
    )

    _add_source(
        record,
        "openFDA",
        fda
    )

    _populate_fda(
        record,
        fda
    )

    # ---------------------------------------------
    # 6. DailyMed
    # ---------------------------------------------

    dailymed = _safe_call(
        get_retrievable_sections,
        canonical_name
    )

    _add_source(
        record,
        "DailyMed",
        dailymed
    )

    if isinstance(
        dailymed,
        dict
    ):

        if dailymed.get(
            "status"
        ) == "success":

            _populate_dailymed(
                record,
                dailymed
            )

    # ---------------------------------------------
    # 6A. Multi-source Mechanism of Action
    # ---------------------------------------------

    pubchem_cid = pubchem.get("cid") if isinstance(pubchem, dict) else None

    if pubchem_cid:
        pubchem_pugview = _safe_call(
            get_pug_view_record_by_cid,
            pubchem_cid
        )
    else:
        pubchem_pugview = {
            "status": "no_evidence",
            "source": "PubChem PUG-View",
            "record": {}
        }


    # ---------------------------------------------
    # 6B. PubChem ADME Evidence Integration
    # ---------------------------------------------

    if (
        isinstance(pubchem_pugview, dict)
        and pubchem_pugview.get("status") == "success"
        and isinstance(
            pubchem_pugview.get("record"),
            dict
        )
    ):

        extracted_pubchem_adme = _safe_call(
            extract_pubchem_adme,
            pubchem_pugview["record"]
        )

        if isinstance(
            extracted_pubchem_adme,
            dict
        ):

            mapped_pubchem_adme = _safe_call(
                map_pubchem_to_adme,
                extracted_pubchem_adme
            )

            if isinstance(
                mapped_pubchem_adme,
                dict
            ):

                existing_pk = record.pharmacology.get(
                    "pharmacokinetics"
                )

                if not isinstance(existing_pk, dict):
                    existing_pk = {}
                    record.pharmacology[
                        "pharmacokinetics"
                    ] = existing_pk

                # Populate normalized PK fields without overwriting
                # values already supplied by DailyMed.
                _merge_pubchem_adme_into_pk(
                    existing_pk,
                    mapped_pubchem_adme
                )

                # Evidence storage is independent of value mapping.
                pubchem_adme_evidence = _safe_call(
                    map_pubchem_to_evidence,
                    extracted_pubchem_adme,
                    mapped_pubchem_adme
                )

                if isinstance(pubchem_adme_evidence, dict):
                    _store_adme_evidence(
                        existing_pk,
                        pubchem_adme_evidence
                    )

    dailymed_pd = None
    stored_pd = record.pharmacology.get("pharmacodynamics")
    if isinstance(stored_pd, dict):
        dailymed_pd = stored_pd.get("dailymed")

    moa_record, normalized_chembl_pd = build_moa_record(
        pubchem_pugview=pubchem_pugview,
        dailymed_pd=dailymed_pd,
        chembl_record=chembl,
    )

    record.pharmacology[
        "mechanism_of_action"
    ] = moa_record

    # Retain source-specific MoA results beside the existing PD data.
    if isinstance(stored_pd, dict):
        stored_pd["moa_source_results"] = moa_record.get(
            "source_results", {}
        )

    # ---------------------------------------------
    # 7. Central Evidence Assessment
    # ---------------------------------------------

    _finalize_evidence_assessment(record)

    return record


def aggregate_medicine_dict(
    medicine_name
):

    record = aggregate_medicine(
        medicine_name
    )

    return record.to_dict()