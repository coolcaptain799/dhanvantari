"""
Cross-source Medication Identity Layer

Purpose:
- Create a central identity for a medicine.
- Use RxNorm as the initial identity anchor.
- Attach information from other authoritative sources.
- Keep names and identifiers separate.
- Preserve complete source records without polluting
  the central identity.
"""

from engine.normalizer import build_identity_record
from APIs.pubchem import get_pubchem_record

from engine.name_classifier import classify_name


def create_identity_record(
    canonical_name,
    rxnorm_id=None
):
    """
    Create the central medication identity record.
    """

    return {
        "canonical": {
            "name": canonical_name,
            "rxnorm_id": rxnorm_id
        },

        "identifiers": {
            "rxnorm": rxnorm_id,
            "drugbank": None,
            "pubchem": None,
            "chembl": None,
            "dailymed": None,
            "openfda": None
        },

        "names": [],

        "source_identifiers": [],

        "source_records": {},

        "relationships": []
    }


def add_name(
    identity_record,
    name,
    source,
    relationship
):
    """
    Add a verified/selected name to the central identity.
    """

    if not name:
        return identity_record

    name = str(name).strip()

    if not name:
        return identity_record

    identity_record["names"].append({
        "name": name,
        "source": source,
        "relationship": relationship
    })

    return identity_record


def add_identifier(
    identity_record,
    source,
    identifier
):
    """
    Add a primary identifier for a source.
    """

    if not identifier:
        return identity_record

    identity_record["identifiers"][source] = identifier

    return identity_record


def add_source_identifier(
    identity_record,
    value,
    source,
    identifier_type
):
    """
    Store a source-specific identifier while preserving
    its type and provenance.

    Example:
    50-78-2 -> CAS Registry Number
    """

    if not value:
        return identity_record

    identity_record["source_identifiers"].append({
        "value": value,
        "source": source,
        "type": identifier_type
    })

    return identity_record


def add_source_record(
    identity_record,
    source,
    record
):
    """
    Store the complete structured record from a source.
    """

    identity_record["source_records"][source] = record

    return identity_record


def add_relationship(
    identity_record,
    source,
    relationship,
    target
):
    """
    Store an explicit relationship between this identity
    and another source/concept.
    """

    identity_record["relationships"].append({
        "source": source,
        "relationship": relationship,
        "target": target
    })

    return identity_record


def get_source_identifier(
    identity_record,
    source
):
    """
    Return the primary identifier associated with a source.
    """

    return identity_record.get(
        "identifiers",
        {}
    ).get(source)


def get_names(
    identity_record,
    relationship=None
):
    """
    Return names stored in the central identity.

    If relationship is supplied, return only matching names.
    """

    names = identity_record.get(
        "names",
        []
    )

    if relationship is None:
        return names

    return [
        item
        for item in names
        if item.get("relationship") == relationship
    ]


def is_valid_identity(identity_record):
    """
    Check whether minimum identity information exists.
    """

    canonical = identity_record.get(
        "canonical",
        {}
    )

    return (
        bool(canonical.get("name"))
        and bool(canonical.get("rxnorm_id"))
    )


def attach_pubchem_record(
    identity_record,
    pubchem_record
):
    """
    Attach a real PubChem record.

    Important design rule:

    The complete PubChem synonym list is preserved inside
    source_records["PubChem"].

    Only selected/appropriate information is promoted
    into the central identity.

    This prevents identifiers such as CAS numbers from
    being incorrectly treated as medication names.
    """

    if not pubchem_record:
        return identity_record

    if pubchem_record.get("status") != "success":
        return identity_record

    # --------------------------------------------------
    # 1. Store the PubChem CID
    # --------------------------------------------------

    cid = pubchem_record.get("cid")

    if cid:
        add_identifier(
            identity_record,
            "pubchem",
            cid
        )

    # --------------------------------------------------
    # 2. Preserve the complete PubChem record
    # --------------------------------------------------

    add_source_record(
        identity_record,
        "PubChem",
        pubchem_record
    )

    # --------------------------------------------------
    # 3. Classify PubChem synonym entries
    # --------------------------------------------------

    synonyms = pubchem_record.get(
        "synonyms",
        []
    )

    # Store the classified information separately.
    classified_items = []

    for position, item in enumerate(synonyms):

        if not item:
            continue

        item = str(item).strip()

        if not item:
            continue

        item_type = classify_name(
            item,
            source="PubChem",
            position=position
        )

        classified_items.append({
            "value": item,
            "source": "PubChem",
            "type": item_type,
            "position": position
        })

        # CAS identifiers do NOT go into names.
        if item_type == "cas_identifier":

            add_source_identifier(
                identity_record,
                item,
                "PubChem",
                "cas_identifier"
            )

    # --------------------------------------------------
    # 4. Save classified PubChem items
    # --------------------------------------------------

    identity_record[
        "source_records"
    ][
        "PubChem"
    ][
        "classified_items"
    ] = classified_items

    # --------------------------------------------------
    # 5. Promote only a small curated set of names
    # --------------------------------------------------
    #
    # We do NOT copy hundreds of PubChem entries into
    # the central identity.
    #
    # The complete list remains available above.
    #
    # The first few non-identifier entries are retained
    # as source synonyms for now. Later, source-specific
    # metadata can give us stronger classifications.
    # --------------------------------------------------

    selected_count = 0
    max_selected_names = 10

    for item in classified_items:

        if selected_count >= max_selected_names:
            break

        if item["type"] != "synonym":
            continue

        add_name(
            identity_record,
            item["value"],
            "PubChem",
            "source_synonym"
        )

        selected_count += 1

    return identity_record


def build_cross_source_identity(
    medicine_name
):
    """
    Build a cross-source medication identity.

    Workflow:

    1. Normalize through RxNorm.
    2. Create the central identity.
    3. Retrieve PubChem information.
    4. Attach PubChem information.
    """

    normalized_identity = build_identity_record(
        medicine_name
    )

    if normalized_identity.get("status") != "success":
        return normalized_identity

    canonical_name = normalized_identity.get(
        "normalized_name"
    )

    rxnorm_id = normalized_identity.get(
        "rxnorm_id"
    )

    identity = create_identity_record(
        canonical_name,
        rxnorm_id
    )

    # RxNorm canonical name.
    add_name(
        identity,
        canonical_name,
        "RxNorm",
        "canonical"
    )

    # Preserve complete RxNorm information.
    add_source_record(
        identity,
        "RxNorm",
        normalized_identity
    )

    # Retrieve real PubChem information.
    pubchem_record = get_pubchem_record(
        canonical_name
    )

    # Attach PubChem information.
    attach_pubchem_record(
        identity,
        pubchem_record
    )

    return identity


def summarize_identity(
    identity_record
):
    """
    Create a simple summary of the identity.
    """

    canonical = identity_record.get(
        "canonical",
        {}
    )

    identifiers = identity_record.get(
        "identifiers",
        {}
    )

    return {
        "canonical_name": canonical.get("name"),
        "rxnorm_id": identifiers.get("rxnorm"),
        "drugbank_id": identifiers.get("drugbank"),
        "pubchem_id": identifiers.get("pubchem"),
        "chembl_id": identifiers.get("chembl"),
        "dailymed_id": identifiers.get("dailymed"),
        "openfda_id": identifiers.get("openfda"),
        "number_of_central_names": len(
            identity_record.get(
                "names",
                []
            )
        ),
        "number_of_source_identifiers": len(
            identity_record.get(
                "source_identifiers",
                []
            )
        ),
        "number_of_relationships": len(
            identity_record.get(
                "relationships",
                []
            )
        ),
        "sources_available": list(
            identity_record.get(
                "source_records",
                {}
            ).keys()
        )
    }