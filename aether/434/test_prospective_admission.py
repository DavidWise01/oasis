import copy
import unittest
import prospective_admission as a


class Admission434(unittest.TestCase):
    def setUp(self):
        self.source = {**a.HOLD, 'phase': '427',
            'classification': 'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD',
            'artifact_contents_verified': True,
            'independent_artifact_custody_verified': False,
            'run_id': 427001, 'run_attempt': 2, 'job_id': 33, 'artifact_id': 44,
            'zip_sha256': 'a'*64, 'member_sha256': 'b'*64}

    def test_no_source_not_observed(self):
        self.assertEqual(a.assess(None)['classification'], 'ORIGINAL_427_ZIP_NOT_OBSERVED_HOLD')

    def test_valid_source_creates_proposal(self):
        p = a.assess(self.source)
        self.assertEqual(p['classification'], 'PROSPECTIVE_LINK_PROPOSAL_ONLY_HOLD')
        self.assertEqual(p['declaration']['source_run_id'], 427001)

    def test_not_fake_original_downstream_witness(self):
        p = a.assess(self.source)
        self.assertFalse(p['declared_by_historical_428_job'])
        self.assertEqual(p['declared_by'], 'AETHER-434-after-acquisition')

    def test_fake_byte_observation_refused(self):
        self.source['classification'] = 'SOURCE_RUN_NOT_OBSERVED_HOLD'
        self.assertEqual(a.assess(self.source)['classification'], 'SOURCE_LINK_QUARANTINE_HOLD')

    def test_false_contents_verified_refused(self):
        self.source['artifact_contents_verified'] = False
        self.assertEqual(a.assess(self.source)['classification'], 'SOURCE_LINK_QUARANTINE_HOLD')

    def test_forged_historical_custody_refused(self):
        self.source['independent_custody_verified'] = True
        self.assertEqual(a.assess(self.source)['classification'], 'SOURCE_LINK_QUARANTINE_HOLD')

    def test_forged_artifact_custody_refused(self):
        self.source['independent_artifact_custody_verified'] = True
        self.assertEqual(a.assess(self.source)['classification'], 'SOURCE_LINK_QUARANTINE_HOLD')

    def test_wrong_phase_refused(self):
        self.source['phase'] = '428'
        self.assertEqual(a.assess(self.source)['classification'], 'SOURCE_LINK_QUARANTINE_HOLD')

    def test_bogus_id_refused(self):
        self.source['run_id'] = True
        self.assertEqual(a.assess(self.source)['classification'], 'SOURCE_LINK_QUARANTINE_HOLD')

    def test_bogus_digest_refused(self):
        self.source['zip_sha256'] = 'not a digest'
        self.assertEqual(a.assess(self.source)['classification'], 'SOURCE_LINK_QUARANTINE_HOLD')

    def test_source_identity_deterministic(self):
        self.assertEqual(a.propose(self.source)['source_receipt_sha256'],
                         a.propose(copy.deepcopy(self.source))['source_receipt_sha256'])

    def test_hold_in_declaration(self):
        p = a.assess(self.source)
        self.assertFalse(p['declaration']['historical_finality_verified'])
        self.assertFalse(p['physical_act_allowed'])

    def test_declaration_field_parity(self):
        p = a.assess(self.source)
        self.assertEqual(p['declaration']['source_member_sha256'], self.source['member_sha256'])
        self.assertEqual(p['declaration']['creation_mode'], 'prospective_after_source_acquisition')


if __name__ == '__main__':
    unittest.main()
