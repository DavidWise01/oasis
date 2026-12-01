import unittest
import original_recheck as q

class Original437(unittest.TestCase):
    def setUp(self):
        self.d={**q.HOLD,'classification':'ORIGINAL_FAILED_STEP_OBSERVED_HOLD',
                'run_id':100,'run_attempt':2,'job_id':500,
                'first_nonpassing_step':{'number':3,'name':'Run source', 'conclusion':'failure'}}
        self.r={'id':100,'run_attempt':2,'head_sha':q.ORIGINAL_SHA,
                'path':q.ORIGINAL_PATH,'status':'completed'}
        self.j={'id':500,'run_id':100,'run_attempt':2,'name':q.ORIGINAL_JOB,
                'status':'completed','conclusion':'failure',
                'steps':[{'number':1,'name':'Checkout','conclusion':'success'},
                         {'number':3,'name':'Run source','conclusion':'failure'}]}
    def check(self):return q.compare(self.d,self.r,self.j)
    def test_correlated_failed_step(self):
        self.assertEqual(self.check()['classification'],'ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD')
    def test_missing_direct_run(self):
        self.assertEqual(q.compare(self.d,None,None)['classification'],'DIRECT_ORIGINAL_API_NOT_OBSERVED_HOLD')
    def test_unknown_inner_class(self):
        self.d['classification']='REGISTRATION_TRANSPORT_UNAVAILABLE_HOLD'
        self.assertEqual(self.check()['classification'],'ORIGINAL_CLAIM_NOT_POSITIVE_HOLD')
    def test_wrong_run(self):
        self.r['id']=200
        self.assertEqual(self.check()['classification'],'ORIGINAL_434_METADATA_QUARANTINE_HOLD')
    def test_wrong_attempt(self):
        self.j['run_attempt']=1
        self.assertEqual(self.check()['classification'],'ORIGINAL_434_METADATA_QUARANTINE_HOLD')
    def test_wrong_commit(self):
        self.r['head_sha']='f'*40
        self.assertEqual(self.check()['classification'],'ORIGINAL_434_METADATA_QUARANTINE_HOLD')
    def test_wrong_job_name(self):
        self.j['name']='other'
        self.assertEqual(self.check()['classification'],'ORIGINAL_434_METADATA_QUARANTINE_HOLD')
    def test_wrong_first_failed_step(self):
        self.d['first_nonpassing_step']['number']=2
        self.assertEqual(self.check()['classification'],'ORIGINAL_434_METADATA_QUARANTINE_HOLD')
    def test_forged_authority(self):
        self.d['trusted_timestamp_verified']=True
        self.assertEqual(self.check()['classification'],'DIAGNOSIS_AUTHORITY_FORK_HOLD')
    def test_correlated_success(self):
        self.d['classification']='EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD'
        self.j['conclusion']='success'
        self.assertEqual(self.check()['classification'],'ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD')
    def test_success_claim_wrong_conclusion(self):
        self.d['classification']='EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD'
        self.assertEqual(self.check()['classification'],'ORIGINAL_434_METADATA_QUARANTINE_HOLD')
    def test_no_original_log_claim(self):
        self.assertFalse(self.check()['original_log_bytes_observed'])
    def test_historical_finality_hold(self):
        self.assertFalse(self.check()['historical_finality_verified'])
    def test_bool_run_id_rejected(self):
        self.d['run_id']=True
        self.assertEqual(self.check()['classification'],'ORIGINAL_434_METADATA_QUARANTINE_HOLD')

if __name__=='__main__':unittest.main()
