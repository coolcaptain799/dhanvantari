import unittest
from copy import deepcopy

from database.drug_record import DrugRecord
from engine.aggregator import _populate_logd_interpretation


def make_observation(value, ph=7.4, method="Shake flask", source_type="Acid",
                     evidence_type="experimental", reference="1"):
    return {
        "value": value,
        "pH": ph,
        "method_type": method,
        "source_type": source_type,
        "evidence_type": evidence_type,
        "reference_raw": reference,
        "source_doi": "10.5281/zenodo.13208946",
        "quality_status": "not_flagged",
        "raw_record": {"logD": str(value), "pH": str(ph)},
    }


class LogDRecordIntegrationTests(unittest.TestCase):

    def test_no_observations_produces_explicit_empty_interpretation(self):
        record = DrugRecord()
        result = _populate_logd_interpretation(record)
        self.assertEqual(result["status"], "no_observations")
        self.assertEqual(
            record.physicochemical_properties["logd_interpretation"]["status"],
            "no_observations",
        )

    def test_interpretation_is_stored_separately_from_observations(self):
        record = DrugRecord()
        observations = [make_observation(1.44), make_observation(1.07, reference="2")]
        record.physicochemical_properties["logd"] = deepcopy(observations)

        result = _populate_logd_interpretation(record)

        self.assertEqual(record.physicochemical_properties["logd"], observations)
        self.assertEqual(
            record.physicochemical_properties["logd_interpretation"],
            result,
        )
        self.assertEqual(result["summary"]["conflicting_group_count"], 1)

    def test_conflicts_are_not_averaged_or_resolved(self):
        record = DrugRecord()
        record.physicochemical_properties["logd"] = [
            make_observation(1.44, reference="1"),
            make_observation(1.07, reference="2"),
        ]

        result = _populate_logd_interpretation(record)
        group = result["groups"][0]

        self.assertEqual(group["recorded_values"], [1.07, 1.44])
        self.assertFalse(result["summary"]["averaging_performed"])
        self.assertFalse(result["summary"]["preferred_value_selected"])

    def test_distinct_ph_and_methods_remain_separate(self):
        record = DrugRecord()
        record.physicochemical_properties["logd"] = [
            make_observation(1.2, ph=6.5, method="Shake flask"),
            make_observation(1.4, ph=7.4, method="Potentiometric"),
        ]

        result = _populate_logd_interpretation(record)
        self.assertEqual(result["summary"]["comparison_group_count"], 2)
        self.assertEqual(result["summary"]["conflicting_group_count"], 0)

    def test_xlogp_and_pka_are_not_modified(self):
        record = DrugRecord()
        record.physicochemical_properties["xlogp"] = 3.5
        record.physicochemical_properties["pka"] = [{"value": 4.5}]
        record.physicochemical_properties["logd"] = [make_observation(1.4)]

        _populate_logd_interpretation(record)

        self.assertEqual(record.physicochemical_properties["xlogp"], 3.5)
        self.assertEqual(
            record.physicochemical_properties["pka"],
            [{"value": 4.5}],
        )

    def test_observations_are_not_mutated(self):
        record = DrugRecord()
        original = [make_observation(1.4)]
        record.physicochemical_properties["logd"] = deepcopy(original)

        _populate_logd_interpretation(record)

        self.assertEqual(record.physicochemical_properties["logd"], original)


if __name__ == "__main__":
    unittest.main()