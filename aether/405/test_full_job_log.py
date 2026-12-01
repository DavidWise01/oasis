import json,unittest
import full_job_log as m

class FullLog405(unittest.TestCase):
 def setUp(self):
  self.run_id=405003
  self.run={"id":self.run_id,"head_sha":m.COMMIT,"path":m.WORKFLOW+"@refs/heads/main",
            "event":"push","run_attempt":1,"status":"completed",
            "conclusion":"success","html_url":"https://github.com/DavidWise01/oasis/actions/runs/405003"}
  self.job={"id":987,"run_id":self.run_id,"run_attempt":1,
            "status":"completed","conclusion":"success",
            "steps":[{"name":"Execute six frozen checks and write bounded diagnostic",
                      "status":"completed","conclusion":"success"}]}
  self.jobs={"total_count":1,"jobs":[self.job]}
  self.discovery={"total_count":1,"workflow_runs":[{**self.run,"created_at":"2026-11-30T23:00:00Z"}]}
  self.log=b"test details\n6 checks qualified\n"
 def fetch(self,url):
  if url.endswith("/logs"):return self.log
  if "/jobs?" in url:return json.dumps(self.jobs).encode()
  if "/workflows/" in url:return json.dumps(self.discovery).encode()
  return json.dumps(self.run).encode()
 def inspect(self):return m.inspect(self.run_id,self.fetch)
 def test_real_byte_scope(self):
  r=self.inspect()
  self.assertEqual(r["classification"],"COMPLETE_BOUNDED_HOSTED_LOG_OBSERVED_HOLD")
  self.assertEqual(r["log_sha256"],m.digest(self.log))
  self.assertEqual(r["log_bytes"],len(self.log))
  self.assertFalse(r["independent_custody_verified"])
 def test_discovery_exact_match(self):
  self.assertEqual(m.find_run(self.fetch),self.run_id)
 def test_no_run_found(self):
  self.discovery={"total_count":0,"workflow_runs":[]}
  self.assertEqual(m.assess(transport=self.fetch)["classification"],"RUN_NOT_OBSERVED_HOLD")
 def test_incomplete_discovery_page(self):
  self.discovery["total_count"]=101
  self.assertEqual(m.assess(transport=self.fetch)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_commit(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(m.assess(self.run_id,self.fetch)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_workflow(self):
  self.run["path"]=".github/workflows/other.yml"
  self.assertEqual(m.assess(self.run_id,self.fetch)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_incomplete_run(self):
  self.run["status"]="in_progress"
  self.assertEqual(self.inspect()["classification"],"RUN_INCOMPLETE_HOLD")
 def test_unmatched_attempt(self):
  self.job["run_attempt"]=2
  self.assertEqual(m.assess(self.run_id,self.fetch)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_no_diagnostic_step(self):
  self.job["steps"]=[]
  self.assertEqual(m.assess(self.run_id,self.fetch)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_incomplete_diagnostic_step(self):
  self.job["steps"][0]["status"]="queued"
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_STEP_INCOMPLETE_HOLD")
 def test_duplicate_matching_job(self):
  self.jobs={"total_count":2,"jobs":[self.job,self.job]}
  self.assertEqual(m.assess(self.run_id,self.fetch)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_full_log_size_cap(self):
  self.log=b"x"*(m.MAXLOG+1)
  self.assertEqual(m.assess(self.run_id,self.fetch)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_reported_success_crosscheck(self):
  claim={"source_run_id":self.run_id,"source_commit":m.COMMIT,
         "classification":"ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD"}
  self.assertEqual(m.inspect(self.run_id,self.fetch,claim)["classification"],
                   "COMPLETE_LOG_AND_DIAGNOSTIC_STATUS_CROSSCHECKED_HOLD")
 def test_success_claim_with_failure_rejected(self):
  self.job["steps"][0]["conclusion"]="failure";self.run["conclusion"]="failure"
  claim={"source_run_id":self.run_id,"source_commit":m.COMMIT,
         "classification":"ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD"}
  self.assertEqual(m.assess(self.run_id,self.fetch,claim)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_failure_claim_with_success_rejected(self):
  claim={"source_run_id":self.run_id,"source_commit":m.COMMIT,
         "classification":"REKOR_SIGNATURE_INVESTIGATION_HOLD"}
  self.assertEqual(m.assess(self.run_id,self.fetch,claim)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_matching_failure_claim(self):
  self.run["conclusion"]="failure";self.job["conclusion"]="failure"
  self.job["steps"][0]["conclusion"]="failure"
  claim={"source_run_id":self.run_id,"source_commit":m.COMMIT,
         "classification":"TUF_CHAIN_INVESTIGATION_HOLD"}
  self.assertEqual(m.inspect(self.run_id,self.fetch,claim)["classification"],
                   "COMPLETE_LOG_AND_DIAGNOSTIC_STATUS_CROSSCHECKED_HOLD")
 def test_report_wrong_source(self):
  claim={"source_run_id":3,"source_commit":m.COMMIT,
         "classification":"ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD"}
  self.assertEqual(m.assess(self.run_id,self.fetch,claim)["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_unavailable_api_quarantine(self):
  self.assertEqual(m.assess(self.run_id,lambda _:b"oops")["classification"],"LOG_EVIDENCE_QUARANTINE_HOLD")
 def test_unapproved_api_host(self):
  with self.assertRaisesRegex(ValueError,"URL_NOT_ALLOWED"):
   m.get("https://attacker.example/secrets",self.fetch)
 def test_no_independent_time_from_matching_logs(self):
  r=self.inspect()
  self.assertFalse(r["historical_finality_verified"])
  self.assertFalse(r["trusted_timestamp_verified"])
if __name__=="__main__":unittest.main()
