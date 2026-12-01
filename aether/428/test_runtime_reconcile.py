import copy, hashlib, io, json, unittest, zipfile
import runtime_reconcile as r

class Runtime428(unittest.TestCase):
    def setUp(self):
        self.run=dict(id=42801, head_sha=r.SOURCE_COMMIT, status='completed',
                      path=r.WORKFLOW, run_attempt=1, event='push')
        self.jobs=[dict(id=4002,run_id=42801,run_attempt=1,name='runtime-fingerprint',
                        status='completed',conclusion='success')]
        self.arts=[dict(id=8004,name=r.ARTIFACT,expired=False,workflow_run={'id':42801})]
        self.payload={**r.HOLD,'schema':'AETHER-427/prospective-job-runtime-v1',
            'repository':'DavidWise01/oasis','source_commit':r.SOURCE_COMMIT,
            'run_id':42801,'run_attempt':1,'job_key':'runtime-fingerprint','event':'push',
            'workflow_ref':'DavidWise01/oasis/'+r.WORKFLOW+'@refs/heads/main',
            'runtime':{'python':'3.13.5','os':'Linux','architecture':'x86_64'}}
    def archived(self):
        receipt={'payload':self.payload,
                 'payload_sha256':hashlib.sha256(r.canon(self.payload)).hexdigest()}
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('aether427-output/runtime.json',json.dumps(receipt))
        return b.getvalue()
    def check(self):return r.assess(self.run,self.jobs,self.arts,self.archived())
    def test_correlated_job_and_artifact(self):
        self.assertEqual(self.check()['classification'],'HOSTED_RUNTIME_JOB_ARTIFACT_CORRELATED_HOLD')
    def test_not_historical_attestation(self):self.assertFalse(self.check()['historical_source_job_attested'])
    def test_no_source_run(self):self.assertEqual(r.assess()['classification'],'SOURCE_RUN_NOT_OBSERVED_HOLD')
    def test_no_job_page(self):self.assertEqual(r.assess(self.run)['classification'],'JOBS_NOT_OBSERVED_HOLD')
    def test_no_artifact(self):self.assertEqual(r.assess(self.run,self.jobs)['classification'],'ARTIFACT_BYTES_NOT_OBSERVED_HOLD')
    def test_wrong_commit(self):
        self.run['head_sha']='b'*40;self.assertEqual(self.check()['classification'],'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_wrong_run_attempt(self):
        self.payload['run_attempt']=2;self.assertEqual(self.check()['classification'],'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_wrong_job_id_run(self):
        self.jobs[0]['run_id']=99;self.assertEqual(self.check()['classification'],'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_forged_authority(self):
        self.payload['physical_act_allowed']=True;self.assertEqual(self.check()['classification'],'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_expired_artifact(self):
        self.arts[0]['expired']=True;self.assertEqual(self.check()['classification'],'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_duplicate_job(self):
        self.jobs.append(copy.deepcopy(self.jobs[0]));self.assertEqual(self.check()['classification'],'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_duplicate_artifact(self):
        self.arts.append(copy.deepcopy(self.arts[0]));self.assertEqual(self.check()['classification'],'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_wrong_workflow_ref(self):
        self.payload['workflow_ref']='attacker';self.assertEqual(self.check()['classification'],'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_invalid_python(self):
        self.payload['runtime']['python']='maybe';self.assertEqual(self.check()['classification'],'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_zip_extra_entry(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:
            z.writestr('runtime.json','{}');z.writestr('extra','x')
        self.assertEqual(r.assess(self.run,self.jobs,self.arts,b.getvalue())['classification'],
                         'RUNTIME_RECONCILIATION_QUARANTINE_HOLD')
    def test_source_is_not_rewritten(self):
        self.assertFalse(self.check()['physical_act_allowed'])
        self.assertFalse(self.check()['trusted_timestamp_verified'])

if __name__=='__main__':unittest.main()
