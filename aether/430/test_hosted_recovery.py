import copy
import unittest
import hosted_recovery as m

class Recovery430(unittest.TestCase):
    def setUp(self):
        self.registration = {**m.HOLD, 'schema':'AETHER-429/registration-v1',
          'actual_run_observed':True, 'targets':[
             {'phase':'427','classification':'EXACT_COMMIT_RUN_OBSERVED_HOLD',
              'run_id':42700, 'run_attempt':1},
             {'phase':'428','classification':'WORKFLOW_REGISTERED_NO_RUN_OBSERVED_HOLD'}]}
        self.jobsets = {'427':[{'id':777,'name':'runtime-fingerprint',
                                 'run_id':42700,'run_attempt':1,
                                 'status':'completed','conclusion':'success'}]}
        self.artifactsets = {'427':[{'id':888,'name':'aether427-prospective-runtime-hold',
                         'workflow_run':{'id':42700},'expired':False}]}
    def test_metadata_admitted_but_not_bytes(self):
        x=m.assess(self.registration,self.jobsets,self.artifactsets)
        self.assertEqual(x['targets'][0]['classification'],'JOB_AND_ARTIFACT_METADATA_OBSERVED_HOLD')
        self.assertFalse(x['hosted_artifact_bytes_verified'])
    def test_missing_registration(self):
        self.assertEqual(m.assess({})['classification'],'AETHER430_EVIDENCE_QUARANTINE_HOLD')
    def test_missing_jobset(self):
        self.assertEqual(m.assess(self.registration)['targets'][0]['classification'],'JOB_LIST_UNOBSERVED_HOLD')
    def test_missing_job(self):
        self.assertEqual(m.assess(self.registration,{'427':[]})['targets'][0]['classification'],'SOURCE_JOB_UNOBSERVED_HOLD')
    def test_incomplete_job(self):
        self.jobsets['427'][0]['status']='queued'
        self.assertEqual(m.assess(self.registration,self.jobsets)['targets'][0]['classification'],'JOB_INCOMPLETE_HOLD')
    def test_missing_artifact(self):
        self.assertEqual(m.assess(self.registration,self.jobsets,{'427':[]})['targets'][0]['classification'],'SOURCE_ARTIFACT_UNOBSERVED_HOLD')
    def test_expired_artifact(self):
        self.artifactsets['427'][0]['expired']=True
        self.assertEqual(m.assess(self.registration,self.jobsets,self.artifactsets)['targets'][0]['classification'],'ARTIFACT_EXPIRED_HOLD')
    def test_duplicate_job_quarantined(self):
        self.jobsets['427'].append(copy.copy(self.jobsets['427'][0]))
        self.assertEqual(m.assess(self.registration,self.jobsets)['classification'],'AETHER430_EVIDENCE_QUARANTINE_HOLD')
    def test_run_fork_quarantined(self):
        self.jobsets['427'][0]['run_id']=123
        self.assertEqual(m.assess(self.registration,self.jobsets)['classification'],'AETHER430_EVIDENCE_QUARANTINE_HOLD')
    def test_artifact_fork_quarantined(self):
        self.artifactsets['427'][0]['workflow_run']['id']=123
        self.assertEqual(m.assess(self.registration,self.jobsets,self.artifactsets)['classification'],'AETHER430_EVIDENCE_QUARANTINE_HOLD')
    def test_false_run_summary_quarantined(self):
        self.registration['actual_run_observed']=False
        self.assertEqual(m.assess(self.registration)['classification'],'AETHER430_EVIDENCE_QUARANTINE_HOLD')
    def test_authority_fork_quarantined(self):
        self.registration['physical_act_allowed']=True
        self.assertEqual(m.assess(self.registration)['classification'],'AETHER430_EVIDENCE_QUARANTINE_HOLD')
    def test_no_original_run_not_failure(self):
        x=m.assess(self.registration,self.jobsets,self.artifactsets)
        self.assertEqual(x['targets'][1]['classification'],'SOURCE_RUN_UNOBSERVED_HOLD')
    def test_no_finality(self):
        x=m.assess(self.registration,self.jobsets,self.artifactsets)
        self.assertFalse(x['historical_finality_verified'])

if __name__=='__main__': unittest.main()
