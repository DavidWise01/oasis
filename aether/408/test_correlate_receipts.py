import json,tempfile,unittest
from pathlib import Path
import correlate_receipts as m

class Correlate408(unittest.TestCase):
 def setUp(self):
  base={"operational_authority":"HOLD","physical_act_allowed":False,
   "independent_custody_verified":False,"trusted_timestamp_verified":False,
   "historical_finality_verified":False}
  self.recovery={**base,"classification":"REGISTERED_RUN_AND_FULL_LOG_CROSSCHECKED_HOLD",
   "run_id":2345,"run_attempt":2,"job_id":5432,
   "complete_received_log_sha256":"a"*64,"received_log_bytes":4096,
   "github_job_conclusion":"success","github_run_conclusion":"success"}
  self.joblog={**base,"classification":"COMPLETE_BOUNDED_HOSTED_LOG_OBSERVED_HOLD",
   "run_id":2345,"attempt":2,"job_id":5432,"source_run_commit":m.SOURCE_SHA,
   "log_sha256":"a"*64,"log_bytes":4096,"log_scope":m.LOG_SCOPE,
   "job_conclusion":"success","step_conclusion":"success"}
  self.diagnostic={**base,"classification":m.GOOD_DIAGNOSTIC,
   "source_run_id":2345,"source_commit":m.SOURCE_SHA,
   "passed_checks":6,"failed_or_unknown_checks":0,"first_nonpassing_check":None,
   "source_diagnostic_report_sha256":"b"*64}
 def check(self):return m.assess(self.recovery,self.joblog,self.diagnostic)
 def failure(self,category="TUF_CHAIN_INVESTIGATION_HOLD"):
  self.diagnostic.update(classification=category,first_nonpassing_check=m.FAILURES[category],
    passed_checks=5,failed_or_unknown_checks=1)
  self.joblog.update(step_conclusion="failure",job_conclusion="failure")
  self.recovery.update(github_job_conclusion="failure",github_run_conclusion="failure")
 def test_consistent_success_still_hold(self):
  r=self.check()
  self.assertEqual(r["classification"],"THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD")
  self.assertFalse(r["independent_custody_verified"])
 def test_consistent_failure_still_hold(self):
  self.failure()
  self.assertEqual(self.check()["classification"],"THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD")
 def test_every_failure_category(self):
  for label in m.FAILURES:
   with self.subTest(label=label):
    self.setUp();self.failure(label)
    self.assertEqual(self.check()["first_nonpassing_check"],m.FAILURES[label])
 def test_missing_recovery_is_not_failure(self):
  self.assertEqual(m.assess(None,self.joblog,self.diagnostic)["classification"],"MISSING_EVIDENCE_HOLD")
 def test_missing_log(self):
  self.assertEqual(m.assess(self.recovery,None,self.diagnostic)["classification"],"MISSING_EVIDENCE_HOLD")
 def test_missing_diagnostic(self):
  self.assertEqual(m.assess(self.recovery,self.joblog,None)["classification"],"MISSING_EVIDENCE_HOLD")
 def test_false_run_id(self):
  self.joblog["run_id"]=33
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_false_attempt(self):
  self.joblog["attempt"]=1
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_false_job_id(self):
  self.recovery["job_id"]=2
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_changed_log_digest(self):
  self.joblog["log_sha256"]="f"*64
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_invalid_log_digest(self):
  self.joblog["log_sha256"]="not-a-sha"
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_false_log_length(self):
  self.joblog["log_bytes"]=1
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_truncated_log_scope(self):
  self.joblog["log_scope"]="TRUNCATED_STDOUT"
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_recovery_provenance_fork(self):
  self.joblog["source_run_commit"]="f"*40
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_diagnostic_provenance_fork(self):
  self.diagnostic["source_commit"]="f"*40
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_failure_report_successful_job_rejected(self):
  self.failure();self.recovery["github_run_conclusion"]="success"
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_success_report_failed_job_rejected(self):
  self.joblog["step_conclusion"]="failure"
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_first_failure_category_fork(self):
  self.failure();self.diagnostic["first_nonpassing_check"]="unified_real_evidence"
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_fake_success_count(self):
  self.diagnostic["passed_checks"]=5
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_recovery_authority_forged(self):
  self.recovery["operational_authority"]="PASS"
  self.assertEqual(self.check()["classification"],"THREE_WAY_EVIDENCE_QUARANTINE_HOLD")
 def test_write_once_and_digest(self):
  with tempfile.TemporaryDirectory() as t:
   path=Path(t)/"receipt.json";result=self.check()
   digest=m.write_once(path,result)
   self.assertEqual(digest,m.sha(path.read_bytes()))
   with self.assertRaises(FileExistsError):m.write_once(path,result)
 def test_input_symlink_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   src=Path(t)/"source.json";src.write_text(json.dumps(self.recovery))
   alias=Path(t)/"alias.json";alias.symlink_to(src)
   with self.assertRaisesRegex(ValueError,"INPUT_SYMLINK"):m.read(alias)
 def test_no_historical_finality_claim(self):
  self.failure("REKOR_SIGNATURE_INVESTIGATION_HOLD");result=self.check()
  self.assertFalse(result["trusted_timestamp_verified"])
  self.assertFalse(result["historical_finality_verified"])
if __name__=="__main__":unittest.main()
