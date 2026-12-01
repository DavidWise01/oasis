import json
import unittest
from unittest.mock import Mock
import job_log as q

class Phase423(unittest.TestCase):
    def setUp(self):
        self.receipt = {**q.HOLD, 'classification':'FIRST_UNRESOLVED_JOB_TRIAGED_HOLD',
            'diagnosis':'OBSERVED_FAILING_STEP_REQUIRES_LOG_REPLAY','phase':409,
            'source_run_id':42123,'source_run_attempt':2,'job_id':911,
            'first_nonpassing_step':{'name':'Run original source-pinned historical phase',
                                      'number':2,'conclusion':'failure'}}
        self.job={'id':911,'run_id':42123,'run_attempt':2,'name':'historical-matrix (409)',
                  'status':'completed','conclusion':'failure',
                  'steps':[{'name':'Checkout','number':1,'conclusion':'success'},
                           {'name':'Run original source-pinned historical phase',
                            'number':2,'conclusion':'failure'}]}
    def meta(self,url):return json.dumps(self.job).encode()
    def log(self,url):return b'Job began\nERROR: upstream fixture failed\nJob completed\n'
    def assess(self):return q.assess(self.receipt,self.meta,self.log)
    def test_valid_complete_log_still_hold(self):
        r=self.assess()
        self.assertEqual(r['classification'],'COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD')
        self.assertFalse(r['failure_reproduced'])
    def test_exact_sha(self):
        self.assertEqual(self.assess()['complete_received_log_sha256'],q.digest(self.log(None)))
    def test_no_source_run(self):
        self.receipt['classification']='MATRIX_RECEIPT_NOT_OBSERVED_HOLD'
        self.assertEqual(self.assess()['classification'],'SOURCE_JOB_NOT_OBSERVED_HOLD')
    def test_source_without_confirmed_step(self):
        self.receipt['diagnosis']='NONPASS_WITHOUT_NAMED_FAILURE_HOLD'
        self.assertEqual(self.assess()['classification'],'AETHER423_LOG_QUARANTINE_HOLD')
    def test_wrong_run(self):
        self.job['run_id']=4
        self.assertEqual(self.assess()['classification'],'AETHER423_LOG_QUARANTINE_HOLD')
    def test_wrong_attempt(self):
        self.job['run_attempt']=1
        self.assertEqual(self.assess()['classification'],'AETHER423_LOG_QUARANTINE_HOLD')
    def test_wrong_phase_job(self):
        self.job['name']='historical-matrix (408)'
        self.assertEqual(self.assess()['classification'],'AETHER423_LOG_QUARANTINE_HOLD')
    def test_failed_step_mismatch(self):
        self.receipt['first_nonpassing_step']['number']=1
        self.assertEqual(self.assess()['classification'],'AETHER423_LOG_QUARANTINE_HOLD')
    def test_no_failed_step(self):
        self.job['steps'][-1]['conclusion']='success'
        self.assertEqual(self.assess()['classification'],'AETHER423_LOG_QUARANTINE_HOLD')
    def test_success_job_not_failure(self):
        self.job['conclusion']='success'
        self.assertEqual(self.assess()['classification'],'AETHER423_LOG_QUARANTINE_HOLD')
    def test_empty_log_quarantined(self):
        self.assertEqual(q.assess(self.receipt,self.meta,lambda _:b'')['classification'],
                         'AETHER423_LOG_QUARANTINE_HOLD')
    def test_overlarge_log_quarantined(self):
        self.assertEqual(q.assess(self.receipt,self.meta,lambda _:b'x'*(q.MAX_LOG+1))['classification'],
                         'AETHER423_LOG_QUARANTINE_HOLD')
    def test_garbled_job_metadata(self):
        self.assertEqual(q.assess(self.receipt,lambda _:b'invalid',self.log)['classification'],
                         'AETHER423_LOG_QUARANTINE_HOLD')
    def test_forged_authority(self):
        self.receipt['physical_act_allowed']=True
        self.assertEqual(self.assess()['classification'],'AETHER423_LOG_QUARANTINE_HOLD')
    def test_foreign_url_forbidden(self):
        with self.assertRaisesRegex(ValueError,'API_URL_NOT_ALLOWED'):
            q.fetch('https://attacker.invalid/',self.log)
    def test_no_trusted_time(self):
        r=self.assess()
        self.assertFalse(r['trusted_timestamp_verified'])
        self.assertFalse(r['historical_finality_verified'])

if __name__=='__main__':unittest.main()
