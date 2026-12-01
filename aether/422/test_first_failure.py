import copy,json,unittest
import first_failure as m
class Triage422(unittest.TestCase):
 def setUp(self):
  self.report={**m.HOLD,'classification':'MATRIX_PHASES_RECONCILED_HOLD','run_id':421001,'run_attempt':1,'phases':[{'phase':p,'classification':m.PASS} for p in range(405,418)],'correlated_passes':13,'all_correlated_pass':True}
  self.job={'id':885,'run_id':421001,'run_attempt':1,'name':'historical-matrix (409)','conclusion':'failure','steps':[{'name':'checkout','conclusion':'success'},{'name':'Run original source-pinned historical phase','number':2,'conclusion':'failure'}]}
 def failphase(self,phase=409,status='HOSTED_PHASE_NONPASS_CORRELATED_HOLD'):
  self.report['phases'][phase-405]={'phase':phase,'classification':status,'job_id':885}
  self.report['correlated_passes']=12;self.report['all_correlated_pass']=False
 def transport(self,url):return json.dumps(self.job).encode()
 def test_all_reported_pass_is_not_authority(self):
  r=m.assess(self.report);self.assertEqual(r['classification'],'ALL_THIRTEEN_REPORTED_CORRELATED_HOLD');self.assertFalse(r['trusted_timestamp_verified'])
 def test_first_nonpass_selected(self):
  self.failphase();r=m.assess(self.report,self.transport);self.assertEqual(r['phase'],409);self.assertEqual(r['first_nonpassing_step']['number'],2)
 def test_missing_job_not_failure(self):
  self.failphase(status='JOB_NOT_OBSERVED_HOLD');r=m.assess(self.report);self.assertEqual(r['diagnosis'],'EVIDENCE_OR_EXECUTION_UNAVAILABLE_NOT_TEST_FAILURE')
 def test_missing_artifact_not_failure(self):
  self.failphase(status='ARTIFACT_NOT_OBSERVED_HOLD');self.assertEqual(m.assess(self.report)['classification'],'FIRST_UNRESOLVED_PHASE_HOLD')
 def test_expired_artifact_not_failure(self):
  self.failphase(status='ARTIFACT_EXPIRED_HOLD');self.assertIn('UNAVAILABLE',m.assess(self.report)['diagnosis'])
 def test_mismatched_job_rejected(self):
  self.failphase();self.job['run_id']=22;self.assertEqual(m.assess(self.report,self.transport)['classification'],'AETHER422_TRIAGE_QUARANTINE_HOLD')
 def test_mismatched_phase_rejected(self):
  self.failphase();self.job['name']='historical-matrix (408)';self.assertEqual(m.assess(self.report,self.transport)['classification'],'AETHER422_TRIAGE_QUARANTINE_HOLD')
 def test_no_named_failure_remains_unknown(self):
  self.failphase();self.job['steps']=[{'name':'setup','conclusion':'success'}];self.assertEqual(m.assess(self.report,self.transport)['diagnosis'],'NONPASS_WITHOUT_NAMED_FAILURE_HOLD')
 def test_forged_pass_count(self):
  self.report['correlated_passes']=12;self.assertEqual(m.assess(self.report)['classification'],'AETHER422_TRIAGE_QUARANTINE_HOLD')
 def test_duplicate_phases(self):
  self.report['phases'][1]['phase']=405;self.assertEqual(m.assess(self.report)['classification'],'AETHER422_TRIAGE_QUARANTINE_HOLD')
 def test_bad_authority(self):
  self.report['physical_act_allowed']=True;self.assertEqual(m.assess(self.report)['classification'],'AETHER422_TRIAGE_QUARANTINE_HOLD')
 def test_unavailable_matrix(self):
  self.report['classification']='MATRIX_RUN_NOT_OBSERVED_HOLD';self.assertEqual(m.assess(self.report)['classification'],'MATRIX_SOURCE_UNAVAILABLE_HOLD')
 def test_unknown_class_rejected(self):
  self.report['phases'][0]['classification']='PASS';self.assertEqual(m.assess(self.report)['classification'],'AETHER422_TRIAGE_QUARANTINE_HOLD')
 def test_foreign_api_rejected(self):
  with self.assertRaisesRegex(ValueError,'URL_DENIED'):m.api_json('https://evil.example',self.transport)
 def test_nonpass_wrong_job_conclusion(self):
  self.failphase();self.job['conclusion']='success';self.assertEqual(m.assess(self.report,self.transport)['classification'],'AETHER422_TRIAGE_QUARANTINE_HOLD')
 def test_first_unresolved_not_last(self):
  self.failphase(409);self.report['phases'][10]['classification']='JOB_NOT_OBSERVED_HOLD';self.report['correlated_passes']=11;self.assertEqual(m.assess(self.report,self.transport)['phase'],409)
if __name__=='__main__':unittest.main()
