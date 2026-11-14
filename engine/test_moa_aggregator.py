"""Offline regression checks for multi-source MoA assembly."""

from engine.moa_aggregator import build_moa_record


def test_three_source_assembly():
    pubchem = {
        "status": "success",
        "record": {
            "Section": [{
                "TOCHeading": "Pharmacology and Biochemistry",
                "Section": [{
                    "TOCHeading": "Mechanism of Action",
                    "Information": [{
                        "Value": {"StringWithMarkup": [
                            {"String": "The compound inhibits target X."}
                        ]},
                        "ReferenceNumber": 1,
                        "Description": "Curated source",
                    }],
                }],
            }],
        },
    }
    dailymed = {
        "status": "success",
        "mechanism_of_action": "The drug selectively inhibits target X.",
        "pharmacodynamics": "A measurable response was observed.",
    }
    chembl = {
        "status": "success",
        "mechanisms": [{
            "mechanism_of_action": "Inhibitor of target X",
            "action_type": "inhibitor",
            "molecule_chembl_id": "CHEMBL123",
            "target_chembl_id": "CHEMBL_T1",
        }],
        "targets": [{
            "target_chembl_id": "CHEMBL_T1",
            "target": {
                "status": "success",
                "target_chembl_id": "CHEMBL_T1",
                "preferred_name": "target X",
                "target_type": "SINGLE PROTEIN",
                "organism": "Homo sapiens",
                "tax_id": 9606,
            },
        }],
    }

    record, pd = build_moa_record(pubchem, dailymed, chembl)

    assert record["status"] == "success"
    assert record["evidence_count"] == 3
    assert pd["mechanism_count"] == 1
    assert pd["targets"][0]["preferred_name"] == "target X"
    assert record["correlation"]["total_evidence"] == 3
    assert record["comparison"]["comparison_count"] == 2
    assert {item.source for item in record["evidence"]} == {
        "PubChem", "DailyMed", "ChEMBL"
    }


def test_no_evidence_handling():
    record, pd = build_moa_record(
        pubchem_pugview={"status": "error"},
        dailymed_pd={"status": "no_evidence", "mechanism_of_action": None},
        chembl_record={"status": "success", "mechanisms": [], "targets": []},
    )
    assert record["status"] == "no_evidence"
    assert record["evidence_count"] == 0
    assert record["correlation"]["total_evidence"] == 0
    assert pd["status"] == "no_evidence"


if __name__ == "__main__":
    test_three_source_assembly()
    test_no_evidence_handling()
    print("PASS: 2/2 MoA aggregator tests")
