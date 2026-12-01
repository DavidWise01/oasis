import io
import json
import unittest
import zipfile
import diagnostic_receipt as m


class Aether445(unittest.TestCase):
    def setUp(self):
        self.run={'id':4450,'run_attempt':1,'head_sha':m.SOURCE_COMMIT,
                  'status':'completed','path':m.WORKFLOW}
        self.job={'id':4451,'run_id':4450,'run_attempt':1,'name':m.JOB,
                  'status':'completed','conclusion':'failure'}
        self.art={'id':4452,'name':m.ARTIFACT,'expired':False,
                  'workflow_run':{'id':4450}}
        self.inner={**m.HOLD,'classification':'REGISTRATION_HTTP_UNAVAILABLE_HOLD'}

    def archive(self,extra=False):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            z.writestr('aether444-output/blocker.json',json.dumps(self.inner))
            if extra:z.writestr('another.json','{}')
        return buf.getvalue()

    def check(self,raw=None):
        return m.assess(self.run,self.job,self.art,self.archive() if raw is None else raw)

    def test_actual_zip_fixture(self):
        x=self.check()
        self.assertEqual(x['classification'],'ARCHIVED_444_BLOCKER_REPORTED_HOLD')
        self.assertEqual(x['inner_classification'],'REGISTRATION_HTTP_UNAVAILABLE_HOLD')
    def test_inner_metadata_is_not_original_bytes(self):
        self.inner['classification']='EXACT_JOB_AND_ARTIFACT_METADATA_OBSERVED_BYTES_UNVERIFIED_HOLD'
        x=self.check()
        self.assertEqual(x['classification'],'ARCHIVED_444_METADATA_ONLY_REPORTED_HOLD')
        self.assertFalse(x['inner_443_assertion_independently_verified'])
    def test_missing_run(self):
        self.assertEqual(m.assess()['classification'],'ORIGINAL_444_RUN_UNOBSERVED_HOLD')
    def test_missing_archive(self):
        self.assertEqual(m.assess(self.run,self.job)['classification'],
                         'ORIGINAL_444_ARTIFACT_BYTES_UNOBSERVED_HOLD')
    def test_original_digest(self):
        self.assertEqual(self.check()['original_zip_sha256'],m.sha(self.archive()))
    def test_extra_zip_member(self):
        self.assertEqual(self.check(self.archive(extra=True))['classification'],
                         'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_wrong_original_commit(self):
        self.run['head_sha']='f'*40
        self.assertEqual(self.check()['classification'],'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_wrong_attempt(self):
        self.job['run_attempt']=2
        self.assertEqual(self.check()['classification'],'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_wrong_artifact_owner(self):
        self.art['workflow_run']['id']=123
        self.assertEqual(self.check()['classification'],'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_expired(self):
        self.art['expired']=True
        self.assertEqual(self.check()['classification'],'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_authority_fork(self):
        self.inner['independent_custody_verified']=True
        self.assertEqual(self.check()['classification'],'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_unrecognized_inner(self):
        self.inner['classification']='HOSTED_PASS'
        self.assertEqual(self.check()['classification'],'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_invalid_id_boolean(self):
        self.run['id']=True
        self.assertEqual(self.check()['classification'],'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_oversize_archive(self):
        self.assertEqual(self.check(b'x'*1048577)['classification'],'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_invalid_zip(self):
        self.assertEqual(self.check(b'not a zip')['classification'],'AETHER445_ARCHIVE_QUARANTINE_HOLD')
    def test_no_independent_historical_finality(self):
        x=self.check()
        self.assertFalse(x['independent_artifact_custody_verified'])
        self.assertFalse(x['historical_finality_verified'])

if __name__=='__main__':unittest.main()
