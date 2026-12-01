import io
import json
import unittest
import zipfile
import artifact_bytes as v

class ArtifactBytes431(unittest.TestCase):
    def setUp(self):
        self.phase='427';t=v.TARGETS[self.phase]
        self.run={'id':101,'run_attempt':2,'head_sha':t['source_commit'],
                  'path':t['workflow'],'status':'completed'}
        self.job={'id':202,'run_id':101,'run_attempt':2,'name':t['job'],
                  'status':'completed','conclusion':'success'}
        self.art={'id':303,'name':t['artifact'],'workflow_run':{'id':101},'expired':False}
        self.payload={**v.HOLD,'schema':'AETHER-427/prospective-job-runtime-v1',
          'repository':'DavidWise01/oasis','source_commit':t['source_commit'],
          'run_id':101,'run_attempt':2,'job_key':t['job'],
          'workflow_ref':'DavidWise01/oasis/'+t['workflow']+'@refs/heads/main',
          'runtime':{'python':'3.13.5','os':'Linux','architecture':'x86_64'}}
    def zip(self,name=None,extra=False):
        receipt={'payload':self.payload,'payload_sha256':v.sha(v.canonical(self.payload))}
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:
            z.writestr(name or 'aether427-output/runtime.json',json.dumps(receipt))
            if extra:z.writestr('unrelated.txt','x')
        return out.getvalue()
    def check(self,zipped=None):
        return v.assess(self.phase,self.run,self.job,self.art,zipped or self.zip())
    def test_valid_427_archive_observed(self):
        x=self.check();self.assertEqual(x['classification'],'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD')
        self.assertTrue(x['artifact_contents_verified'])
    def test_no_independent_custody(self):
        x=self.check();self.assertFalse(x['independent_artifact_custody_verified'])
        self.assertFalse(x['historical_finality_verified'])
    def test_missing_run(self):
        self.assertEqual(v.assess('427')['classification'],'SOURCE_RUN_NOT_OBSERVED_HOLD')
    def test_missing_job(self):
        self.assertEqual(v.assess('427',self.run)['classification'],'SOURCE_JOB_NOT_OBSERVED_HOLD')
    def test_missing_artifact(self):
        self.assertEqual(v.assess('427',self.run,self.job)['classification'],'SOURCE_ARTIFACT_NOT_OBSERVED_HOLD')
    def test_missing_bytes(self):
        self.assertEqual(v.assess('427',self.run,self.job,self.art)['classification'],'SOURCE_ARTIFACT_BYTES_NOT_OBSERVED_HOLD')
    def test_wrong_original_commit(self):
        self.run['head_sha']='f'*40
        self.assertEqual(self.check()['classification'],'ARTIFACT_BYTES_QUARANTINE_HOLD')
    def test_wrong_attempt(self):
        self.job['run_attempt']=1
        self.assertEqual(self.check()['classification'],'ARTIFACT_BYTES_QUARANTINE_HOLD')
    def test_wrong_artifact_run(self):
        self.art['workflow_run']['id']=99
        self.assertEqual(self.check()['classification'],'ARTIFACT_BYTES_QUARANTINE_HOLD')
    def test_expired(self):
        self.art['expired']=True
        self.assertEqual(self.check()['classification'],'ARTIFACT_BYTES_QUARANTINE_HOLD')
    def test_extra_zip_member(self):
        self.assertEqual(self.check(self.zip(extra=True))['classification'],'ARTIFACT_BYTES_QUARANTINE_HOLD')
    def test_oversized_zip(self):
        self.assertEqual(v.assess('427',self.run,self.job,self.art,b'x'*(v.MAX_ZIP+1))['classification'],'ARTIFACT_BYTES_QUARANTINE_HOLD')
    def test_payload_identity_fork(self):
        self.payload['source_commit']='f'*40
        self.assertEqual(self.check()['classification'],'ARTIFACT_BYTES_QUARANTINE_HOLD')
    def test_forged_hold_rejected(self):
        self.payload['physical_act_allowed']=True
        self.assertEqual(self.check()['classification'],'ARTIFACT_BYTES_QUARANTINE_HOLD')
    def test_428_real_receipt_bytes(self):
        t=v.TARGETS['428']
        run={'id':501,'run_attempt':1,'head_sha':t['source_commit'],'path':t['workflow'],'status':'completed'}
        job={'id':502,'run_id':501,'run_attempt':1,'name':t['job'],'status':'completed','conclusion':'success'}
        artifact={'id':503,'name':t['artifact'],'workflow_run':{'id':501},'expired':False}
        report={**v.HOLD,'classification':'SOURCE_RUN_NOT_OBSERVED_HOLD'}
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:z.writestr('aether428-output/reconciliation.json',json.dumps(report))
        x=v.assess('428',run,job,artifact,out.getvalue())
        self.assertEqual(x['classification'],'SOURCE_RUN_ARTIFACT_BYTES_OBSERVED_HOLD')
        self.assertEqual(x['source_job_report_classification'],'SOURCE_RUN_NOT_OBSERVED_HOLD')
    def test_428_false_qualification_rejected(self):
        t=v.TARGETS['428']
        run={'id':501,'run_attempt':1,'head_sha':t['source_commit'],'path':t['workflow'],'status':'completed'}
        job={'id':502,'run_id':501,'run_attempt':1,'name':t['job'],'status':'completed','conclusion':'success'}
        artifact={'id':503,'name':t['artifact'],'workflow_run':{'id':501},'expired':False}
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w') as z:z.writestr('reconciliation.json',json.dumps({**v.HOLD,'classification':'MAGIC_PASS'}))
        self.assertEqual(v.assess('428',run,job,artifact,out.getvalue())['classification'],'ARTIFACT_BYTES_QUARANTINE_HOLD')

if __name__=='__main__':unittest.main()
