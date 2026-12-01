import copy
import tempfile
import unittest
from pathlib import Path
import instrumented_step as m


class Instrumented440(unittest.TestCase):
    def setUp(self):
        self.env=dict(GITHUB_ACTIONS='true',GITHUB_REPOSITORY='DavidWise01/oasis',
                      GITHUB_SHA='a'*40,GITHUB_RUN_ID='12345',GITHUB_RUN_ATTEMPT='2',
                      GITHUB_JOB='instrumented-replay')
        self.ctx=m.identity(self.env)
        self.body=b'Ran 13 tests in 0.045s\n\nOK\n'
        self.receipt={**m.HOLD,'schema':'AETHER-440/instrumented-step-v1',
                      'context':self.ctx,'output_bytes':len(self.body),
                      'output_sha256':m.sha(self.body),'exit_code':0}
    def log(self):return m.marker('BEGIN',self.ctx)+self.body+m.marker('END',self.ctx,self.body,0)
    def test_marker_bytes_recovered(self):
        self.assertEqual(m.assess(self.log(),self.receipt)['classification'],
                         'PROSPECTIVE_MARKED_STEP_BYTES_CORRELATED_HOLD')
    def test_sha_and_size(self):
        x=m.assess(self.log(),self.receipt)
        self.assertEqual(x['output_sha256'],m.sha(self.body))
        self.assertEqual(x['output_bytes'],len(self.body))
    def test_timestamp_prefixed_lines(self):
        wrapped=b''.join(b'2026-12-01T15:31:42.123Z '+line for line in self.log().splitlines(keepends=True))
        self.assertEqual(m.assess(wrapped,self.receipt)['classification'],
                         'PROSPECTIVE_MARKED_STEP_BYTES_CORRELATED_HOLD')
    def test_missing_markers(self):
        self.assertEqual(m.assess(self.body,self.receipt)['classification'],'MARKED_LOG_QUARANTINE_HOLD')
    def test_duplicate_begin(self):
        self.assertEqual(m.assess(m.marker('BEGIN',self.ctx)+self.log(),self.receipt)['classification'],'MARKED_LOG_QUARANTINE_HOLD')
    def test_duplicate_end(self):
        self.assertEqual(m.assess(self.log()+m.marker('END',self.ctx,self.body,0),self.receipt)['classification'],'MARKED_LOG_QUARANTINE_HOLD')
    def test_wrong_run_attempt(self):
        other=dict(self.ctx,attempt=3)
        self.assertEqual(m.assess(m.marker('BEGIN',other)+self.body+m.marker('END',other,self.body,0),self.receipt)['classification'],'MARKED_LOG_QUARANTINE_HOLD')
    def test_log_tamper(self):
        self.assertEqual(m.assess(self.log().replace(b'13 tests',b'12 tests'),self.receipt)['classification'],'MARKED_LOG_QUARANTINE_HOLD')
    def test_wrong_exit_code(self):
        raw=m.marker('BEGIN',self.ctx)+self.body+m.marker('END',self.ctx,self.body,1)
        self.assertEqual(m.assess(raw,self.receipt)['classification'],'MARKED_LOG_QUARANTINE_HOLD')
    def test_context_invalid(self):
        self.env['GITHUB_JOB']='another-job'
        with self.assertRaisesRegex(ValueError,'JOB_CONTEXT_INVALID'):m.identity(self.env)
    def test_invalid_repository(self):
        self.env['GITHUB_REPOSITORY']='attacker/oasis'
        with self.assertRaisesRegex(ValueError,'NOT_TRUSTED_JOB_CONTEXT'):m.identity(self.env)
    def test_invalid_source_commit(self):
        self.env['GITHUB_SHA']='bad'
        with self.assertRaisesRegex(ValueError,'SOURCE_COMMIT_INVALID'):m.identity(self.env)
    def test_forged_authority(self):
        self.receipt['physical_act_allowed']=True
        self.assertEqual(m.assess(self.log(),self.receipt)['classification'],'MARKED_LOG_QUARANTINE_HOLD')
    def test_missing_receipt(self):
        self.assertEqual(m.assess(self.log())['classification'],'HOSTED_MARKED_LOG_UNOBSERVED_HOLD')
    def test_missing_pinned_source(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,'FROZEN_SOURCE_NOT_PINNED'):m.pinned(Path(d))
    def test_pinned_source_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            directory=Path(d)
            for name in m.PINS:(directory/name).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'FROZEN_SOURCE_NOT_PINNED'):m.pinned(directory)
    def test_historical_434_remains_unverified(self):
        self.assertFalse(m.assess(self.log(),self.receipt)['historical_434_step_isolation_verified'])
    def test_log_too_long(self):
        self.assertEqual(m.assess(b'x'*(m.MAX_LOG+1),self.receipt)['classification'],'MARKED_LOG_QUARANTINE_HOLD')

if __name__=='__main__':unittest.main()
