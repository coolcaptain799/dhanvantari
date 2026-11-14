import unittest
from engine.medication_evidence_quality import assess_medication_evidence_quality, MedicationEvidenceQualityError
from engine.medication_monitoring import assess_medication_monitoring, MedicationMonitoringError
from engine.clinical_workflow_traceability import build_clinical_workflow, ClinicalWorkflowError

MED={'medication_id':'m1','active_ingredient':'sample','route':'oral','dosage_form':'tablet','status':'active','evidence_ids':['ev1']}
EV={'evidence_id':'ev1','source':'DailyMed','source_type':'label','record_date':'2026-01-01','status':'current','scope':'ingredient','text':'label statement'}
MON={'monitoring_id':'mon1','medication_id':'m1','parameter':'parameter supplied by clinician','instruction':'follow supplied protocol','evidence_id':'ev1','due_date':'2026-12-01','status':'planned','source':'clinician_defined'}

class EvidenceQualityTests(unittest.TestCase):
 def test_complete_evidence_metadata(self): self.assertEqual(assess_medication_evidence_quality([MED],[EV],'2026-11-01')['finding_count'],0)
 def test_missing_medication_evidence(self): self.assertEqual(assess_medication_evidence_quality([{**MED,'evidence_ids':[]}],[],'2026-11-01')['findings'][0]['code'],'MEDICATION_WITHOUT_LINKED_EVIDENCE')
 def test_missing_referenced_evidence(self): self.assertIn('REFERENCED_EVIDENCE_NOT_SUPPLIED',[x['code'] for x in assess_medication_evidence_quality([MED],[],'2026-11-01')['findings']])
 def test_source_metadata_incomplete(self): self.assertIn('EVIDENCE_SOURCE_METADATA_INCOMPLETE',[x['code'] for x in assess_medication_evidence_quality([MED],[{**EV,'source':''}],'2026-11-01')['findings']])
 def test_scope_missing(self): self.assertIn('EVIDENCE_SCOPE_NOT_DECLARED',[x['code'] for x in assess_medication_evidence_quality([MED],[{**EV,'scope':''}],'2026-11-01')['findings']])
 def test_superseded_evidence_flagged(self): self.assertIn('EVIDENCE_STATUS_REQUIRES_REVIEW',[x['code'] for x in assess_medication_evidence_quality([MED],[{**EV,'status':'superseded'}],'2026-11-01')['findings']])
 def test_unlinked_record_information(self): self.assertIn('UNLINKED_EVIDENCE_RECORD',[x['code'] for x in assess_medication_evidence_quality([MED],[EV,{**EV,'evidence_id':'ev2'}],'2026-11-01')['findings']])
 def test_duplicate_evidence_ids_rejected(self):
  with self.assertRaises(MedicationEvidenceQualityError): assess_medication_evidence_quality([MED],[EV,EV],'2026-11-01')
 def test_unknown_evidence_key_rejected(self):
  with self.assertRaises(MedicationEvidenceQualityError): assess_medication_evidence_quality([MED],[{**EV,'patient_id':'x'}],'2026-11-01')
 def test_evidence_limit(self):
  with self.assertRaises(MedicationEvidenceQualityError): assess_medication_evidence_quality([MED],[EV]*501,'2026-11-01')
 def test_fingerprint_stable(self): self.assertEqual(assess_medication_evidence_quality([MED],[EV],'2026-11-01')['assessment_fingerprint'],assess_medication_evidence_quality([MED],[EV],'2026-11-01')['assessment_fingerprint'])
 def test_absence_not_clearance(self): self.assertIn('Missing evidence is not evidence',[x for x in assess_medication_evidence_quality([MED],[],'2026-11-01')['limitations'] if x.startswith('Missing evidence')][0])

class MonitoringTests(unittest.TestCase):
 def test_future_item_not_due(self): self.assertEqual(assess_medication_monitoring([MON],'2026-11-01',['m1'])['finding_count'],0)
 def test_due_item_flagged(self): self.assertIn('MONITORING_ITEM_DUE_OR_OVERDUE',[x['code'] for x in assess_medication_monitoring([{**MON,'due_date':'2026-10-01'}],'2026-11-01',['m1'])['findings']])
 def test_completed_item_not_due(self): self.assertNotIn('MONITORING_ITEM_DUE_OR_OVERDUE',[x['code'] for x in assess_medication_monitoring([{**MON,'due_date':'2026-10-01','status':'completed','completed_date':'2026-10-02'}],'2026-11-01',['m1'])['findings']])
 def test_unknown_medication_reference(self): self.assertIn('MONITORING_REFERENCES_UNKNOWN_MEDICATION',[x['code'] for x in assess_medication_monitoring([MON],'2026-11-01',['other'])['findings']])
 def test_missing_source_flagged(self): self.assertIn('MONITORING_SOURCE_NOT_DECLARED',[x['code'] for x in assess_medication_monitoring([{**MON,'source':''}],'2026-11-01',['m1'])['findings']])
 def test_completed_requires_date(self):
  with self.assertRaises(MedicationMonitoringError): assess_medication_monitoring([{**MON,'status':'completed'}],'2026-11-01')
 def test_date_requires_completed_status(self):
  with self.assertRaises(MedicationMonitoringError): assess_medication_monitoring([{**MON,'completed_date':'2026-10-01'}],'2026-11-01')
 def test_bad_date_rejected(self):
  with self.assertRaises(MedicationMonitoringError): assess_medication_monitoring([{**MON,'due_date':'2026-02-30'}],'2026-11-01')
 def test_duplicate_ids_rejected(self):
  with self.assertRaises(MedicationMonitoringError): assess_medication_monitoring([MON,MON],'2026-11-01')
 def test_unknown_field_rejected(self):
  with self.assertRaises(MedicationMonitoringError): assess_medication_monitoring([{**MON,'patient_id':'x'}],'2026-11-01')
 def test_limit(self):
  with self.assertRaises(MedicationMonitoringError): assess_medication_monitoring([MON]*301,'2026-11-01')
 def test_fingerprint_stable(self): self.assertEqual(assess_medication_monitoring([MON],'2026-11-01',['m1'])['assessment_fingerprint'],assess_medication_monitoring([MON],'2026-11-01',['m1'])['assessment_fingerprint'])

class WorkflowTests(unittest.TestCase):
 def test_integrates_all_sections(self):
  r=build_clinical_workflow([MED],[EV],[MON],'2026-11-01'); self.assertEqual(set(r['sections']),{'medication_reconciliation','evidence_quality','monitoring_follow_up'})
 def test_review_required_on_due_monitoring(self):
  r=build_clinical_workflow([MED],[EV],[{**MON,'due_date':'2026-10-01'}],'2026-11-01'); self.assertEqual(r['workflow_outcome'],'review_required')
 def test_status_validation(self):
  with self.assertRaises(ClinicalWorkflowError): build_clinical_workflow([MED],[EV],[MON],'2026-11-01',review_status='approved')
 def test_notes_limit(self):
  with self.assertRaises(ClinicalWorkflowError): build_clinical_workflow([MED],[EV],[MON],'2026-11-01',decision_notes='x'*2001)
 def test_workflow_fingerprint_stable(self): self.assertEqual(build_clinical_workflow([MED],[EV],[MON],'2026-11-01')['workflow_fingerprint'],build_clinical_workflow([MED],[EV],[MON],'2026-11-01')['workflow_fingerprint'])
 def test_no_persistence(self): self.assertEqual(build_clinical_workflow([MED],[EV],[MON],'2026-11-01')['persistence'],'not_persisted')
 def test_audit_event_not_claiming_review(self): self.assertEqual(build_clinical_workflow([MED],[EV],[MON],'2026-11-01')['audit_events'][0]['status'],'not_persisted')

if __name__=='__main__': unittest.main()
