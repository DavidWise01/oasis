import io
import json
import unittest
import zipfile
import matrix_evidence as m


class Matrix421(unittest.TestCase):
    def setUp(self):
        self.id = 420421
        self.run = dict(id=self.id, head_sha=m.SHA, path=m.WORKFLOW+'@refs/heads/main',
                        event='push', run_attempt=1, status='completed', conclusion='success')
        self.jobs = [dict(id=10000+p, run_id=self.id, name=f'historical-matrix ({p})',
                          status='completed', conclusion='success') for p in m.PHASES]
        self.arts = [dict(id=20000+p, workflow_run={'id': self.id},
                          name=f'aether420-phase-{p}-hold', expired=False) for p in m.PHASES]
        self.report = lambda p: {**m.HOLD, 'schema':'AETHER-420/matrix-phase-v1',
            'source_phase':p, 'classification':'FROZEN_REGRESSION_PASS_HOLD',
            'qualified': True, 'historical_record':{'phase':p,
                'classification':'FROZEN_REGRESSION_PASS_HOLD', 'exit_code':0,
                'combined_output_bytes':200,'combined_output_sha256':'a'*64,
                'output_over_limit':False}}
    def meta(self, url):
        if '/jobs?' in url:
            payload={'total_count':len(self.jobs),'jobs':self.jobs}
        elif '/artifacts?' in url:
            payload={'total_count':len(self.arts),'artifacts':self.arts}
        else:
            payload=self.run
        return json.dumps(payload).encode()
    def archive(self, url):
        p=int(url.split('/artifacts/')[1].split('/zip')[0])-20000
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:
            z.writestr(f'aether420-receipts/phase-{p}.json',json.dumps(self.report(p)))
        return b.getvalue()
    def check(self):
        return m.assess(self.id,self.meta,self.archive)
    def test_thirteen_matched_passes_still_hold(self):
        r=self.check()
        self.assertEqual(r['correlated_passes'],13)
        self.assertTrue(r['all_correlated_pass'])
        self.assertFalse(r['physical_act_allowed'])
    def test_missing_job_not_pass(self):
        self.jobs.pop()
        r=self.check()
        self.assertEqual(r['correlated_passes'],12)
        self.assertEqual(r['phases'][-1]['classification'],'JOB_NOT_OBSERVED_HOLD')
    def test_missing_artifact_not_pass(self):
        self.arts.pop()
        self.assertEqual(self.check()['phases'][-1]['classification'],'ARTIFACT_NOT_OBSERVED_HOLD')
    def test_expired_artifact_not_pass(self):
        self.arts[-1]['expired']=True
        self.assertEqual(self.check()['phases'][-1]['classification'],'ARTIFACT_EXPIRED_HOLD')
    def test_incomplete_job_not_pass(self):
        self.jobs[-1]['status']='in_progress'
        self.assertEqual(self.check()['phases'][-1]['classification'],'JOB_INCOMPLETE_HOLD')
    def test_failure_job_with_pass_receipt_quarantined(self):
        self.jobs[-1]['conclusion']='failure'
        self.assertEqual(self.check()['phases'][-1]['classification'],'PHASE_EVIDENCE_QUARANTINE_HOLD')
    def test_phase_receipt_forgery(self):
        original=self.report
        self.report=lambda p:{**original(p),'source_phase':406 if p==405 else p}
        self.assertEqual(self.check()['phases'][0]['classification'],'PHASE_EVIDENCE_QUARANTINE_HOLD')
    def test_authority_escalation_rejected(self):
        original=self.report
        self.report=lambda p:{**original(p),'physical_act_allowed':True}
        self.assertEqual(self.check()['correlated_passes'],0)
    def test_wrong_commit_rejected(self):
        self.run['head_sha']='f'*40
        self.assertEqual(self.check()['classification'],'MATRIX_EVIDENCE_QUARANTINE_HOLD')
    def test_incomplete_artifact_page_quarantined(self):
        original=self.meta
        def bad(url):
            if '/artifacts?' in url:
                return json.dumps({'total_count':99,'artifacts':self.arts}).encode()
            return original(url)
        self.assertEqual(m.assess(self.id,bad,self.archive)['classification'],
                         'MATRIX_EVIDENCE_QUARANTINE_HOLD')
    def test_missing_run_does_not_claim_pass(self):
        def empty(url):return json.dumps({'total_count':0,'workflow_runs':[]}).encode()
        self.assertEqual(m.assess(metadata=empty)['classification'],'MATRIX_RUN_NOT_OBSERVED_HOLD')
    def test_duplicate_job_rejected(self):
        self.jobs.append(self.jobs[-1])
        self.assertEqual(self.check()['classification'],'MATRIX_EVIDENCE_QUARANTINE_HOLD')
    def test_duplicate_zip_member_rejected(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:
            z.writestr('phase-405.json','{}');z.writestr('extra.txt','x')
        with self.assertRaisesRegex(ValueError,'ZIP_MEMBER_COUNT'):
            m.decode_artifact(b.getvalue(),405)
    def test_unknown_historical_status(self):
        original=self.report
        self.report=lambda p:{**original(p),'classification':'PASS'}
        self.assertEqual(self.check()['correlated_passes'],0)
    def test_no_foreign_host(self):
        with self.assertRaisesRegex(ValueError,'API_URL_DENIED'):
            m.request('https://attacker.example/path',lambda _:b'x')
    def test_run_incomplete_unknown(self):
        self.run['status']='queued'
        self.assertEqual(self.check()['classification'],'MATRIX_RUN_INCOMPLETE_HOLD')
    def test_receipt_digest_exact_bytes(self):
        r=self.check()['phases'][0]
        self.assertEqual(len(r['receipt_sha256']),64)
        self.assertEqual(len(r['archive_sha256']),64)
    def test_no_historical_promotion(self):
        r=self.check()
        self.assertFalse(r['trusted_timestamp_verified'])
        self.assertFalse(r['historical_finality_verified'])


if __name__ == '__main__':
    unittest.main()
