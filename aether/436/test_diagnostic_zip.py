import copy
import io
import json
import unittest
import zipfile
import diagnostic_zip as q


class Diagnostic436(unittest.TestCase):
    def setUp(self):
        self.run = dict(id=1001, run_attempt=2, status='completed',
                        head_sha=q.SOURCE_SHA, path=q.WORKFLOW)
        self.job = dict(id=1002, run_id=1001, name=q.JOB, status='completed', conclusion='failure')
        self.artifact = dict(id=1003, name=q.ARTIFACT, expired=False, workflow_run={'id': 1001})
        self.diagnosis = {**q.HOLD, 'classification': 'REGISTRATION_TRANSPORT_UNAVAILABLE_HOLD'}

    def archive(self, filename='aether435-output/diagnosis.json', extra=False):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr(filename, json.dumps(self.diagnosis))
            if extra:
                archive.writestr('extra', 'untrusted')
        return buffer.getvalue()

    def qualify(self, archive=None):
        return q.assess(self.run, [self.job], [self.artifact],
                        self.archive() if archive is None else archive)

    def test_exact_original_zip_observation(self):
        report = self.qualify()
        self.assertEqual(report['classification'], 'ORIGINAL_435_DIAGNOSTIC_ZIP_OBSERVED_HOLD')
        self.assertEqual(report['inner_diagnostic_classification'],
                         'REGISTRATION_TRANSPORT_UNAVAILABLE_HOLD')

    def test_original_434_claim_not_promoted(self):
        report = self.qualify()
        self.assertFalse(report['source_434_claim_independently_rechecked'])
        self.assertFalse(report['artifact_attempt_independently_bound'])

    def test_no_original_run(self):
        self.assertEqual(q.assess()['classification'], 'SOURCE_435_RUN_UNOBSERVED_HOLD')

    def test_no_job(self):
        self.assertEqual(q.assess(self.run)['classification'], 'SOURCE_435_JOB_UNOBSERVED_HOLD')

    def test_no_archive(self):
        self.assertEqual(q.assess(self.run, [self.job])['classification'],
                         'SOURCE_435_ARTIFACT_BYTES_UNOBSERVED_HOLD')

    def test_wrong_commit(self):
        self.run['head_sha'] = 'f'*40
        self.assertEqual(self.qualify()['classification'], 'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD')

    def test_wrong_job_run(self):
        self.job['run_id'] = 999
        self.assertEqual(self.qualify()['classification'], 'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD')

    def test_expired_artifact(self):
        self.artifact['expired'] = True
        self.assertEqual(self.qualify()['classification'], 'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD')

    def test_extra_zip_member(self):
        self.assertEqual(self.qualify(self.archive(extra=True))['classification'],
                         'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD')

    def test_wrong_member_name(self):
        self.assertEqual(self.qualify(self.archive(filename='fake.json'))['classification'],
                         'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD')

    def test_bad_digestless_diagnosis(self):
        self.diagnosis['classification'] = 'INVENTED_PASS'
        self.assertEqual(self.qualify()['classification'], 'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD')

    def test_forged_authority(self):
        self.diagnosis['physical_act_allowed'] = True
        self.assertEqual(self.qualify()['classification'], 'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD')

    def test_valid_inner_failed_step(self):
        self.diagnosis.update(classification='ORIGINAL_FAILED_STEP_OBSERVED_HOLD',
                              run_id=333, run_attempt=1, job_id=444,
                              first_nonpassing_step={'name': 'Run regression',
                                                     'number': 2, 'conclusion': 'failure'})
        result = self.qualify()
        self.assertEqual(result['classification'], 'ORIGINAL_435_DIAGNOSTIC_ZIP_OBSERVED_HOLD')
        self.assertFalse(result['source_434_claim_independently_rechecked'])

    def test_invalid_inner_step(self):
        self.diagnosis.update(classification='ORIGINAL_FAILED_STEP_OBSERVED_HOLD',
                              run_id=333, run_attempt=1, job_id=444,
                              first_nonpassing_step={'number': 0, 'name': 'bad',
                                                     'conclusion': 'failure'})
        self.assertEqual(self.qualify()['classification'], 'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD')

    def test_oversize_archive(self):
        large = b'X' * (q.MAX_ZIP+1)
        self.assertEqual(self.qualify(large)['classification'],
                         'AETHER436_DIAGNOSTIC_QUARANTINE_HOLD')

    def test_no_historical_finality(self):
        self.assertFalse(self.qualify()['historical_finality_verified'])

    def test_deterministic_archive_digest(self):
        raw = self.archive()
        result = self.qualify(raw)
        self.assertEqual(result['original_zip_sha256'], q.digest(raw))

    def test_successful_435_job_can_have_unknown_inner_434(self):
        self.job['conclusion'] = 'success'
        self.assertEqual(self.qualify()['inner_diagnostic_classification'],
                         'REGISTRATION_TRANSPORT_UNAVAILABLE_HOLD')

if __name__ == '__main__':
    unittest.main()
