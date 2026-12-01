import unittest
from prospective_link import HOLD,qualify

class Link433(unittest.TestCase):
    def setUp(self):
        self.up={**HOLD,'phase':'427','classification':'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD',
                 'run_id':12,'run_attempt':1,'job_id':13,'artifact_id':14,
                 'zip_sha256':'a'*64,'member_sha256':'b'*64}
        self.down={**HOLD,'schema':'AETHER-433/prospective-upstream-link-v1',
                   'source_run_id':12,'source_run_attempt':1,'source_job_id':13,
                   'source_artifact_id':14,'source_zip_sha256':'a'*64,
                   'source_member_sha256':'b'*64,
                   'creation_mode':'prospective_after_source_acquisition'}
    def test_valid_declaration_is_not_independent(self):
        x=qualify(self.up,self.down);self.assertEqual(x['classification'],'PROSPECTIVE_LINK_FIELDS_CONSISTENT_HOLD');self.assertFalse(x['independent_link_custody_verified'])
    def test_missing_source(self):
        self.up['classification']='SOURCE_RUN_NOT_OBSERVED_HOLD';self.assertEqual(qualify(self.up,self.down)['classification'],'UPSTREAM_BYTES_UNOBSERVED_HOLD')
    def test_old_report_cannot_backfill(self):
        self.down.pop('schema');self.assertEqual(qualify(self.up,self.down)['classification'],'LINK_DECLARATION_UNAVAILABLE_HOLD')
    def test_retroactive_not_accepted(self):
        self.down['creation_mode']='backfilled';self.assertEqual(qualify(self.up,self.down)['classification'],'RETROACTIVE_LINK_UNADMITTED_HOLD')
    def test_wrong_original_digest(self):
        self.down['source_member_sha256']='f'*64;self.assertEqual(qualify(self.up,self.down)['classification'],'PROSPECTIVE_LINK_MISMATCH_HOLD')
    def test_wrong_original_attempt(self):
        self.down['source_run_attempt']=2;self.assertEqual(qualify(self.up,self.down)['classification'],'PROSPECTIVE_LINK_MISMATCH_HOLD')
    def test_bool_identifier_fails(self):
        self.down['source_run_id']=True;self.assertEqual(qualify(self.up,self.down)['classification'],'PROSPECTIVE_LINK_MISMATCH_HOLD')
    def test_authority_escalation_rejected(self):
        self.down['physical_act_allowed']=True;self.assertEqual(qualify(self.up,self.down)['classification'],'AUTHORITY_FORK_HOLD')
    def test_historical_finality_stays_false(self):self.assertFalse(qualify(self.up,self.down)['historical_finality_verified'])

if __name__=='__main__':unittest.main()
