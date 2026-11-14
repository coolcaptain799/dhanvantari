import unittest

from engine.clinical_ddi_evidence_attribution import attribute_pairwise_dailymed_evidence
from engine.clinical_ddi_pair_retrieval import _annotate_pk_duplicate_evidence


class PairSpecificPKAttributionTests(unittest.TestCase):
    def _pk_record(self, endpoint="aucinf,u", value=2.55, setid="set-a"):
        return {
            "value": value,
            "unit": "fold",
            "source": "DailyMed",
            "evidence": {
                "perpetrator_drug": "fluconazole",
                "affected_drug": "abrocitinib",
                "endpoint": endpoint,
                "analyte_scope": "combined_unbound_abrocitinib_active_metabolites",
                "outcome_value": value,
                "outcome_unit": "fold",
                "direction": "increased",
                "concomitant_drug": "Strong CYP2C19 inhibitor: Fluconazole",
                "setid": setid,
                "source_url": "https://example.invalid/" + setid,
            },
            "queried_label_role": "perpetrator",
        }

    def test_explicit_pair_pk_is_attributed(self):
        result = attribute_pairwise_dailymed_evidence(
            {}, "abrocitinib", "fluconazole",
            clinical_pk_evidence={"status": "found", "records": [self._pk_record()]},
        )
        pk = result["clinical_pk_evidence"]
        self.assertEqual(pk["category_counts"], {"pair_specific_clinical_pk": 1})
        self.assertTrue(pk["evidence"][0]["partner_name_match"])
        self.assertEqual(pk["evidence"][0]["endpoint"], "aucinf,u")
        self.assertEqual(pk["pairwise_conclusion"] if "pairwise_conclusion" in pk else result["pairwise_conclusion"], "not_established")

    def test_pk_with_unmatched_pair_is_not_attributed(self):
        record = self._pk_record()
        record["evidence"]["perpetrator_drug"] = "itraconazole"
        result = attribute_pairwise_dailymed_evidence(
            {}, "abrocitinib", "fluconazole",
            clinical_pk_evidence={"status": "found", "records": [record]},
        )
        self.assertEqual(
            result["clinical_pk_evidence"]["category_counts"],
            {"pk_record_not_pair_attributed": 1},
        )

    def test_missing_pk_evidence_preserves_status(self):
        result = attribute_pairwise_dailymed_evidence(
            {}, "abrocitinib", "fluconazole",
            clinical_pk_evidence={"status": "no_matching_structured_pk_evidence", "records": []},
        )
        self.assertEqual(
            result["clinical_pk_evidence"]["status"],
            "no_matching_structured_pk_evidence",
        )
        self.assertEqual(result["clinical_pk_evidence"]["records_classified"], 0)

    def test_aliases_are_respected_for_pair_fields(self):
        record = self._pk_record()
        record["evidence"]["affected_drug"] = "CIBINQO"
        result = attribute_pairwise_dailymed_evidence(
            {}, "abrocitinib", "fluconazole",
            aliases={"fluconazole": ["Diflucan"], "abrocitinib": ["CIBINQO"]},
            clinical_pk_evidence={"status": "found", "records": [record]},
        )
        self.assertEqual(
            result["clinical_pk_evidence"]["category_counts"],
            {"pair_specific_clinical_pk": 1},
        )

    def test_duplicate_measurements_are_grouped_without_deletion(self):
        records = [self._pk_record(setid="v1"), self._pk_record(setid="v2")]
        payload = {"records": records}
        _annotate_pk_duplicate_evidence(payload)
        self.assertEqual(len(payload["records"]), 2)
        self.assertEqual(records[0]["duplicate_group_id"], records[1]["duplicate_group_id"])
        self.assertEqual(records[0]["duplicate_record_count"], 2)
        self.assertNotEqual(
            records[0]["evidence"]["setid"],
            records[1]["evidence"]["setid"],
        )

    def test_distinct_pk_endpoints_are_not_grouped(self):
        records = [
            self._pk_record(endpoint="cmax,u", value=1.23, setid="v1"),
            self._pk_record(endpoint="aucinf,u", value=2.55, setid="v2"),
        ]
        payload = {"records": records}
        _annotate_pk_duplicate_evidence(payload)
        self.assertNotIn("duplicate_group_id", records[0])
        self.assertNotIn("duplicate_group_id", records[1])


if __name__ == "__main__":
    unittest.main()
