import unittest
import urllib.error
import blocker as m

class Blocker444(unittest.TestCase):
    def setUp(self):
        self.w={'id':444,'path':m.WORKFLOW,'state':'active'}
        self.r={'id':500,'run_attempt':2,'workflow_id':444,'path':m.WORKFLOW,'head_sha':m.PIN,'status':'completed','conclusion':'success'}
        self.j={'id':501,'run_id':500,'run_attempt':2,'name':m.JOB,'status':'completed','conclusion':'success','steps':[]}
        self.a={'id':502,'name':m.ARTIFACT,'expired':False,'workflow_run':{'id':500}}
        self.runs={'total_count':1,'workflow_runs':[self.r]};self.jobs={'total_count':1,'jobs':[self.j]};self.arts={'total_count':1,'artifacts':[self.a]}
    def get(self,path):
        if '/attempts/' in path:return self.jobs
        if '/artifacts?' in path:return self.arts
        if '/runs?' in path:return self.runs
        return self.w
    def test_source_metadata(self):
        x=m.classify(self.get);self.assertEqual(x['classification'],'EXACT_JOB_AND_ARTIFACT_METADATA_OBSERVED_BYTES_UNVERIFIED_HOLD');self.assertFalse(x['artifact_bytes_observed'])
    def test_http_404_unknown(self):
        def f(path):raise urllib.error.HTTPError(path,404,'missing',{},None)
        self.assertEqual(m.classify(f)['classification'],'REGISTRATION_HTTP_UNAVAILABLE_HOLD')
    def test_http_403_unknown(self):
        def f(path):raise urllib.error.HTTPError(path,403,'denied',{},None)
        self.assertEqual(m.classify(f)['status_code'],403)
    def test_transport_failure(self):
        def f(path):raise urllib.error.URLError('blocked')
        self.assertEqual(m.classify(f)['classification'],'REGISTRATION_TRANSPORT_UNAVAILABLE_HOLD')
    def test_disabled_workflow(self):
        self.w['state']='disabled_manually';self.assertEqual(m.classify(self.get)['classification'],'WORKFLOW_NOT_ACTIVE_HOLD')
    def test_no_run(self):
        self.runs={'total_count':0,'workflow_runs':[]};self.assertEqual(m.classify(self.get)['classification'],'EXACT_PINNED_RUN_NOT_OBSERVED_HOLD')
    def test_partial_page(self):
        self.runs['total_count']=102;self.assertEqual(m.classify(self.get)['classification'],'RUN_PAGE_INCOMPLETE_HOLD')
    def test_multiple_runs(self):
        self.runs={'total_count':2,'workflow_runs':[self.r,dict(self.r,id=501)]}
        self.assertEqual(m.classify(self.get)['classification'],'MULTIPLE_PINNED_RUNS_HOLD')
    def test_running_job(self):
        self.j['status']='in_progress';self.assertEqual(m.classify(self.get)['classification'],'PINNED_JOB_NOT_COMPLETED_HOLD')
    def test_failed_step(self):
        self.j['conclusion']='failure';self.j['steps']=[{'number':1,'name':'Checkout','conclusion':'success'},{'number':2,'name':'Acquire real bytes','conclusion':'failure'}]
        x=m.classify(self.get);self.assertEqual(x['classification'],'ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD');self.assertEqual(x['first_step']['number'],2)
    def test_no_failed_step(self):
        self.j['conclusion']='failure';self.assertEqual(m.classify(self.get)['classification'],'FAILED_JOB_FIRST_STEP_UNQUALIFIED_HOLD')
    def test_missing_artifact(self):
        self.arts={'total_count':0,'artifacts':[]};self.assertEqual(m.classify(self.get)['classification'],'ORIGINAL_ARTIFACT_NOT_UNIQUE_HOLD')
    def test_expired_artifact(self):
        self.a['expired']=True;self.assertEqual(m.classify(self.get)['classification'],'ARTIFACT_IDENTITY_FORK_HOLD')
    def test_wrong_run(self):
        self.r['workflow_id']=9;self.assertEqual(m.classify(self.get)['classification'],'RUN_IDENTITY_FORK_HOLD')
    def test_wrong_attempt(self):
        self.j['run_attempt']=1;self.assertEqual(m.classify(self.get)['classification'],'JOB_IDENTITY_FORK_HOLD')
    def test_hold_authority(self):self.assertFalse(m.classify(self.get)['historical_finality_verified'])

if __name__=='__main__':unittest.main()
