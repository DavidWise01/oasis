import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import assertion_match as m


class Assertion425(unittest.TestCase):
    def setUp(self):
        self.hosted = b'2026-12-01T18:00:00Z FAIL: test_break (test_example.Probe)\n'
        self.receipt = {**m.HOLD,
                        'classification': 'COMPLETE_BOUNDED_FAILED_JOB_LOG_OBSERVED_HOLD',
                        'failure_reproduced': False, 'phase': 417,
                        'source_run_id': 1024, 'source_run_attempt': 1,
                        'source_job_id': 2048,
                        'first_failed_step': 'Run original source-pinned historical phase',
                        'complete_received_log_sha256': m.digest(self.hosted),
                        'complete_received_log_bytes': len(self.hosted)}
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        directory = self.root / 'aether' / '417'
        directory.mkdir(parents=True)
        (directory / 'example.py').write_text('VALUE=1\n')
        (directory / 'test_example.py').write_text(
            'import unittest\nclass Probe(unittest.TestCase):\n'
            '    def test_break(self):\n        self.assertEqual(1,2)\n')
        self.pins = tuple(m.blob_id(x.read_bytes()) for x in sorted(directory.glob('*.py')))

    def result(self):
        return m.assess(self.receipt, self.hosted, self.root, self.pins)

    def test_real_failing_subprocess_with_matching_case(self):
        r = self.result()
        self.assertEqual(r['classification'], 'SAME_UNITTEST_CASE_FAILURES_REPRODUCED_HOLD')
        self.assertTrue(r['failure_reproduced'])
        self.assertFalse(r['algorithmic_cause_verified'])

    def test_real_source_pinned_output_digest(self):
        r = self.result()
        self.assertEqual(len(r['local_output_sha256']), 64)
        self.assertGreater(r['local_output_bytes'], 0)

    def test_local_pass_is_not_reproduction(self):
        f = self.root / 'aether' / '417' / 'test_example.py'
        f.write_text('import unittest\nclass Probe(unittest.TestCase):\n'
                     '    def test_break(self):\n        self.assertEqual(1,1)\n')
        self.pins = tuple(m.blob_id(x.read_bytes()) for x in sorted(f.parent.glob('*.py')))
        self.assertEqual(self.result()['classification'], 'LOCAL_ASSERTION_NOT_REPRODUCED_HOLD')

    def test_source_mutation_fails_before_execution(self):
        (self.root / 'aether' / '417' / 'example.py').write_text('VALUE=2\n')
        self.assertEqual(self.result()['classification'], 'LOCAL_ASSERTION_NOT_REPRODUCED_HOLD')

    def test_missing_source_not_executed(self):
        (self.root / 'aether' / '417' / 'example.py').unlink()
        self.assertEqual(self.result()['local_classification'], 'FROZEN_SOURCE_UNAVAILABLE_HOLD')

    def test_missing_hosted_log(self):
        self.assertEqual(m.assess(self.receipt, b'', self.root, self.pins)['classification'],
                         'AETHER425_ASSERTION_QUARANTINE_HOLD')

    def test_hosted_digest_fork(self):
        self.receipt['complete_received_log_sha256'] = 'f'*64
        self.assertEqual(self.result()['classification'], 'AETHER425_ASSERTION_QUARANTINE_HOLD')

    def test_hosted_byte_count_fork(self):
        self.receipt['complete_received_log_bytes'] = 7
        self.assertEqual(self.result()['classification'], 'AETHER425_ASSERTION_QUARANTINE_HOLD')

    def test_wrong_failed_step(self):
        self.receipt['first_failed_step'] = 'actions/checkout'
        self.assertEqual(self.result()['classification'], 'AETHER425_ASSERTION_QUARANTINE_HOLD')

    def test_forged_preexisting_reproduction(self):
        self.receipt['failure_reproduced'] = True
        self.assertEqual(self.result()['classification'], 'AETHER425_ASSERTION_QUARANTINE_HOLD')

    def test_wrong_phase(self):
        self.receipt['phase'] = 418
        self.assertEqual(self.result()['classification'], 'AETHER425_ASSERTION_QUARANTINE_HOLD')

    def test_forged_historical_authority(self):
        self.receipt['trusted_timestamp_verified'] = True
        self.assertEqual(self.result()['classification'], 'AETHER425_ASSERTION_QUARANTINE_HOLD')

    def test_case_name_diverges(self):
        self.hosted = b'FAIL: test_other (test_example.Probe)\n'
        self.receipt['complete_received_log_sha256'] = m.digest(self.hosted)
        self.receipt['complete_received_log_bytes'] = len(self.hosted)
        self.assertEqual(self.result()['classification'], 'ASSERTION_IDENTITIES_DIVERGED_HOLD')

    def test_no_anchored_hosted_case(self):
        self.hosted = b'ERROR upstream failed but no test case ID\n'
        self.receipt['complete_received_log_sha256'] = m.digest(self.hosted)
        self.receipt['complete_received_log_bytes'] = len(self.hosted)
        self.assertEqual(self.result()['classification'], 'ASSERTION_IDENTITIES_UNAVAILABLE_HOLD')

    def test_signature_duplicate_deduplicated(self):
        raw = self.hosted + self.hosted
        self.assertEqual(len(m.signatures(raw)), 1)

    def test_two_failed_cases_must_match_complete_set(self):
        self.hosted += b'FAIL: test_second (test_example.Probe)\n'
        self.receipt['complete_received_log_sha256'] = m.digest(self.hosted)
        self.receipt['complete_received_log_bytes'] = len(self.hosted)
        self.assertEqual(self.result()['classification'], 'ASSERTION_IDENTITIES_DIVERGED_HOLD')

    def test_bad_pin_refused(self):
        self.assertEqual(m.assess(self.receipt, self.hosted, self.root, ['f'*40]),
                         {**m.HOLD,'classification':'AETHER425_ASSERTION_QUARANTINE_HOLD',
                          'reason':'PINS_FORMAT','failure_reproduced':False})

    def test_no_physical_authority(self):
        r = self.result()
        self.assertFalse(r['physical_act_allowed'])
        self.assertFalse(r['historical_finality_verified'])


if __name__ == '__main__':
    unittest.main()
