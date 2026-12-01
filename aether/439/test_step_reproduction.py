import copy
import tempfile
import unittest
from pathlib import Path
import step_reproduction as m

class TestAether439(unittest.TestCase):
    def setUp(self):
        self.direct={**m.HOLD,'classification':'ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD'}
        self.raw=m.BEGIN+b'FAIL: test_one (suite.Case)\n'+m.END
        self.log={**m.HOLD,'classification':'ORIGINAL_TEST_STEP_LOG_BYTES_OBSERVED_HOLD',
                  'received_whole_job_log_sha256':m.sha(self.raw),
                  'received_whole_job_log_bytes':len(self.raw)}
        self.local={**m.HOLD,'classification':'FROZEN_434_LOCAL_REPLAY_OBSERVED_HOLD',
                    'exit_code':1,'failure_identifiers':[('FAIL','test_one','suite.Case')]}
    def test_isolated_identical_failure_identity(self):
        x=m.assess(self.direct,self.log,self.raw,self.local)
        self.assertEqual(x['classification'],'FAILED_CASE_IDENTITIES_MATCH_ONLY_HOLD')
        self.assertFalse(x['algorithmic_cause_verified'])
    def test_no_legacy_marker_assumptions(self):
        x=m.assess(self.direct,self.log,b'FAIL: test_one (suite.Case)\n',self.local)
        self.assertEqual(x['classification'],'STEP_ISOLATION_QUARANTINE_HOLD')
    def test_no_log(self):
        self.assertEqual(m.assess(self.direct,self.log,None,self.local)['classification'],
                         'ORIGINAL_LOG_BYTES_UNOBSERVED_HOLD')
    def test_local_tests_pass(self):
        self.local['exit_code']=0
        self.assertEqual(m.assess(self.direct,self.log,self.raw,self.local)['classification'],
                         'PINNED_LOCAL_TESTS_PASS_NO_FAILURE_REPRODUCED_HOLD')
    def test_different_test_case(self):
        self.local['failure_identifiers']=[('FAIL','test_two','suite.Case')]
        self.assertEqual(m.assess(self.direct,self.log,self.raw,self.local)['classification'],
                         'FAILED_CASE_IDENTITIES_DIVERGED_HOLD')
    def test_changed_job_log_digest(self):
        self.log['received_whole_job_log_sha256']='f'*64
        self.assertEqual(m.assess(self.direct,self.log,self.raw,self.local)['classification'],
                         'STEP_ISOLATION_QUARANTINE_HOLD')
    def test_reversed_markers(self):
        self.raw=m.END+b'x'+m.BEGIN
        self.log['received_whole_job_log_sha256']=m.sha(self.raw)
        self.log['received_whole_job_log_bytes']=len(self.raw)
        self.assertEqual(m.assess(self.direct,self.log,self.raw,self.local)['classification'],
                         'STEP_ISOLATION_QUARANTINE_HOLD')
    def test_duplicate_markers(self):
        self.raw=m.BEGIN+m.BEGIN+b'x'+m.END
        self.log['received_whole_job_log_sha256']=m.sha(self.raw)
        self.log['received_whole_job_log_bytes']=len(self.raw)
        self.assertEqual(m.assess(self.direct,self.log,self.raw,self.local)['classification'],
                         'STEP_ISOLATION_QUARANTINE_HOLD')
    def test_forged_authority(self):
        self.direct['physical_act_allowed']=True
        self.assertEqual(m.assess(self.direct,self.log,self.raw,self.local)['classification'],
                         'SOURCE_AUTHORITY_FORK_HOLD')
    def test_wrong_first_step(self):
        self.log['classification']='ORIGINAL_ACQUISITION_STEP_LOG_BYTES_OBSERVED_HOLD'
        self.assertEqual(m.assess(self.direct,self.log,self.raw,self.local)['classification'],
                         'ORIGINAL_TEST_STEP_NOT_FAILED_HOLD')
    def test_no_local_replay(self):
        self.local['classification']='FROZEN_434_SOURCE_UNAVAILABLE_HOLD'
        self.assertEqual(m.assess(self.direct,self.log,self.raw,self.local)['classification'],
                         'FROZEN_LOCAL_REPLAY_NOT_OBSERVED_HOLD')
    def test_missing_pinned_source(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(m.replay(t)['classification'],'FROZEN_434_SOURCE_UNAVAILABLE_HOLD')
    def test_changed_pinned_source(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'aether'/'434';p.mkdir(parents=True)
            for name in m.SOURCE_BLOBS:(p/name).write_bytes(b'altered')
            self.assertEqual(m.replay(t)['classification'],'FROZEN_434_SOURCE_CHANGED_HOLD')
    def test_reject_oversize_original(self):
        huge=b'A'*(m.MAX_LOG+1)
        self.assertEqual(m.assess(self.direct,self.log,huge,self.local)['classification'],
                         'STEP_ISOLATION_QUARANTINE_HOLD')
    def test_canonical_hash_deterministic(self):
        self.assertEqual(m.sha(self.raw),m.sha(bytes(self.raw)))
    def test_nonexistent_original_direct(self):
        self.direct['classification']='DIRECT_ORIGINAL_API_NOT_OBSERVED_HOLD'
        self.assertEqual(m.assess(self.direct,self.log,self.raw,self.local)['classification'],
                         'ORIGINAL_DIRECT_RECHECK_UNOBSERVED_HOLD')

if __name__=='__main__':unittest.main()
