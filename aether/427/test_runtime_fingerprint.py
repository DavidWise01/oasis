import copy
import tempfile
import unittest
from pathlib import Path
import runtime_fingerprint as f


class Runtime427(unittest.TestCase):
    def setUp(self):
        self.context = {
            'GITHUB_ACTIONS': 'true', 'GITHUB_REPOSITORY': 'DavidWise01/oasis',
            'GITHUB_SHA': 'a' * 40, 'GITHUB_RUN_ID': '1001',
            'GITHUB_RUN_ATTEMPT': '2', 'GITHUB_JOB': 'runtime-fingerprint',
            'GITHUB_WORKFLOW_REF': 'DavidWise01/oasis/.github/workflows/aether427-runtime.yml@refs/heads/main',
            'GITHUB_EVENT_NAME': 'push',
        }
        self.runtime = {'python': '3.13.5', 'os': 'Linux', 'architecture': 'x86_64'}
    def make(self):
        return f.create(self.context, self.runtime)
    def test_valid_prospective_receipt(self):
        self.assertEqual(f.verify(self.make())['classification'], 'PROSPECTIVE_JOB_FINGERPRINT_VALID_HOLD')
    def test_hash_deterministic(self):
        self.assertEqual(self.make()['payload_sha256'], self.make()['payload_sha256'])
    def test_not_github(self):
        self.context['GITHUB_ACTIONS'] = 'false'
        with self.assertRaisesRegex(ValueError, 'NOT_GITHUB_ACTIONS'): self.make()
    def test_wrong_repository(self):
        self.context['GITHUB_REPOSITORY'] = 'attacker/oasis'
        with self.assertRaisesRegex(ValueError, 'REPOSITORY_FORK'): self.make()
    def test_bad_commit(self):
        self.context['GITHUB_SHA'] = 'not-a-sha'
        with self.assertRaisesRegex(ValueError, 'COMMIT_ID_INVALID'): self.make()
    def test_run_id_zero(self):
        self.context['GITHUB_RUN_ID'] = '0'
        with self.assertRaisesRegex(ValueError, 'RUN_ID_INVALID'): self.make()
    def test_run_attempt_zero(self):
        self.context['GITHUB_RUN_ATTEMPT'] = '0'
        with self.assertRaisesRegex(ValueError, 'ATTEMPT_INVALID'): self.make()
    def test_workflow_ref_fork(self):
        self.context['GITHUB_WORKFLOW_REF'] = 'elsewhere'
        with self.assertRaisesRegex(ValueError, 'WORKFLOW_REF_INVALID'): self.make()
    def test_job_identifier_injection(self):
        self.context['GITHUB_JOB'] = 'job; echo SECRET'
        with self.assertRaisesRegex(ValueError, 'JOB_KEY_INVALID'): self.make()
    def test_event_not_allowed(self):
        self.context['GITHUB_EVENT_NAME'] = 'pull_request_target'
        with self.assertRaisesRegex(ValueError, 'EVENT_INVALID'): self.make()
    def test_runtime_extra_fields_refused(self):
        self.runtime['SECRET'] = 'bad'
        with self.assertRaisesRegex(ValueError, 'RUNTIME_SCHEMA'): self.make()
    def test_invalid_python_runtime(self):
        self.runtime['python'] = 'something'
        with self.assertRaisesRegex(ValueError, 'PYTHON_VERSION_INVALID'): self.make()
    def test_invalid_os(self):
        self.runtime['os'] = 'unknown'
        with self.assertRaisesRegex(ValueError, 'OS_INVALID'): self.make()
    def test_invalid_architecture(self):
        self.runtime['architecture'] = 'unknown'
        with self.assertRaisesRegex(ValueError, 'ARCH_INVALID'): self.make()
    def test_tampered_payload_hash(self):
        receipt = self.make()
        receipt['payload']['source_commit'] = 'b' * 40
        with self.assertRaisesRegex(ValueError, 'PAYLOAD_SHA_FORK'): f.verify(receipt)
    def test_expected_run_fork(self):
        receipt = self.make()
        with self.assertRaisesRegex(ValueError, 'EXPECTED_JOB_FORK'):
            f.verify(receipt, {'run_id': 1002})
    def test_cannot_promote_authority(self):
        receipt = self.make()
        receipt['payload']['physical_act_allowed'] = True
        receipt['payload_sha256'] = f.sha(f.encode(receipt['payload']))
        with self.assertRaisesRegex(ValueError, 'HOLD_FORK'): f.verify(receipt)
    def test_no_historical_backfill(self):
        receipt = self.make()
        self.assertIn('NO_RETROACTIVE_HISTORICAL_ENVIRONMENT', receipt['payload']['limitations'])
        self.assertFalse(receipt['payload']['historical_finality_verified'])


if __name__ == '__main__': unittest.main()
