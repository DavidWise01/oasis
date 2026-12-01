import io
import json
import unittest
import zipfile
import reconcile as q

class Test446(unittest.TestCase):
    def setUp(self):
        self.run = dict(id=445,run_attempt=2,head_sha=q.PIN_445,status='completed',path=q.WORKFLOW_445)
        self.job = dict(id=446,run_id=445,run_attempt=2,name=q.JOB_445,status='completed',conclusion='success')
        self.art = dict(id=447,name=q.ARTIFACT_445,expired=False,workflow_run={'id':445})
        self.inner = {**q.HOLD,'classification':'ARCHIVED_444_BLOCKER_REPORTED_HOLD',
                      'source_444_run_id':444,'source_444_run_attempt':1,
                      'source_444_job_id':12,'source_444_artifact_id':13,
                      'original_zip_sha256':'a'*64,'original_json_sha256':'b'*64,
                      'inner_classification':'REGISTRATION_HTTP_UNAVAILABLE_HOLD'}
        self.fresh = dict(self.inner)
    def z(self, extra=False):
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:
            z.writestr('aether445-output/diagnostic.json',json.dumps(self.inner))
            if extra:z.writestr('second.json','{}')
        return out.getvalue()
    def check(self,raw=None):
        return q.assess(self.run,self.job,self.art,self.z() if raw is None else raw,self.fresh)
    def test_match(self):
        self.assertEqual(self.check()['classification'],'GITHUB_444_ORIGINAL_BYTES_REREAD_MATCHED_445_ARCHIVE_HOLD')
    def test_same_custody(self):self.assertEqual(self.check()['distinct_custody_domains'],1)
    def test_unobserved_run(self):self.assertEqual(q.assess()['classification'],'SOURCE_445_RUN_UNOBSERVED_HOLD')
    def test_unobserved_445_zip(self):self.assertEqual(q.assess(self.run)['classification'],'SOURCE_445_ARCHIVE_UNOBSERVED_HOLD')
    def test_unobserved_fresh(self):self.assertEqual(q.assess(self.run,self.job,self.art,self.z())['classification'],'ORIGINAL_444_FRESH_BYTES_UNOBSERVED_HOLD')
    def test_source_commit_fork(self):
        self.run['head_sha']='f'*40
        self.assertEqual(self.check()['classification'],'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD')
    def test_attempt_fork(self):
        self.job['run_attempt']=3
        self.assertEqual(self.check()['classification'],'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD')
    def test_artifact_fork(self):
        self.art['workflow_run']['id']=5
        self.assertEqual(self.check()['classification'],'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD')
    def test_extra_member(self):self.assertEqual(self.check(self.z(extra=True))['classification'],'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD')
    def test_injected_authority(self):
        self.inner['physical_act_allowed']=True
        self.assertEqual(self.check()['classification'],'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD')
    def test_changed_zip(self):
        self.fresh['original_zip_sha256']='c'*64
        self.assertEqual(self.check()['classification'],'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD')
    def test_changed_json(self):
        self.fresh['original_json_sha256']='d'*64
        self.assertEqual(self.check()['classification'],'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD')
    def test_changed_original_identity(self):
        self.fresh['source_444_job_id']=400
        self.assertEqual(self.check()['classification'],'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD')
    def test_original_classification_fork(self):
        self.fresh['inner_classification']='OTHER_HOLD'
        self.assertEqual(self.check()['classification'],'CROSS_EPOCH_REACQUISITION_QUARANTINE_HOLD')
    def test_not_independent_custody(self):self.assertFalse(self.check()['independent_original_444_custody'])
    def test_historical_hold(self):self.assertFalse(self.check()['historical_finality_verified'])

if __name__=='__main__':unittest.main()
