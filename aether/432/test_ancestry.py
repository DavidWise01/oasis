import copy
import unittest
from ancestry import reconcile, HOLD


def specimen(phase):
    return {**HOLD, 'classification':'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD', 'phase':phase,
            'run_id':200+int(phase), 'run_attempt':1, 'job_id':300+int(phase),
            'artifact_id':400+int(phase), 'zip_sha256':'a'*64, 'member_sha256':'b'*64,
            'source_job_report_classification':'HOSTED_RUNTIME_JOB_ARTIFACT_CORRELATED_HOLD'}

class Ancestry432(unittest.TestCase):
    def setUp(self): self.a,self.b=specimen('427'),specimen('428')
    def test_valid_two_bytes_but_unlinked(self):
        x=reconcile(self.a,self.b); self.assertEqual(x['classification'],'BOTH_ORIGINAL_ARTIFACTS_OBSERVED_LINK_UNPROVEN_HOLD');self.assertFalse(x['ancestry_link_verified'])
    def test_missing_upstream(self):
        self.a['classification']='SOURCE_RUN_NOT_OBSERVED_HOLD';self.assertEqual(reconcile(self.a,self.b)['classification'],'ORIGINAL_BYTES_NOT_BOTH_OBSERVED_HOLD')
    def test_missing_downstream(self):
        self.b['classification']='SOURCE_ARTIFACT_BYTES_NOT_OBSERVED_HOLD';self.assertEqual(reconcile(self.a,self.b)['classification'],'ORIGINAL_BYTES_NOT_BOTH_OBSERVED_HOLD')
    def test_wrong_order(self):
        self.assertEqual(reconcile(self.b,self.a)['classification'],'PHASE_ORDER_FORK_HOLD')
    def test_forged_custody(self):
        self.a['independent_custody_verified']=True;self.assertEqual(reconcile(self.a,self.b)['classification'],'AUTHORITY_FORK_HOLD')
    def test_downstream_unobserved_source(self):
        self.b['source_job_report_classification']='SOURCE_RUN_NOT_OBSERVED_HOLD';self.assertEqual(reconcile(self.a,self.b)['classification'],'DOWNSTREAM_REPORT_NOT_QUALIFIED_HOLD')
    def test_false_digest(self):
        self.a['zip_sha256']='no';self.assertEqual(reconcile(self.a,self.b)['classification'],'ORIGINAL_HASH_UNQUALIFIED_HOLD')
    def test_bad_identifier(self):
        self.a['run_id']=False;self.assertEqual(reconcile(self.a,self.b)['classification'],'ORIGINAL_IDENTITY_UNQUALIFIED_HOLD')
    def test_deterministic_joint_digest(self):
        self.assertEqual(reconcile(self.a,self.b)['joint_receipt_sha256'],reconcile(copy.deepcopy(self.a),copy.deepcopy(self.b))['joint_receipt_sha256'])
    def test_no_finality(self): self.assertFalse(reconcile(self.a,self.b)['historical_finality_verified'])

if __name__=='__main__':unittest.main()
