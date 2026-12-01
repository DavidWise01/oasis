import hashlib
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
import replay_failure as r


class Replay424(unittest.TestCase):
    def setUp(self):
        self.raw = b'2026-12-01T12:00:00Z FAIL: test_original (tests.Case)\n'
        self.receipt = {**r.HOLD,
            'classification':'COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD',
            'failure_reproduced': False, 'phase': 417,
            'source_run_id':42101, 'source_job_id':991,
            'complete_received_log_bytes':len(self.raw),
            'complete_received_log_sha256':r.digest(self.raw)}
        self.frozen = Mock()
        self.frozen.check_phase.return_value = {
            'classification':'FROZEN_REGRESSION_FAILURE_HOLD',
            'exit_code':1, 'combined_output_sha256':'a'*64}
    def check(self):
        return r.assess(self.receipt,self.raw,Path('.'),self.frozen)
    def test_real_nonzero_not_claimed_as_same_failure(self):
        a=self.check()
        self.assertEqual(a['classification'],'LOCAL_NONZERO_OBSERVED_SIGNATURE_UNVERIFIED_HOLD')
        self.assertFalse(a['failure_reproduced'])
    def test_signature_parsed(self):
        self.assertEqual(r.signatures(self.raw),[('FAIL','test_original','tests.Case')])
    def test_wrong_hosted_hash(self):
        self.receipt['complete_received_log_sha256']='f'*64
        self.assertEqual(self.check()['classification'],'AETHER424_REPLAY_QUARANTINE_HOLD')
    def test_wrong_byte_size(self):
        self.receipt['complete_received_log_bytes']=1
        self.assertEqual(self.check()['classification'],'AETHER424_REPLAY_QUARANTINE_HOLD')
    def test_wrong_phase(self):
        self.receipt['phase']=418
        self.assertEqual(self.check()['classification'],'AETHER424_REPLAY_QUARANTINE_HOLD')
    def test_malformed_job_id(self):
        self.receipt['source_job_id']=False
        self.assertEqual(self.check()['classification'],'AETHER424_REPLAY_QUARANTINE_HOLD')
    def test_forged_authority(self):
        self.receipt['physical_act_allowed']=True
        self.assertEqual(self.check()['classification'],'AETHER424_REPLAY_QUARANTINE_HOLD')
    def test_forged_reproduction(self):
        self.receipt['failure_reproduced']=True
        self.assertEqual(self.check()['classification'],'AETHER424_REPLAY_QUARANTINE_HOLD')
    def test_missing_original_source(self):
        self.frozen.check_phase.return_value={'classification':'SOURCE_FILES_NOT_EXACTLY_TWO_HOLD'}
        self.assertEqual(self.check()['classification'],'FROZEN_SOURCE_NOT_REPLAYABLE_HOLD')
    def test_tampered_original_source(self):
        self.frozen.check_phase.return_value={'classification':'FROZEN_SOURCE_MISMATCH_HOLD'}
        self.assertEqual(self.check()['classification'],'FROZEN_SOURCE_NOT_REPLAYABLE_HOLD')
    def test_local_pass_not_fail(self):
        self.frozen.check_phase.return_value={'classification':'FROZEN_REGRESSION_PASS_HOLD','exit_code':0}
        self.assertEqual(self.check()['classification'],'LOCAL_FAILURE_NOT_REPRODUCED_HOLD')
    def test_local_timeout_not_fail(self):
        self.frozen.check_phase.return_value={'classification':'REGRESSION_TIMEOUT_HOLD'}
        self.assertEqual(self.check()['classification'],'LOCAL_FAILURE_NOT_REPRODUCED_HOLD')
    def test_unauthorized_receipt(self):
        self.receipt['classification']='TRIAGE_RECEIPT_NOT_OBSERVED_HOLD'
        self.assertEqual(self.check()['classification'],'HOSTED_FAILED_JOB_NOT_QUALIFIED_HOLD')
    def test_missing_log_rejected(self):
        self.assertEqual(r.assess(self.receipt,b'',Path('.'),self.frozen)['classification'],'AETHER424_REPLAY_QUARANTINE_HOLD')
    def test_no_generic_error_signature(self):
        self.assertEqual(r.signatures(b'ERROR unexpected branch\n'),[])
    def test_no_historical_authority(self):
        a=self.check()
        self.assertFalse(a['historical_finality_verified'])
        self.assertFalse(a['trusted_timestamp_verified'])

if __name__=='__main__':unittest.main()
