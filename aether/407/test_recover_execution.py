import tempfile,unittest
from pathlib import Path
import recover_execution as m

class Recover407(unittest.TestCase):
 def setUp(self):
  self.calls=[]
  self.reg={"operational_authority":"HOLD","physical_act_allowed":False,
    "classification":"WORKFLOW_RUN_IDENTIFIED_HOLD",
    "source_commit":m.EXPECTED_COMMIT,
    "workflow_path":m.EXPECTED_WORKFLOW,"workflow_state":"active",
    "matched_run_id":1234,"matched_run_attempt":2,
    "run_status":"completed","run_conclusion":"success"}
  self.log={"operational_authority":"HOLD","physical_act_allowed":False,
    "classification":"COMPLETE_BOUNDED_HOSTED_LOG_OBSERVED_HOLD",
    "run_id":1234,"attempt":2,"source_run_commit":m.EXPECTED_COMMIT,
    "job_id":888,"log_sha256":"a"*64,"log_bytes":1024,
    "log_scope":"ENTIRE_RECEIVED_JOB_LOG_WITHIN_8_MIB_BOUND",
    "job_conclusion":"success"}
 def runit(self):
  return m.recover(lambda:self.reg,lambda rid:self.log)
 def test_matched_full_log_still_hold(self):
  r=self.runit()
  self.assertEqual(r["classification"],"REGISTERED_RUN_AND_FULL_LOG_CROSSCHECKED_HOLD")
  self.assertFalse(r["independent_custody_verified"])
 def test_no_registered_run(self):
  self.reg["classification"]="REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD"
  self.assertEqual(self.runit()["classification"],"REGISTERED_RUN_UNOBSERVED_HOLD")
 def test_disabled_registration(self):
  self.reg["classification"]="WORKFLOW_NOT_ACTIVE_HOLD";self.reg["workflow_state"]="disabled_manually"
  self.assertEqual(self.runit()["classification"],"WORKFLOW_INACTIVE_HOLD")
 def test_registration_quarantine(self):
  self.reg["classification"]="REGISTRATION_EVIDENCE_QUARANTINE_HOLD"
  self.assertEqual(self.runit()["classification"],"REGISTRATION_QUARANTINE_HOLD")
 def test_wrong_registration_commit(self):
  self.reg["source_commit"]="f"*40
  self.assertEqual(self.runit()["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_wrong_registration_workflow(self):
  self.reg["workflow_path"]="other.yml"
  self.assertEqual(self.runit()["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_wrong_log_run(self):
  self.log["run_id"]=555
  self.assertEqual(self.runit()["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_wrong_attempt(self):
  self.log["attempt"]=1
  self.assertEqual(self.runit()["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_wrong_log_commit(self):
  self.log["source_run_commit"]="f"*40
  self.assertEqual(self.runit()["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_partial_log_hash(self):
  self.log["log_sha256"]="f"*20
  self.assertEqual(self.runit()["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_oversize_log(self):
  self.log["log_bytes"]=m.logs.MAXLOG+1
  self.assertEqual(self.runit()["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_wrong_scope(self):
  self.log["log_scope"]="TRUNCATED"
  self.assertEqual(self.runit()["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_incomplete_job(self):
  self.log["classification"]="DIAGNOSTIC_STEP_INCOMPLETE_HOLD"
  self.assertEqual(self.runit()["classification"],"RUN_OR_DIAGNOSTIC_INCOMPLETE_HOLD")
 def test_log_quarantine(self):
  self.log["classification"]="LOG_EVIDENCE_QUARANTINE_HOLD"
  self.assertEqual(self.runit()["classification"],"RUN_LOG_QUARANTINE_HOLD")
 def test_no_log_verifier_authority(self):
  self.log["physical_act_allowed"]=True
  self.assertEqual(self.runit()["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_provider_exception(self):
  def err():raise OSError("offline")
  self.assertEqual(m.recover(err)["classification"],"RECOVERY_QUARANTINE_HOLD")
 def test_only_exact_discovered_id_passed(self):
  def getlog(rid):
   self.assertEqual(rid,1234)
   return self.log
  self.assertEqual(m.recover(lambda:self.reg,getlog)["run_id"],1234)
 def test_write_once(self):
  with tempfile.TemporaryDirectory() as t:
   path=Path(t)/"receipt.json"
   self.assertEqual(len(m.write_once(path,self.runit())),64)
   with self.assertRaises(FileExistsError):m.write_once(path,self.runit())
 def test_unsafe_receipt_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   with self.assertRaisesRegex(ValueError,"UNSAFE_OUTPUT"):
    m.write_once(Path(t)/"receipt.json",{"operational_authority":"PASS",
       "physical_act_allowed":True})
 def test_finality_not_promoted(self):
  r=self.runit()
  for key in ("trusted_timestamp_verified","historical_finality_verified",
              "physical_act_allowed"):
   self.assertFalse(r[key])
if __name__=="__main__":unittest.main()
