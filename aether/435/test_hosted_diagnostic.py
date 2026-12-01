import copy
import json
import unittest
import urllib.error
import hosted_diagnostic as q

class HostedDiagnostic435(unittest.TestCase):
    def setUp(self):
        self.wf={'id':435,'path':q.PATH,'state':'active'}
        self.run={'id':999,'run_attempt':2,'head_sha':q.SHA,'workflow_id':435,
                  'path':q.PATH,'event':'push','status':'completed','conclusion':'failure'}
        self.job={'id':888,'run_id':999,'run_attempt':2,'name':q.JOB,
                  'status':'completed','conclusion':'failure',
                  'steps':[{'number':1,'name':'checkout','conclusion':'success'},
                           {'number':2,'name':'Run regression','conclusion':'failure'}]}
        self.runs={'total_count':1,'workflow_runs':[self.run]}
        self.jobs={'total_count':1,'jobs':[self.job]}
    def get(self,path):
        if '/runs/' in path:return self.jobs
        if '/runs?' in path:return self.runs
        return self.wf
    def test_original_failed_step_evidenced(self):
        r=q.observe(self.get)
        self.assertEqual(r['classification'],'ORIGINAL_FAILED_STEP_OBSERVED_HOLD')
        self.assertEqual(r['first_nonpassing_step']['name'],'Run regression')
    def test_registered_without_exact_run(self):
        self.runs={'total_count':0,'workflow_runs':[]}
        self.assertEqual(q.observe(self.get)['classification'],'REGISTERED_EXACT_RUN_UNOBSERVED_HOLD')
    def test_registered_but_disabled(self):
        self.wf['state']='disabled_manually'
        self.assertEqual(q.observe(self.get)['workflow_state'],'disabled_manually')
    def test_workflow_404_unknown(self):
        def unavailable(path):raise urllib.error.HTTPError(path,404,'Not found',{},None)
        self.assertEqual(q.observe(unavailable)['classification'],'REGISTRATION_HTTP_UNKNOWN_HOLD')
    def test_workflow_403_unknown(self):
        def denied(path):raise urllib.error.HTTPError(path,403,'Forbidden',{},None)
        self.assertEqual(q.observe(denied)['http_status'],403)
    def test_unreachable(self):
        def down(path):raise urllib.error.URLError('unreachable')
        self.assertEqual(q.observe(down)['classification'],'REGISTRATION_TRANSPORT_UNAVAILABLE_HOLD')
    def test_partial_runs_page(self):
        self.runs['total_count']=200
        self.assertEqual(q.observe(self.get)['classification'],'HOSTED_DIAGNOSTIC_QUARANTINE_HOLD')
    def test_source_commit_fork_not_admitted(self):
        self.run['head_sha']='f'*40
        self.assertEqual(q.observe(self.get)['classification'],'REGISTERED_EXACT_RUN_UNOBSERVED_HOLD')
    def test_run_id_mismatch(self):
        self.job['run_id']=111
        self.assertEqual(q.observe(self.get)['classification'],'HOSTED_DIAGNOSTIC_QUARANTINE_HOLD')
    def test_no_matching_named_job(self):
        self.job['name']='other'
        self.assertEqual(q.observe(self.get)['classification'],'EXACT_JOB_NOT_UNIQUELY_OBSERVED_HOLD')
    def test_failed_job_without_step(self):
        self.job['steps']=[{'number':1,'name':'checkout','conclusion':'success'}]
        self.assertEqual(q.observe(self.get)['classification'],'NONPASS_WITHOUT_FAILED_STEP_HOLD')
    def test_exact_success_not_artifact_pass(self):
        self.job['conclusion']='success'
        r=q.observe(self.get)
        self.assertEqual(r['classification'],'EXACT_ORIGINAL_JOB_SUCCESS_OBSERVED_HOLD')
        self.assertFalse(r['artifact_bytes_verified'])
    def test_not_completed(self):
        self.job['status']='queued'
        self.assertEqual(q.observe(self.get)['classification'],'EXACT_JOB_NOT_COMPLETED_HOLD')
    def test_wrong_workflow_path(self):
        self.wf['path']='.github/workflows/other.yml'
        self.assertEqual(q.observe(self.get)['classification'],'HOSTED_DIAGNOSTIC_QUARANTINE_HOLD')
    def test_wrong_workflow_id_in_run(self):
        self.run['workflow_id']=123
        self.assertEqual(q.observe(self.get)['classification'],'HOSTED_DIAGNOSTIC_QUARANTINE_HOLD')
    def test_hold_preserved(self):
        r=q.observe(self.get)
        self.assertFalse(r['physical_act_allowed'])
        self.assertFalse(r['historical_finality_verified'])
        self.assertFalse(r['independent_custody_verified'])

if __name__=='__main__':unittest.main()
