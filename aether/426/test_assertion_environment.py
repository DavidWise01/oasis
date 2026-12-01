import json
import tempfile
import unittest
from pathlib import Path
import assertion_environment as m

class Qualification426(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        p=self.root/'aether'/'417'
        p.mkdir(parents=True)
        (p/'source.py').write_text('A=1\n')
        (p/'test_sample.py').write_text(
            'import unittest\nclass Probe(unittest.TestCase):\n'
            '    def test_case(self):\n        self.assertEqual(1, 2)\n')
        self.pins=tuple(m.blob(x.read_bytes()) for x in sorted(p.glob('*.py')))
        self.local=m.pinned_run(self.root,417,self.pins)
        self.hosted=b'FAIL: test_case (test_sample.Probe)\nAssertionError: 1 != 2\n'
        self.receipt={**m.HOLD,'classification':'COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD',
                      'phase':417,'first_failed_step':'Run original source-pinned historical phase',
                      'failure_reproduced':False,
                      'complete_received_log_sha256':m.digest(self.hosted),
                      'complete_received_log_bytes':len(self.hosted)}
        self.environment={'python':'3.13.5','os':'Linux','architecture':'x86_64'}
        self.runner=lambda root,phase,pins:self.local
    def check(self):return m.assess(self.receipt,self.hosted,self.root,self.pins,
                                     self.environment,self.environment,self.runner)
    def test_real_pinned_failure_is_observed(self):
        self.assertEqual(self.local['classification'],'LOCAL_EXECUTION_OBSERVED_HOLD')
        self.assertNotEqual(self.local['exit_code'],0)
    def test_exact_case_and_assertion_matching(self):
        r=self.check()
        self.assertEqual(r['classification'],'ASSERTION_AND_ENVIRONMENT_MATCHED_HOLD')
        self.assertTrue(r['same_assertion_details'])
    def test_root_cause_not_inferred(self):self.assertFalse(self.check()['algorithmic_cause_verified'])
    def test_unverified_hosted_receipt(self):
        self.receipt['classification']='LOG_NOT_OBSERVED_HOLD'
        self.assertEqual(self.check()['classification'],'ORIGINAL_JOB_LOG_UNOBSERVED_HOLD')
    def test_hosted_hash_change(self):
        self.receipt['complete_received_log_sha256']='0'*64
        self.assertEqual(self.check()['classification'],'AETHER426_QUARANTINE_HOLD')
    def test_forged_custody(self):
        self.receipt['independent_custody_verified']=True
        self.assertEqual(self.check()['classification'],'AETHER426_QUARANTINE_HOLD')
    def test_forged_previous_reproduction(self):
        self.receipt['failure_reproduced']=True
        self.assertEqual(self.check()['classification'],'AETHER426_QUARANTINE_HOLD')
    def test_wrong_step(self):
        self.receipt['first_failed_step']='checkout'
        self.assertEqual(self.check()['classification'],'AETHER426_QUARANTINE_HOLD')
    def test_python_delta(self):
        env=dict(self.environment,python='3.12.0')
        r=m.assess(self.receipt,self.hosted,self.root,self.pins,env,self.environment,self.runner)
        self.assertEqual(r['classification'],'ASSERTIONS_MATCH_ENVIRONMENT_DIFFERS_HOLD')
        self.assertEqual(r['environment_differences'],['python'])
    def test_os_delta(self):
        env=dict(self.environment,os='Windows')
        self.assertEqual(m.assess(self.receipt,self.hosted,self.root,self.pins,env,self.environment,self.runner)['classification'],
                         'ASSERTIONS_MATCH_ENVIRONMENT_DIFFERS_HOLD')
    def test_arch_delta(self):
        env=dict(self.environment,architecture='arm64')
        self.assertEqual(m.assess(self.receipt,self.hosted,self.root,self.pins,env,self.environment,self.runner)['classification'],
                         'ASSERTIONS_MATCH_ENVIRONMENT_DIFFERS_HOLD')
    def test_assertion_message_delta(self):
        self.hosted=b'FAIL: test_case (test_sample.Probe)\nAssertionError: unexpected\n'
        self.receipt['complete_received_log_sha256']=m.digest(self.hosted)
        self.receipt['complete_received_log_bytes']=len(self.hosted)
        self.assertEqual(self.check()['classification'],'ASSERTION_DETAILS_DIVERGED_HOLD')
    def test_case_delta(self):
        self.hosted=b'FAIL: test_other (test_sample.Probe)\nAssertionError: 1 != 2\n'
        self.receipt['complete_received_log_sha256']=m.digest(self.hosted)
        self.receipt['complete_received_log_bytes']=len(self.hosted)
        self.assertEqual(self.check()['classification'],'CASE_IDENTITIES_DIVERGED_HOLD')
    def test_missing_case(self):
        self.hosted=b'AssertionError: 1 != 2\n'
        self.receipt['complete_received_log_sha256']=m.digest(self.hosted)
        self.receipt['complete_received_log_bytes']=len(self.hosted)
        self.assertEqual(self.check()['classification'],'CASE_IDENTITIES_DIVERGED_HOLD')
    def test_local_pass_not_reproduced(self):
        self.local={'classification':'LOCAL_EXECUTION_OBSERVED_HOLD','exit_code':0,'local_sha256':'f'*64,
                    'local_bytes':100,'cases':[('FAIL','test_case','test_sample.Probe')],
                    'assertion_details':['1 != 2']}
        self.assertEqual(self.check()['classification'],'LOCAL_TESTS_PASSED_NO_FAILURE_HOLD')
    def test_source_tamper(self):
        (self.root/'aether'/'417'/'source.py').write_text('A=2\n')
        self.assertEqual(m.pinned_run(self.root,417,self.pins)['classification'],'FROZEN_SOURCE_MISMATCH_HOLD')
    def test_missing_source(self):
        (self.root/'aether'/'417'/'source.py').unlink()
        self.assertEqual(m.pinned_run(self.root,417,self.pins)['classification'],'SOURCE_NOT_AVAILABLE_HOLD')
    def test_invalid_env_schema(self):
        env={**self.environment,'secret':'password'}
        self.assertEqual(m.assess(self.receipt,self.hosted,self.root,self.pins,env,self.environment,self.runner)['classification'],
                         'AETHER426_QUARANTINE_HOLD')
    def test_unittest_case_format_normalization(self):
        raw=b'FAIL: test_case (test_sample.Probe.test_case)\n'
        self.assertEqual(m.normalized_cases(raw),[('FAIL','test_case','test_sample.Probe')])
    def test_bounded_assertion_details(self):
        raw=b'AssertionError: '+'x'.encode()*600+b'\n'
        self.assertEqual(m.assertion_details(raw),[])
    def test_output_not_promoted_to_authority(self):
        r=self.check()
        self.assertFalse(r['physical_act_allowed'])
        self.assertFalse(r['trusted_timestamp_verified'])
if __name__=='__main__':unittest.main()
