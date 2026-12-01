import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import ci_evidence as q
class CI399(unittest.TestCase):
 def setUp(self):
  self.run={"id":12345,"run_attempt":2,"head_sha":q.EXPECTED_COMMIT,
   "path":q.EXPECTED_PATH,"event":"push","created_at":"2026-11-30T23:20:00Z",
   "status":"completed","conclusion":"success",
   "html_url":"https://github.com/DavidWise01/oasis/actions/runs/12345"}
  self.runs={"total_count":1,"workflow_runs":[self.run]}
  steps=[{"name":name,"status":"completed","conclusion":"success"}
   for name in q.REQUIRED_STEPS]
  self.jobs={"total_count":1,"jobs":[{"id":900,"run_id":12345,
   "run_attempt":2,"status":"completed","conclusion":"success","steps":steps}]}
 def transport(self,url):
  return json.dumps(self.jobs if "/jobs?" in url else self.runs).encode()
 def query(self):return q.query(self.transport)
 def test_valid_run_still_hold(self):
  x=self.query()
  self.assertEqual(x["classification"],"HOSTED_AETHER398_STEPS_CONFIRMED_HOLD")
  self.assertEqual(x["qualification_steps_confirmed"],5)
  self.assertFalse(x["independent_custody_verified"])
 def test_no_runs_does_not_infer_failure(self):
  self.runs={"total_count":0,"workflow_runs":[]}
  self.assertEqual(self.query()["classification"],"NO_MATCHING_HOSTED_RUN_OBSERVED_HOLD")
 def test_failed_run_status(self):
  self.run["conclusion"]="failure"
  self.assertEqual(self.query()["classification"],"HOSTED_CI_FAILURE_HOLD")
 def test_pending_run(self):
  self.run["status"]="in_progress";self.run["conclusion"]=None
  self.assertEqual(self.query()["classification"],"HOSTED_RUN_INCOMPLETE_HOLD")
 def test_bad_sha(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_bad_workflow_path(self):
  self.run["path"]=".github/workflows/other.yml"
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_bad_event(self):
  self.run["event"]="pull_request"
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_missing_step(self):
  self.jobs["jobs"][0]["steps"].pop()
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_failed_cryptographic_step(self):
  self.jobs["jobs"][0]["steps"][0]["conclusion"]="failure"
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_failed_job(self):
  self.jobs["jobs"][0]["conclusion"]="failure"
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_job_run(self):
  self.jobs["jobs"][0]["run_id"]=12346
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_job_attempt(self):
  self.jobs["jobs"][0]["run_attempt"]=1
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_duplicate_steps(self):
  self.jobs["jobs"][0]["steps"].append(self.jobs["jobs"][0]["steps"][0])
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_run_pagination_unresolved(self):
  self.runs["total_count"]=101
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_job_pagination_unresolved(self):
  self.jobs["total_count"]=101
  self.assertEqual(self.query()["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_unauthorized_api_error(self):
  def fail(_):raise OSError("401 Authorization failed")
  self.assertEqual(q.query(fail)["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_invalid_json(self):
  self.assertEqual(q.query(lambda _:b"not-json")["classification"],"CI_EVIDENCE_QUARANTINE_HOLD")
 def test_other_domain_denied(self):
  with self.assertRaisesRegex(ValueError,"URL_NOT_ALLOWLISTED"):
   q.request_json("https://attacker.example/github",self.transport)
 def test_latest_attempt_preferred(self):
  old={**self.run,"id":12344,"created_at":"2026-11-30T23:00:00Z","run_attempt":1,
    "conclusion":"failure"}
  self.runs={"total_count":2,"workflow_runs":[old,self.run]}
  self.assertEqual(self.query()["run_id"],12345)
 def test_no_authority_promotion(self):
  x=self.query()
  self.assertFalse(x["github_ci_execution_independently_attested"])
  self.assertFalse(x["trusted_timestamp_verified"])
  self.assertEqual(x["operational_authority"],"HOLD")
if __name__=="__main__":unittest.main()
