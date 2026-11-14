"""Regression tests for scientific plausibility gates on PubChem descriptors."""
import math
import unittest

from database.drug_record import DrugRecord
from engine.aggregator import _populate_pubchem_physicochemical


class TestPubChemPhysicochemicalValueValidation(unittest.TestCase):
    def setUp(self):
        self.record = DrugRecord()

    def _map(self, **values):
        payload = {"status": "success", **values}
        _populate_pubchem_physicochemical(self.record, payload)

    def test_non_finite_values_are_not_persisted(self):
        self._map(
            xlogp=float("nan"),
            topological_polar_surface_area=float("inf"),
        )
        props = self.record.physicochemical_properties
        self.assertIsNone(props["xlogp"])
        self.assertIsNone(props["topological_polar_surface_area"])
        self.assertEqual(props["data_status"], "not_assessed")

    def test_negative_surface_area_and_counts_are_rejected(self):
        self._map(
            topological_polar_surface_area=-1.0,
            hydrogen_bond_donor_count=-1,
            hydrogen_bond_acceptor_count=-2,
            rotatable_bond_count=-1,
        )
        props = self.record.physicochemical_properties
        self.assertIsNone(props["topological_polar_surface_area"])
        self.assertIsNone(props["hydrogen_bond_donors"])
        self.assertIsNone(props["hydrogen_bond_acceptors"])
        self.assertIsNone(props["rotatable_bond_count"])
        self.assertEqual(props["data_status"], "not_assessed")

    def test_fractional_counts_and_boolean_descriptors_are_rejected(self):
        self._map(
            hydrogen_bond_donor_count=1.5,
            hydrogen_bond_acceptor_count=True,
            rotatable_bond_count=2.25,
        )
        props = self.record.physicochemical_properties
        self.assertIsNone(props["hydrogen_bond_donors"])
        self.assertIsNone(props["hydrogen_bond_acceptors"])
        self.assertIsNone(props["rotatable_bond_count"])

    def test_negative_xlogp_is_valid_and_preserved(self):
        self._map(xlogp=-0.75)
        props = self.record.physicochemical_properties
        self.assertEqual(props["xlogp"], -0.75)
        self.assertEqual(props["logp"], -0.75)
        self.assertEqual(props["data_status"], "partially_assessed")

    def test_valid_integer_counts_and_zero_values_are_preserved(self):
        self._map(
            xlogp=0.0,
            topological_polar_surface_area=0.0,
            hydrogen_bond_donor_count=0,
            hydrogen_bond_acceptor_count=0,
            rotatable_bond_count=0,
        )
        props = self.record.physicochemical_properties
        self.assertEqual(props["xlogp"], 0.0)
        self.assertEqual(props["topological_polar_surface_area"], 0.0)
        self.assertEqual(props["hydrogen_bond_donors"], 0)
        self.assertEqual(props["hydrogen_bond_acceptors"], 0)
        self.assertEqual(props["rotatable_bond_count"], 0)
        self.assertEqual(props["data_status"], "available")


if __name__ == "__main__":
    unittest.main()
