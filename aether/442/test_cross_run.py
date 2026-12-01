import io
import json
import unittest
import zipfile
import cross_run as c

class TestCrossRun(unittest.TestCase):
    def setUp(self):
        self.run={'id':4420,'run_attempt':1,'head_sha':c.PIN,'status':'completed','path':c.WORKFLOW}
        self.job={'id':4421,'run_id':4420,'run_attempt':1,'name':c.JOB,'status':'completed'}
        self.art={'id':4422,'name':c.ARTIFACT,'expired':False,'workflow_run':{'id':4420}}
        self.inner={**c.HOLD,'classification':'LIVE_440_ACQUISITION_UNAVAILABLE_HOLD'}
    def zip(self, second=False):
        f=io.BytesIO()
        with zipfile.ZipFile(f,'w') as z:
            z.writestr('aether441-output/hosted-marker.json',json.dumps(self.inner))
            if second:z.writestr('other','x')
        return f.getvalue()
    def check(self,raw=None):return c.assess(self.run,self.job,self.art,self.zip() if raw is None else raw)
    def test_unavailable_inner(self):self.assertEqual(self.check()['classification'],'ARCHIVED_441_SOURCE_UNAVAILABLE_HOLD')
    def test_missing_run(self):self.assertEqual(c.assess()['classification'],'ORIGINAL_441_RUN_UNOBSERVED_HOLD')
    def test_missing_zip(self):self.assertEqual(c.assess(self.run,self.job,self.art)['classification'],'ORIGINAL_441_ARTIFACT_UNOBSERVED_HOLD')
    def test_wrong_commit(self):
        self.run['head_sha']='f'*40
        self.assertEqual(self.check()['classification'],'CROSS_RUN_EVIDENCE_QUARANTINE_HOLD')
    def test_wrong_attempt(self):
        self.job['run_attempt']=2
        self.assertEqual(self.check()['classification'],'CROSS_RUN_EVIDENCE_QUARANTINE_HOLD')
    def test_expired(self):
        self.art['expired']=True
        self.assertEqual(self.check()['classification'],'CROSS_RUN_EVIDENCE_QUARANTINE_HOLD')
    def test_extra_member(self):self.assertEqual(self.check(self.zip(second=True))['classification'],'CROSS_RUN_EVIDENCE_QUARANTINE_HOLD')
    def test_authority_fork(self):
        self.inner['physical_act_allowed']=True
        self.assertEqual(self.check()['classification'],'CROSS_RUN_EVIDENCE_QUARANTINE_HOLD')
    def test_claimed_440_not_rechecked(self):
        self.inner.update(classification='HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD',
                          source_run_id=440,source_run_attempt=1,source_job_id=3,source_artifact_id=4)
        for key in ('original_job_log_sha256','archive_sha256','receipt_sha256','isolated_replay_sha256'):
            self.inner[key]='a'*64
        result=self.check()
        self.assertEqual(result['classification'],'CLAIMED_440_CORRELATION_ARCHIVED_NOT_INDEPENDENTLY_RECHECKED_HOLD')
        self.assertFalse(result['original_440_bytes_independently_rechecked'])
    def test_bad_digest_claim(self):
        self.inner.update(classification='HOSTED_440_MARKER_JOB_ARTIFACT_CORRELATED_HOLD',
                          source_run_id=440,source_run_attempt=1,source_job_id=3,source_artifact_id=4,
                          original_job_log_sha256='bad')
        self.assertEqual(self.check()['classification'],'CROSS_RUN_EVIDENCE_QUARANTINE_HOLD')
    def test_one_custody_domain(self):self.assertEqual(self.check()['distinct_custody_domains'],1)
    def test_no_finality(self):self.assertFalse(self.check()['historical_finality_verified'])

if __name__=='__main__':unittest.main()
