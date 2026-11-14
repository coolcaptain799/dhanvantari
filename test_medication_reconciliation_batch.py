import unittest
from engine.medication_reconciliation import reconcile_medications, MedicationReconciliationError
from engine.medication_timeline import build_medication_timeline
from engine.patient_medication_safety import assess_patient_medication_safety

M1={'medication_id':'m1','active_ingredient':'example-a','route':'oral','dosage_form':'tablet','status':'active','start_date':'2026-01-01','evidence_ids':['ev1']}
M2={'medication_id':'m2','active_ingredient':'example-a','route':'oral','dosage_form':'capsule','status':'active','start_date':'2026-02-01','evidence_ids':['ev2']}

class TestMedicationReconciliation(unittest.TestCase):
    def test_duplicate_ingredient_detected(self):
        r=reconcile_medications([M1,M2],as_of_date='2026-03-01')
        self.assertEqual(r['finding_count'],1); self.assertEqual(r['findings'][0]['code'],'DUPLICATE_ACTIVE_INGREDIENT')
    def test_stopped_entry_not_duplicate(self):
        r=reconcile_medications([M1,{**M2,'status':'stopped'}],as_of_date='2026-03-01')
        self.assertEqual(r['finding_count'],0)
    def test_active_status_date_mismatch(self):
        r=reconcile_medications([{**M1,'end_date':'2026-02-01'}],as_of_date='2026-03-01')
        self.assertEqual(r['findings'][0]['code'],'ACTIVE_STATUS_DATE_MISMATCH')
    def test_invalid_calendar_date(self):
        with self.assertRaises(MedicationReconciliationError): reconcile_medications([{**M1,'start_date':'2026-02-30'}])
    def test_unknown_field_rejected(self):
        with self.assertRaises(MedicationReconciliationError): reconcile_medications([{**M1,'patient_id':'x'}])
    def test_end_before_start_rejected(self):
        with self.assertRaises(MedicationReconciliationError): reconcile_medications([{**M1,'end_date':'2025-01-01'}])
    def test_fingerprint_deterministic(self):
        self.assertEqual(reconcile_medications([M1],as_of_date='2026-03-01')['reconciliation_fingerprint'],reconcile_medications([M1],as_of_date='2026-03-01')['reconciliation_fingerprint'])
    def test_timeline_overlap(self):
        r=build_medication_timeline([M1,M2],'2026-01-01','2026-03-01')
        self.assertEqual(r['overlap_count'],1)
    def test_timeline_nonoverlap(self):
        r=build_medication_timeline([{**M1,'end_date':'2026-02-28'},{**M2,'start_date':'2026-03-01'}],'2026-01-01','2026-03-31')
        self.assertEqual(r['overlap_count'],0)
    def test_invalid_window(self):
        with self.assertRaises(ValueError): build_medication_timeline([M1],'2026-03-01','2026-01-01')
    def test_unified_assessment_connects_layers(self):
        r=assess_patient_medication_safety([M1,M2],history_window={'start':'2026-01-01','end':'2026-03-01'})
        self.assertEqual(r['assessment_type'],'unified_patient_medication_safety')
        self.assertGreater(r['review_signal_count'],0)
        self.assertEqual(r['persistence'],'not_persisted')
    def test_context_summary_rejects_identifiers(self):
        with self.assertRaises(ValueError): assess_patient_medication_safety([M1],patient_context_summary={'patient_id':'x'})
    def test_empty_safety_evidence_is_not_clearance(self):
        r=assess_patient_medication_safety([M1])
        self.assertIn('not a diagnosis',r['limitations'][0])

if __name__=='__main__': unittest.main()
