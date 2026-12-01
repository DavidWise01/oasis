import json,unittest
import job_reconciliation as m

class Jobs400(unittest.TestCase):
 def setUp(self):
  self.run_id=456
  self.run={"id":456,"head_sha":m.COMMIT,"path":m.WORKFLOW+"@refs/heads/main",
   "event":"push","run_attempt":2,"status":"completed","conclusion":"success",
   "html_url":"https://github.com/DavidWise01/oasis/actions/runs/456"}
  self.steps=[{"number":i+1,"name":name,"status":"completed","conclusion":"success"}
   for i,name in enumerate(m.REQUIRED)]
  self.job={"id":111,"run_id":456,"run_attempt":2,"status":"completed",
   "conclusion":"success","steps":self.steps}
  self.jobs={"total_count":1,"jobs":[self.job]}
  self.log=b"one step\nError: metadata digest mismatch\nAuthorization: Bearer EXAMPLE\n"
 def fetch(self,url):
  if url.endswith("/logs"):return self.log
  if "/jobs?" in url:return json.dumps(self.jobs).encode()
  return json.dumps(self.run).encode()
 def assess(self):return m.assess(self.run_id,self.fetch)
 def test_successful_steps_are_still_hold(self):
  x=self.assess()
  self.assertEqual(x["classification"],"HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD")
  self.assertEqual(x["required_steps_successful"],5)
  self.assertFalse(x["independent_custody_verified"])
 def test_unknown_run_id(self):
  self.assertEqual(m.assess(None)["classification"],"RUN_ID_UNKNOWN_HOLD")
 def test_wrong_commit(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.assess()["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_run_id(self):
  self.run["id"]=789
  self.assertEqual(self.assess()["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_workflow(self):
  self.run["path"]=".github/workflows/other.yml"
  self.assertEqual(self.assess()["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_unbound_event(self):
  self.run["event"]="pull_request"
  self.assertEqual(self.assess()["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_in_progress(self):
  self.run["status"]="in_progress"
  self.assertEqual(self.assess()["classification"],"HOSTED_RUN_INCOMPLETE_HOLD")
 def test_failed_run_identifies_step(self):
  self.run["conclusion"]="failure"
  self.job["conclusion"]="failure"
  self.steps[0]["conclusion"]="failure"
  x=self.assess()
  self.assertEqual(x["classification"],"HOSTED_RUN_FAILURE_EVIDENCE_HOLD")
  self.assertEqual(x["failed_steps"][0]["step"],m.REQUIRED[0])
  self.assertIn("metadata digest mismatch",x["redacted_failure_excerpt"])
  self.assertNotIn("EXAMPLE",x["redacted_failure_excerpt"])
 def test_failed_run_no_logs(self):
  self.run["conclusion"]="failure";self.steps[0]["conclusion"]="failure"
  x=m.assess(self.run_id,self.fetch,fetch_logs=False)
  self.assertNotIn("first_failure_log_sha256",x)
 def test_cancelled_step(self):
  self.run["conclusion"]="cancelled";self.steps[0]["conclusion"]="cancelled"
  self.assertEqual(self.assess()["failed_steps"][0]["conclusion"],"cancelled")
 def test_wrong_job_run(self):
  self.job["run_id"]=99
  self.assertEqual(self.assess()["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_attempt(self):
  self.job["run_attempt"]=1
  self.assertEqual(self.assess()["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_partial_job_page(self):
  self.jobs["total_count"]=101
  self.assertEqual(self.assess()["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_missing_step(self):
  self.steps.pop()
  self.assertEqual(self.assess()["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_failed_step_under_successful_run(self):
  self.steps[0]["conclusion"]="failure"
  self.assertEqual(self.assess()["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_failure_log_unavailable(self):
  self.run["conclusion"]="failure";self.steps[0]["conclusion"]="failure"
  def refuse(url):
   if url.endswith("/logs"):raise OSError("access denied")
   return self.fetch(url)
  self.assertEqual(m.assess(self.run_id,refuse)["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_bad_response_json(self):
  self.assertEqual(m.assess(self.run_id,lambda _:b"invalid")["classification"],"RUN_EVIDENCE_QUARANTINE_HOLD")
 def test_run_path_accepts_ref(self):
  self.assertEqual(self.assess()["classification"],"HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD")
 def test_no_external_url(self):
  with self.assertRaisesRegex(ValueError,"URL_NOT_ALLOWED"):
   m.request("https://hostile.example/file",self.fetch)
 def test_redact_sensitive_line(self):
  s=m.sanitize("value\nAuthorization Bearer ABC\nnormal")
  self.assertNotIn("ABC",s)
  self.assertIn("[redacted",s)
 def test_no_historical_authority(self):
  x=self.assess()
  for k in ("historical_finality_verified","trusted_timestamp_verified","physical_act_allowed"):
   self.assertFalse(x[k])
 def test_discover_exact_push_run(self):
  source={"total_count":1,"workflow_runs":[self.run]}
  answer=m.discover(lambda _:json.dumps(source).encode())
  self.assertEqual(answer,456)
 def test_discover_no_runs_unknown(self):
  source={"total_count":0,"workflow_runs":[]}
  self.assertIsNone(m.discover(lambda _:json.dumps(source).encode()))
 def test_discover_truncation_quarantined(self):
  source={"total_count":101,"workflow_runs":[self.run]}
  with self.assertRaisesRegex(ValueError,"RUNS_PAGINATION_UNRESOLVED"):
   m.discover(lambda _:json.dumps(source).encode())
if __name__=="__main__":unittest.main()
