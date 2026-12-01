import json,tempfile,unittest
from pathlib import Path
import acquire_and_correlate as q

class Acquisition409(unittest.TestCase):
 def setUp(self):
  self.calls=[]
  self.rid=41009
  self.reg={"classification":"WORKFLOW_RUN_IDENTIFIED_HOLD",
   "operational_authority":"HOLD","physical_act_allowed":False,
   "source_commit":q.registry.COMMIT,"workflow_path":".github/workflows/"+q.registry.WORKFLOW,
   "workflow_state":"active","matched_run_id":self.rid,
   "matched_run_attempt":1,"run_status":"completed","run_conclusion":"success"}
  self.log={"classification":"COMPLETE_BOUNDED_HOSTED_LOG_OBSERVED_HOLD",
   "operational_authority":"HOLD","physical_act_allowed":False,
   "independent_custody_verified":False,"trusted_timestamp_verified":False,
   "historical_finality_verified":False,
   "run_id":self.rid,"attempt":1,"job_id":78,
   "source_run_commit":q.full_log.COMMIT,
   "log_sha256":"a"*64,"log_bytes":819,
   "log_scope":q.full_log.LOG_SCOPE if hasattr(q.full_log,"LOG_SCOPE") else "ENTIRE_RECEIVED_JOB_LOG_WITHIN_8_MIB_BOUND",
   "job_conclusion":"success","step_conclusion":"success"}
  self.diag={"classification":"ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD",
   "operational_authority":"HOLD","physical_act_allowed":False,
   "independent_custody_verified":False,"trusted_timestamp_verified":False,
   "historical_finality_verified":False,
   "source_run_id":self.rid,"source_commit":q.full_log.COMMIT,
   "first_nonpassing_check":None,"passed_checks":6,
   "failed_or_unknown_checks":0,
   "source_diagnostic_report_sha256":"b"*64}
 def runit(self):
  return q.acquire(lambda:self.reg,
   lambda run:(self.calls.append(("log",run)) or self.log),
   lambda run:(self.calls.append(("diagnostic",run)) or self.diag),fixture=True)
 def test_consistent_fixture_cannot_claim_live(self):
  r=self.runit()
  self.assertEqual(r["classification"],"SIMULATED_THREE_WAY_CORRELATION_HOLD")
  self.assertEqual(r["original_correlation"],"THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD")
  self.assertFalse(r["independent_custody_verified"])
 def test_run_id_is_reused_exactly(self):
  self.runit();self.assertEqual(self.calls,[("log",self.rid),("diagnostic",self.rid)])
 def test_no_matching_run_skips_log(self):
  self.reg["classification"]="REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD"
  r=self.runit()
  self.assertEqual(r["classification"],"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD")
  self.assertEqual(self.calls,[])
 def test_disabled_workflow_stays_unknown(self):
  self.reg["classification"]="WORKFLOW_NOT_ACTIVE_HOLD"
  self.assertEqual(self.runit()["classification"],"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD")
 def test_unavailable_registration_quarantines(self):
  r=q.acquire(lambda:{"classification":"REGISTRATION_EVIDENCE_QUARANTINE_HOLD",
    "operational_authority":"HOLD","physical_act_allowed":False,"reason":"403"},
    lambda _:self.log,lambda _:self.diag,fixture=True)
  self.assertEqual(r["classification"],"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD")
 def test_registration_promoted_authority_rejected(self):
  self.reg["operational_authority"]="PASS"
  self.assertEqual(self.runit()["classification"],"AETHER409_ACQUISITION_QUARANTINE_HOLD")
 def test_wrong_registration_sha_rejected(self):
  self.reg["source_commit"]="f"*40
  self.assertEqual(self.runit()["classification"],"AETHER409_ACQUISITION_QUARANTINE_HOLD")
 def test_wrong_log_run_id_quarantined(self):
  self.log["run_id"]=999
  self.assertEqual(self.runit()["classification"],"AETHER409_LOG_NOT_QUALIFIED_HOLD")
 def test_wrong_log_attempt_quarantined(self):
  self.log["attempt"]=2
  self.assertEqual(self.runit()["classification"],"AETHER409_LOG_NOT_QUALIFIED_HOLD")
 def test_wrong_full_digest_quarantined(self):
  self.log["log_sha256"]="broken"
  self.assertEqual(self.runit()["classification"],"AETHER409_LOG_NOT_QUALIFIED_HOLD")
 def test_log_missing_skips_diagnostic(self):
  self.log["classification"]="RUN_NOT_OBSERVED_HOLD"
  r=self.runit()
  self.assertEqual(r["classification"],"AETHER409_LOG_NOT_QUALIFIED_HOLD")
  self.assertEqual(self.calls,[("log",self.rid)])
 def test_log_authority_escalation_blocked(self):
  self.log["physical_act_allowed"]=True
  self.assertEqual(self.runit()["classification"],"AETHER409_ACQUISITION_QUARANTINE_HOLD")
 def test_diagno_missing_no_false_success(self):
  self.diag["classification"]="RUN_NOT_OBSERVED_HOLD"
  self.assertEqual(self.runit()["classification"],"AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD")
 def test_diagnostic_wrong_commit_no_false_success(self):
  self.diag["source_commit"]="f"*40
  self.assertEqual(self.runit()["classification"],"AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD")
 def test_diagnostic_wrong_run_no_false_success(self):
  self.diag["source_run_id"]=999
  self.assertEqual(self.runit()["classification"],"AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD")
 def test_matching_failure_is_simulated(self):
  self.reg["run_conclusion"]="failure"
  self.log["job_conclusion"]="failure";self.log["step_conclusion"]="failure"
  self.diag.update(classification="REKOR_SIGNATURE_INVESTIGATION_HOLD",
    first_nonpassing_check="rekor_signed_checkpoint",
    passed_checks=5,failed_or_unknown_checks=1)
  r=self.runit()
  self.assertEqual(r["classification"],"SIMULATED_THREE_WAY_CORRELATION_HOLD")
  self.assertEqual(r["first_nonpassing_check"],"rekor_signed_checkpoint")
 def test_success_claim_failed_run_refused(self):
  self.reg["run_conclusion"]="failure"
  self.assertEqual(self.runit()["classification"],"AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD")
 def test_api_exception_remains_quarantine(self):
  def unavailable():raise OSError("network")
  self.assertEqual(q.acquire(unavailable,fixture=True)["classification"],
                   "AETHER409_ACQUISITION_QUARANTINE_HOLD")
 def test_create_only_report(self):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/"receipt.json"
   self.assertEqual(len(q.write_once(self.runit(),path)),64)
   with self.assertRaises(FileExistsError):q.write_once(self.runit(),path)
 def test_output_symlink_rejected(self):
  with tempfile.TemporaryDirectory() as directory:
   original=Path(directory)/"source";original.write_text("source")
   link=Path(directory)/"link";link.symlink_to(original)
   with self.assertRaisesRegex(ValueError,"OUTPUT_SYMLINK"):q.write_once(self.runit(),link)
 def test_finality_never_promoted(self):
  r=self.runit()
  self.assertFalse(r["trusted_timestamp_verified"])
  self.assertFalse(r["historical_finality_verified"])
  self.assertFalse(r["physical_act_allowed"])
if __name__=="__main__":unittest.main()
