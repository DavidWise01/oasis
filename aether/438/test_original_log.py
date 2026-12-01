import copy
import unittest
import original_log as m


class OriginalLog438(unittest.TestCase):
    def setUp(self):
        self.run = {'id': 123, 'run_attempt': 2, 'head_sha': m.SOURCE_SHA,
                    'path': m.WORKFLOW, 'status': 'completed'}
        self.job = {'id': 456, 'run_id': 123, 'run_attempt': 2, 'name': m.JOB_NAME,
                    'status': 'completed', 'conclusion': 'failure',
                    'steps': [{'number': 1, 'name': 'Run actions/checkout@v4', 'conclusion': 'success'},
                              {'number': 2, 'name': m.TEST_STEP, 'conclusion': 'failure'}]}
        self.direct = {**m.HOLD, 'classification': 'ORIGINAL_434_JOB_DIRECTLY_CORROBORATED_HOLD',
                       'diagnostic_classification': 'ORIGINAL_FAILED_STEP_OBSERVED_HOLD',
                       'original_metadata': {'run_id': 123, 'run_attempt': 2, 'job_id': 456,
                                             'job_conclusion': 'failure'}}
        self.log = b'Original complete test job log bytes\nFAILURES\n'

    def check(self):
        return m.assess(self.direct, self.run, self.job, self.log)

    def test_test_step_failed_is_not_algorithmic_cause(self):
        result = self.check()
        self.assertEqual(result['classification'], 'ORIGINAL_TEST_STEP_LOG_BYTES_OBSERVED_HOLD')
        self.assertFalse(result['algorithmic_failure_cause_verified'])

    def test_original_full_log_sha256(self):
        result = self.check()
        self.assertEqual(result['received_whole_job_log_sha256'], m.hash_bytes(self.log))
        self.assertFalse(result['step_isolated_log_bytes_observed'])

    def test_acquisition_failure_not_test_failure(self):
        self.job['steps'][1]['name'] = m.ACQUISITION_STEP
        result = self.check()
        self.assertEqual(result['classification'], 'ORIGINAL_ACQUISITION_STEP_LOG_BYTES_OBSERVED_HOLD')

    def test_setup_failure_not_test_failure(self):
        self.job['steps'][1]['name'] = 'Set up job'
        self.assertEqual(self.check()['classification'], 'ORIGINAL_OTHER_STEP_LOG_BYTES_OBSERVED_HOLD')

    def test_cancelled_test_step_not_counted_test_regression(self):
        self.job['steps'][1]['conclusion'] = 'cancelled'
        self.job['conclusion'] = 'cancelled'
        self.direct['original_metadata']['job_conclusion'] = 'cancelled'
        self.assertEqual(self.check()['classification'], 'ORIGINAL_OTHER_STEP_LOG_BYTES_OBSERVED_HOLD')

    def test_missing_direct_corroboration(self):
        self.direct['classification'] = 'DIRECT_ORIGINAL_API_NOT_OBSERVED_HOLD'
        self.assertEqual(self.check()['classification'], 'DIRECT_CORROBORATION_NOT_OBSERVED_HOLD')

    def test_missing_run(self):
        self.assertEqual(m.assess(self.direct)['classification'], 'ORIGINAL_434_JOB_METADATA_UNAVAILABLE_HOLD')

    def test_missing_log(self):
        self.assertEqual(m.assess(self.direct, self.run, self.job)['classification'],
                         'ORIGINAL_434_LOG_UNAVAILABLE_HOLD')

    def test_wrong_source_commit(self):
        self.run['head_sha'] = 'f' * 40
        self.assertEqual(self.check()['classification'], 'ORIGINAL_434_LOG_QUARANTINE_HOLD')

    def test_wrong_attempt(self):
        self.job['run_attempt'] = 1
        self.assertEqual(self.check()['classification'], 'ORIGINAL_434_LOG_QUARANTINE_HOLD')

    def test_wrong_job_identity(self):
        self.job['id'] = 888
        self.assertEqual(self.check()['classification'], 'ORIGINAL_434_LOG_QUARANTINE_HOLD')

    def test_nonfailure_direct_receipt(self):
        self.direct['diagnostic_classification'] = 'EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD'
        self.assertEqual(self.check()['classification'], 'ORIGINAL_434_LOG_QUARANTINE_HOLD')

    def test_no_nonpassing_step(self):
        self.job['steps'][1]['conclusion'] = 'success'
        self.assertEqual(self.check()['classification'], 'ORIGINAL_434_LOG_QUARANTINE_HOLD')

    def test_forged_direct_authority(self):
        self.direct['physical_act_allowed'] = True
        self.assertEqual(self.check()['classification'], 'DIRECT_RECEIPT_AUTHORITY_FORK_HOLD')

    def test_log_overbound(self):
        self.log = b'x' * (m.MAX_LOG + 1)
        self.assertEqual(self.check()['classification'], 'ORIGINAL_434_LOG_QUARANTINE_HOLD')

    def test_empty_log(self):
        self.log = b''
        self.assertEqual(self.check()['classification'], 'ORIGINAL_434_LOG_QUARANTINE_HOLD')

    def test_hash_deterministic(self):
        self.assertEqual(self.check()['received_whole_job_log_sha256'],
                         m.assess(copy.deepcopy(self.direct), copy.deepcopy(self.run),
                                  copy.deepcopy(self.job), bytes(self.log))['received_whole_job_log_sha256'])

    def test_no_independent_custody(self):
        result = self.check()
        self.assertFalse(result['independent_log_custody_verified'])
        self.assertFalse(result['historical_finality_verified'])


if __name__ == '__main__':
    unittest.main()
