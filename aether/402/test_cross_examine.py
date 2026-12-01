import json,unittest
import cross_examine as m

class CrossExamine402(unittest.TestCase):
 def setUp(self):
  self.target_id=158001
  self.intake={"classification":"HOSTED_SUCCESS_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD",
    "source_run_id":9901,"source_attempt":1,"artifact_id":7855,
    "report_sha256":"a"*64,"source_report_classification":"HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD",
    "target_commit":m.TARGET_SHA,"target_run_id":self.target_id,
    "operational_authority":"HOLD","physical_act_allowed":False,
    "independent_custody_verified":False,"trusted_timestamp_verified":False,
    "historical_finality_verified":False}
  self.run={"id":self.target_id,"head_sha":m.TARGET_SHA,
    "path":m.TARGET_WORKFLOW+"@refs/heads/main",
    "event":"push","run_attempt":2,"status":"completed",
    "conclusion":"success"}
  self.steps=[{"name":name,"status":"completed","conclusion":"success","number":i+1}
    for i,name in enumerate(m.REQUIRED)]
  self.job={"id":111,"run_id":self.target_id,"run_attempt":2,
    "status":"completed","conclusion":"success","steps":self.steps}
  self.jobs={"total_count":1,"jobs":[self.job]}
 def transport(self,url):
  return json.dumps(self.jobs if "/jobs?" in url else self.run).encode()
 def check(self):return m.reconcile(self.intake,self.transport)
 def test_matched_success_is_still_hold(self):
  r=self.check()
  self.assertEqual(r["classification"],"HOSTED_SUCCESS_CROSSCHECKED_HOLD")
  self.assertEqual(r["required_steps_confirmed"],5)
  self.assertFalse(r["independent_custody_verified"])
 def test_missing_artifact_classification_stays_unknown(self):
  self.intake["classification"]="SOURCE_RUN_NOT_OBSERVED_HOLD"
  self.assertEqual(self.check()["classification"],"RUN_NOT_OBSERVED_HOLD")
 def test_no_target_run_id_stays_unknown(self):
  self.intake["target_run_id"]=None
  self.assertEqual(self.check()["classification"],"RUN_NOT_OBSERVED_HOLD")
 def test_wrong_original_sha(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_wrong_original_workflow(self):
  self.run["path"]=".github/workflows/unrelated.yml"
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_wrong_run_id(self):
  self.run["id"]=87
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_wrong_job_attempt(self):
  self.job["run_attempt"]=1
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_wrong_job_run_id(self):
  self.job["run_id"]=876
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_false_success_claim(self):
  self.run["conclusion"]="failure"
  r=self.check()
  self.assertEqual(r["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
  self.assertIn("SUCCESS_CLAIM_CONTRADICTS_ORIGINAL",r["reason"])
 def test_failure_report_matches_failed_step(self):
  self.intake["classification"]="HOSTED_FAILURE_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD"
  self.intake["failure_step_name"]=m.REQUIRED[0]
  self.run["conclusion"]="failure"
  self.job["conclusion"]="failure"
  self.steps[0]["conclusion"]="failure"
  self.assertEqual(self.check()["classification"],"HOSTED_FAILURE_CROSSCHECKED_HOLD")
 def test_failure_step_mismatch(self):
  self.intake["classification"]="HOSTED_FAILURE_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD"
  self.intake["failure_step_name"]=m.REQUIRED[1]
  self.run["conclusion"]="failure";self.job["conclusion"]="failure"
  self.steps[0]["conclusion"]="failure"
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_unverified_failure_claim_on_pass(self):
  self.intake["classification"]="HOSTED_FAILURE_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD"
  self.intake["failure_step_name"]=m.REQUIRED[0]
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_removed_required_step(self):
  self.steps.pop()
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_duplicated_step(self):
  self.steps.append(self.steps[0])
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_job_page_truncation(self):
  self.jobs["total_count"]=101
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_multiple_qualification_jobs(self):
  self.jobs={"total_count":2,"jobs":[self.job,self.job]}
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_authority_escalation_rejected(self):
  self.intake["operational_authority"]="PASS"
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_target_commit_substitution(self):
  self.intake["target_commit"]="b"*40
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_bad_api_json(self):
  r=m.reconcile(self.intake,lambda _:b"not-json")
  self.assertEqual(r["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_remote_api_failure(self):
  def fail(_):raise OSError("remote unavailable")
  self.assertEqual(m.reconcile(self.intake,fail)["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_unbound_event(self):
  self.run["event"]="pull_request"
  self.assertEqual(self.check()["classification"],"CROSS_EXAMINATION_QUARANTINE_HOLD")
 def test_finality_not_promoted(self):
  r=self.check()
  for key in ("trusted_timestamp_verified","historical_finality_verified",
              "independently_authenticated_bootstrap","physical_act_allowed"):
   self.assertFalse(r[key])
 def test_same_process_fetch_then_recheck(self):
  result=m.combined_query(9901,artifact_fetch=lambda _:self.intake,transport=self.transport)
  self.assertEqual(result["classification"],"HOSTED_SUCCESS_CROSSCHECKED_HOLD")
 def test_missing_source_artifact(self):
  def unavailable(_):raise OSError("missing")
  result=m.combined_query(9901,artifact_fetch=unavailable,transport=self.transport)
  self.assertEqual(result["classification"],"ARTIFACT_FETCH_QUARANTINE_HOLD")
 def test_source_run_not_observed(self):
  self.assertEqual(m.combined_query(None)["classification"],"RUN_NOT_OBSERVED_HOLD")
if __name__=="__main__":unittest.main()
