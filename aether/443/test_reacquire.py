import copy
import unittest
import reacquire as a


class Reacquisition443(unittest.TestCase):
    def setUp(self):
        self.inner = {**a.HOLD, 'classification':'HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD',
                      'source_run_id':440, 'source_run_attempt':1, 'source_job_id':2,
                      'source_artifact_id':3, 'original_job_log_bytes':200,
                      'isolated_replay_bytes':90, 'original_job_log_sha256':'a'*64,
                      'archive_sha256':'b'*64, 'receipt_sha256':'c'*64,
                      'isolated_replay_sha256':'d'*64}
        self.outer = {**a.HOLD, 'classification':'CLAIMED_440_CORRELATION_ARCHIVED_NOT_INDEPENDENTLY_RECHECKED_HOLD',
                      'inner_classification':self.inner['classification'],
                      'distinct_custody_domains':1, 'original_440_bytes_independently_rechecked':False}
        self.fresh = copy.deepcopy(self.inner)
    def check(self): return a.assess(self.outer, self.inner, self.fresh)
    def test_reacquired_equality(self):
        x=self.check();self.assertEqual(x['classification'],'GITHUB_ORIGINAL_440_BYTES_REACQUIRED_AND_MATCHED_HOLD')
    def test_one_custody_domain(self):
        x=self.check();self.assertEqual(x['distinct_custody_domains'],1)
    def test_no_independent_attestation(self):self.assertFalse(self.check()['independent_historical_attestation'])
    def test_missing_observation(self):
        self.assertEqual(a.assess()['classification'],'THREE_SOURCE_OBSERVATIONS_INCOMPLETE_HOLD')
    def test_outer_not_admitted(self):
        self.outer['classification']='ARCHIVED_441_SOURCE_UNAVAILABLE_HOLD'
        self.assertEqual(self.check()['classification'],'ARCHIVED_441_CLAIM_UNAVAILABLE_HOLD')
    def test_inner_not_admitted(self):
        self.inner['classification']='LIVE_440_ACQUISITION_UNAVAILABLE_HOLD'
        self.assertEqual(self.check()['classification'],'ORIGINAL_441_CORRELATION_UNAVAILABLE_HOLD')
    def test_fresh_not_admitted(self):
        self.fresh['classification']='LIVE_440_ACQUISITION_UNAVAILABLE_HOLD'
        self.assertEqual(self.check()['classification'],'FRESH_440_BYTES_NOT_OBSERVED_HOLD')
    def test_different_job_log(self):
        self.fresh['original_job_log_sha256']='e'*64
        self.assertEqual(self.check()['classification'],'REACQUISITION_CONTRADICTION_HOLD')
    def test_different_archive(self):
        self.fresh['archive_sha256']='f'*64
        self.assertEqual(self.check()['classification'],'REACQUISITION_CONTRADICTION_HOLD')
    def test_different_run(self):
        self.fresh['source_run_id']=441
        self.assertEqual(self.check()['classification'],'REACQUISITION_CONTRADICTION_HOLD')
    def test_bad_hash(self):
        self.fresh['receipt_sha256']='bad'
        self.assertEqual(self.check()['classification'],'REACQUISITION_CONTRADICTION_HOLD')
    def test_forged_authority(self):
        self.outer['historical_finality_verified']=True
        self.assertEqual(self.check()['classification'],'AUTHORITY_FORK_HOLD')
    def test_outer_wrong_claim(self):
        self.outer['distinct_custody_domains']=2
        self.assertEqual(self.check()['classification'],'REACQUISITION_CONTRADICTION_HOLD')
    def test_mismatched_counts(self):
        self.fresh['isolated_replay_bytes']=91
        self.assertEqual(self.check()['classification'],'REACQUISITION_CONTRADICTION_HOLD')
    def test_invalid_bool_id(self):
        self.fresh['source_job_id']=True
        self.assertEqual(self.check()['classification'],'REACQUISITION_CONTRADICTION_HOLD')
    def test_historical_hold(self):self.assertFalse(self.check()['historical_finality_verified'])

if __name__=='__main__':unittest.main()
