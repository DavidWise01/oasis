import io
import json
import unittest
import zipfile
import hosted_marker as m


class Hosted441(unittest.TestCase):
    def setUp(self):
        self.run = {'id': 567, 'run_attempt': 2, 'head_sha': m.PINNED_COMMIT,
                    'path': m.WORKFLOW, 'status': 'completed', 'event': 'push'}
        self.job = {'id': 568, 'run_id': 567, 'run_attempt': 2,
                    'name': m.JOB_NAME, 'status': 'completed', 'conclusion': 'success'}
        self.artifact = {'id': 569, 'name': m.ARTIFACT_NAME, 'expired': False,
                         'workflow_run': {'id': 567}}
        self.body = b'Ran 13 tests in 0.040s\n\nOK\n'
        self.context = {'run_id': 567, 'attempt': 2,
                        'commit': m.PINNED_COMMIT, 'job': m.JOB_NAME}
        self.receipt = {**m.HOLD, 'schema': 'AETHER-440/instrumented-step-v1',
                        'context': self.context, 'source_phase': 434,
                        'output_bytes': len(self.body),
                        'output_sha256': m.digest(self.body), 'exit_code': 0}

    def archive(self, extra=False):
        file = io.BytesIO()
        with zipfile.ZipFile(file, 'w') as z:
            z.writestr('aether440-output/step.json', json.dumps(self.receipt))
            if extra:
                z.writestr('unexpected.txt', 'bad')
        return file.getvalue()

    def log(self):
        return (m.source.marker('BEGIN', self.context) + self.body +
                m.source.marker('END', self.context, self.body, 0))

    def check(self, archive=None, log=None):
        return m.assess(self.run, [self.job], [self.artifact],
                        self.archive() if archive is None else archive,
                        self.log() if log is None else log)

    def test_qualifies_hosted_fixture_as_hold(self):
        x = self.check()
        self.assertEqual(x['classification'], 'HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD')
        self.assertFalse(x['historical_434_step_isolation_verified'])

    def test_exact_byte_hashes(self):
        x = self.check()
        self.assertEqual(x['original_job_log_sha256'], m.digest(self.log()))
        self.assertEqual(x['archive_sha256'], m.digest(self.archive()))
        self.assertEqual(x['isolated_replay_sha256'], m.digest(self.body))

    def test_missing_run(self):
        self.assertEqual(m.assess()['classification'], 'HOSTED_440_RUN_UNOBSERVED_HOLD')

    def test_missing_job(self):
        self.assertEqual(m.assess(self.run)['classification'], 'HOSTED_440_JOB_UNOBSERVED_HOLD')

    def test_missing_archive(self):
        self.assertEqual(m.assess(self.run, [self.job])['classification'], 'HOSTED_440_ARTIFACT_UNOBSERVED_HOLD')

    def test_missing_log(self):
        self.assertEqual(m.assess(self.run, [self.job], [self.artifact], self.archive())['classification'],
                         'HOSTED_440_JOB_LOG_UNOBSERVED_HOLD')

    def test_wrong_run_commit(self):
        self.run['head_sha'] = 'f' * 40
        self.assertEqual(self.check()['classification'], 'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')

    def test_wrong_attempt(self):
        self.job['run_attempt'] = 3
        self.assertEqual(self.check()['classification'], 'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')

    def test_receipt_wrong_run(self):
        self.receipt['context']['run_id'] = 9
        self.assertEqual(self.check()['classification'], 'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')

    def test_wrong_artifact_owner(self):
        self.artifact['workflow_run']['id'] = 9
        self.assertEqual(self.check()['classification'], 'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')

    def test_zip_extra_member(self):
        self.assertEqual(self.check(archive=self.archive(extra=True))['classification'],
                         'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')

    def test_original_log_tamper(self):
        self.assertEqual(self.check(log=self.log().replace(b'13 tests', b'12 tests'))['classification'],
                         'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')

    def test_expired_artifact(self):
        self.artifact['expired'] = True
        self.assertEqual(self.check()['classification'], 'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')

    def test_forged_hold(self):
        self.receipt['physical_act_allowed'] = True
        self.assertEqual(self.check()['classification'], 'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')

    def test_unexpected_job_conclusion(self):
        self.job['conclusion'] = 'cancelled'
        self.assertEqual(self.check()['classification'], 'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')

    def test_job_log_timestamps(self):
        original = self.log()
        stamped = b''.join(b'2026-12-01T15:31:42.123Z ' + x for x in original.splitlines(keepends=True))
        self.assertEqual(self.check(log=stamped)['classification'],
                         'HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD')

    def test_independent_custody_never_promoted(self):
        x = self.check()
        self.assertFalse(x['independent_log_custody_verified'])
        self.assertFalse(x['historical_finality_verified'])

    def test_archive_size_cap(self):
        self.assertEqual(self.check(archive=b'x' * (m.MAX_ZIP + 1))['classification'],
                         'HOSTED_440_EVIDENCE_QUARANTINE_HOLD')


if __name__ == '__main__':
    unittest.main()
