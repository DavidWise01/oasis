import json
import unittest
import urllib.error
from unittest.mock import patch
import workflow_registration as m


class Registration429(unittest.TestCase):
    def setUp(self):
        self.phase = '427'
        target = m.TARGETS[self.phase]
        self.workflow = {'id': 101, 'path': '.github/workflows/' + target['filename'],
                         'state': 'active'}
        self.runs = {'total_count': 0, 'workflow_runs': []}

    def api(self, url):
        return json.dumps(self.workflow if '/runs?' not in url else self.runs).encode()

    def test_registration_not_equal_execution(self):
        self.assertEqual(m.assess(self.phase, self.api)['classification'],
                         'WORKFLOW_REGISTERED_NO_RUN_OBSERVED_HOLD')

    def test_exact_commit_run_detected(self):
        self.runs = {'total_count': 1, 'workflow_runs': [{
            'id': 5001, 'workflow_id': 101, 'head_sha': m.TARGETS['427']['source_commit'],
            'run_attempt': 1, 'event': 'push', 'path': self.workflow['path'],
            'status': 'completed', 'conclusion': 'failure'}]}
        r = m.assess(self.phase, self.api)
        self.assertEqual(r['classification'], 'EXACT_COMMIT_RUN_OBSERVED_HOLD')
        self.assertEqual(r['run_conclusion'], 'failure')
        self.assertFalse(r['historical_finality_verified'])

    def test_different_commit_not_admitted(self):
        self.runs = {'total_count': 1, 'workflow_runs': [{
            'id': 5001, 'workflow_id': 101, 'head_sha': 'f'*40,
            'run_attempt': 1, 'event': 'push', 'path': self.workflow['path']}]}
        self.assertEqual(m.assess(self.phase, self.api)['classification'],
                         'WORKFLOW_REGISTERED_NO_RUN_OBSERVED_HOLD')

    def test_disabled_registration_retained(self):
        self.workflow['state'] = 'disabled_manually'
        self.assertEqual(m.assess(self.phase, self.api)['workflow_state'], 'disabled_manually')

    def test_wrong_path_quarantined(self):
        self.workflow['path'] = '.github/workflows/evil.yml'
        self.assertEqual(m.assess(self.phase, self.api)['classification'],
                         'REGISTRATION_EVIDENCE_QUARANTINE_HOLD')

    def test_wrong_workflow_id_quarantined(self):
        self.workflow['id'] = 0
        self.assertEqual(m.assess(self.phase, self.api)['classification'],
                         'REGISTRATION_EVIDENCE_QUARANTINE_HOLD')

    def test_empty_api_response_quarantined(self):
        self.assertEqual(m.assess(self.phase, lambda _: b'')['classification'],
                         'REGISTRATION_EVIDENCE_QUARANTINE_HOLD')

    def test_pagination_not_exhaustive(self):
        self.runs['total_count'] = 101
        self.assertEqual(m.assess(self.phase, self.api)['classification'],
                         'REGISTRATION_EVIDENCE_QUARANTINE_HOLD')

    def test_registration_404_is_unknown(self):
        def missing(url):
            raise urllib.error.HTTPError(url, 404, 'Not found', {}, None)
        self.assertEqual(m.assess(self.phase, missing)['classification'],
                         'REGISTRATION_HTTP_UNKNOWN_HOLD')

    def test_access_denied_is_unknown(self):
        def forbidden(url):
            raise urllib.error.HTTPError(url, 403, 'Forbidden', {}, None)
        self.assertEqual(m.assess(self.phase, forbidden)['http_code'], 403)

    def test_transport_unavailable(self):
        def unreachable(url):
            raise urllib.error.URLError('DNS')
        self.assertEqual(m.assess(self.phase, unreachable)['classification'],
                         'ACTIONS_API_UNREACHABLE_HOLD')

    def test_unknown_workflow_state(self):
        self.workflow['state'] = 'invented'
        self.assertEqual(m.assess(self.phase, self.api)['classification'],
                         'REGISTRATION_EVIDENCE_QUARANTINE_HOLD')

    def test_unknown_phase(self):
        self.assertEqual(m.assess('426', self.api)['classification'],
                         'REGISTRATION_EVIDENCE_QUARANTINE_HOLD')

    def test_unexpected_duplicate_exact_run(self):
        self.test_exact_commit_run_detected()
        self.runs['workflow_runs'].append(self.runs['workflow_runs'][0].copy())
        self.runs['total_count'] = 2
        self.assertEqual(m.assess(self.phase, self.api)['classification'],
                         'REGISTRATION_EVIDENCE_QUARANTINE_HOLD')

    def test_source_commit_pins(self):
        self.assertEqual(m.TARGETS['428']['source_commit'],
                         '9687310bd398127463648b8f5d1cab1aa6f5aced')

    def test_hold_never_promoted(self):
        record = m.assess(self.phase, self.api)
        self.assertFalse(record['physical_act_allowed'])
        self.assertFalse(record['trusted_timestamp_verified'])


if __name__ == '__main__':
    unittest.main()
