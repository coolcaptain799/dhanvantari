import unittest

from database.drug_record import DrugRecord
from engine.aggregator import _populate_pubchem_physicochemical


class PubChemPhysicochemicalIntegrationTests(unittest.TestCase):

    def setUp(self):
        self.record = DrugRecord()

    def test_all_five_descriptors_are_mapped_with_provenance(self):
        pubchem = {
            "status": "success",
            "source": "PubChem PUG REST",
            "xlogp": 0.5,
            "topological_polar_surface_area": 49.3,
            "hydrogen_bond_donor_count": 2,
            "hydrogen_bond_acceptor_count": 2,
            "rotatable_bond_count": 1,
            "descriptor_metadata": {
                "xlogp": {
                    "source": "PubChem PUG REST",
                    "source_field": "XLogP",
                    "method_type": "computed_descriptor",
                },
                "topological_polar_surface_area": {
                    "source": "PubChem PUG REST",
                    "source_field": "TPSA",
                    "method_type": "computed_descriptor",
                },
                "hydrogen_bond_donor_count": {
                    "source": "PubChem PUG REST",
                    "source_field": "HBondDonorCount",
                    "method_type": "structure_derived_descriptor",
                },
                "hydrogen_bond_acceptor_count": {
                    "source": "PubChem PUG REST",
                    "source_field": "HBondAcceptorCount",
                    "method_type": "structure_derived_descriptor",
                },
                "rotatable_bond_count": {
                    "source": "PubChem PUG REST",
                    "source_field": "RotatableBondCount",
                    "method_type": "structure_derived_descriptor",
                },
            },
        }

        _populate_pubchem_physicochemical(self.record, pubchem)

        properties = self.record.physicochemical_properties

        self.assertEqual(properties["logp"], 0.5)
        self.assertEqual(properties["topological_polar_surface_area"], 49.3)
        self.assertEqual(properties["hydrogen_bond_donors"], 2)
        self.assertEqual(properties["hydrogen_bond_acceptors"], 2)
        self.assertEqual(properties["rotatable_bond_count"], 1)
        self.assertEqual(properties["data_status"], "available")

        metadata = properties["descriptor_metadata"]
        self.assertEqual(metadata["logp"]["source_field"], "XLogP")
        self.assertEqual(
            metadata["topological_polar_surface_area"]["source_field"],
            "TPSA",
        )
        self.assertEqual(
            metadata["hydrogen_bond_donors"]["method_type"],
            "structure_derived_descriptor",
        )
        self.assertEqual(
            metadata["hydrogen_bond_acceptors"]["source_field"],
            "HBondAcceptorCount",
        )
        self.assertEqual(
            metadata["rotatable_bond_count"]["source_field"],
            "RotatableBondCount",
        )

    def test_partial_descriptor_result_is_marked_partially_assessed(self):
        pubchem = {
            "status": "partial_success",
            "xlogp": 0.5,
            "descriptor_metadata": {
                "xlogp": {
                    "source": "PubChem PUG REST",
                    "source_field": "XLogP",
                    "method_type": "computed_descriptor",
                }
            },
        }

        _populate_pubchem_physicochemical(self.record, pubchem)

        properties = self.record.physicochemical_properties
        self.assertEqual(properties["logp"], 0.5)
        self.assertEqual(properties["data_status"], "partially_assessed")
        self.assertIsNone(properties["topological_polar_surface_area"])

    def test_existing_descriptor_values_are_not_overwritten(self):
        self.record.physicochemical_properties["logp"] = 1.25
        self.record.physicochemical_properties["descriptor_metadata"] = {
            "logp": {
                "source": "Existing validated source",
                "source_field": "existing_logp",
                "method_type": "experimental",
            }
        }

        _populate_pubchem_physicochemical(
            self.record,
            {"status": "success", "xlogp": 0.5},
        )

        properties = self.record.physicochemical_properties
        self.assertEqual(properties["logp"], 1.25)
        self.assertEqual(
            properties["descriptor_metadata"]["logp"]["source"],
            "Existing validated source",
        )

    def test_failed_or_invalid_pubchem_result_does_not_change_record(self):
        original = dict(self.record.physicochemical_properties)

        _populate_pubchem_physicochemical(
            self.record,
            {"status": "error", "xlogp": 0.5},
        )
        self.assertEqual(self.record.physicochemical_properties, original)

        _populate_pubchem_physicochemical(self.record, None)
        self.assertEqual(self.record.physicochemical_properties, original)

    def test_zero_is_a_valid_descriptor_value(self):
        _populate_pubchem_physicochemical(
            self.record,
            {
                "status": "success",
                "xlogp": 0,
                "topological_polar_surface_area": 0,
                "hydrogen_bond_donor_count": 0,
                "hydrogen_bond_acceptor_count": 0,
                "rotatable_bond_count": 0,
            },
        )

        properties = self.record.physicochemical_properties
        self.assertEqual(properties["logp"], 0)
        self.assertEqual(properties["topological_polar_surface_area"], 0)
        self.assertEqual(properties["hydrogen_bond_donors"], 0)
        self.assertEqual(properties["hydrogen_bond_acceptors"], 0)
        self.assertEqual(properties["rotatable_bond_count"], 0)
        self.assertEqual(properties["data_status"], "available")


if __name__ == "__main__":
    unittest.main()