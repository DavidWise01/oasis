import io,json,unittest,zipfile
import diagnostic_intake as m

class Intake404(unittest.TestCase):
 def setUp(self):
  self.run_id=403001
  self.items=[{"check":name,"outcome":"PASS","exit_code":0,"timed_out":False,
               "excerpt":"OK","output_sha256_truncated":"a"*64} for name in m.CHECKS]
  self.report={"schema":"AETHER-403/diagnostic-v1","classification":"FROZEN_CHECKS_EXECUTED_HOLD",
    "first_nonpassing_check":None,"checks":self.items,
    "runner_claim":{"workflow":"aether403-self-diagnostic.yml",
                    "run_id":str(self.run_id),"commit":m.SOURCE_COMMIT},
    "operational_authority":"HOLD","physical_act_allowed":False,
    "independent_custody_verified":False,"trusted_timestamp_verified":False,
    "historical_finality_verified":False}
  self.run={"id":self.run_id,"head_sha":m.SOURCE_COMMIT,
            "path":m.SOURCE_WORKFLOW+"@refs/heads/main",
            "event":"push","status":"completed","conclusion":"success"}
  self.art={"id":432,"name":m.ARTIFACT,"expired":False,
            "workflow_run":{"id":self.run_id}}
  self.listing={"total_count":1,"artifacts":[self.art]}
 def makezip(self,files=None):
  mem=io.BytesIO()
  with zipfile.ZipFile(mem,"w") as z:
   for name,raw in (files if files is not None else
                    {"diagnostic.json":json.dumps(self.report).encode()}).items():z.writestr(name,raw)
  return mem.getvalue()
 def transport(self,url):
  return json.dumps(self.listing if "artifacts?" in url else self.run).encode()
 def inspect(self):
  return m.assess(self.run_id,self.transport,lambda _:self.makezip())
 def failed(self,index,code=1):
  self.items[index].update(outcome="FAIL_OR_UNKNOWN",exit_code=code)
  self.report.update(classification="FROZEN_CHECK_FAILURE_OR_UNKNOWN_HOLD",
                     first_nonpassing_check=m.CHECKS[index])
 def test_missing_run_explicit_unknown(self):
  self.assertEqual(m.assess()["classification"],"RUN_NOT_OBSERVED_HOLD")
 def test_six_success_still_hold(self):
  result=self.inspect()
  self.assertEqual(result["classification"],"ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD")
  self.assertFalse(result["trusted_timestamp_verified"])
 def test_each_of_six_failure_categories(self):
  for i,label in enumerate(m.CHECKS):
   with self.subTest(label=label):
    self.setUp();self.failed(i)
    self.assertEqual(self.inspect()["classification"],m.FAILURE_CLASSES[label])
 def test_first_failure_is_earliest(self):
  self.failed(0);self.items[3].update(outcome="FAIL_OR_UNKNOWN",exit_code=2)
  self.assertEqual(self.inspect()["first_nonpassing_check"],m.CHECKS[0])
 def test_false_first_failure(self):
  self.failed(2);self.report["first_nonpassing_check"]=m.CHECKS[0]
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_false_exit_code(self):
  self.items[0]["exit_code"]=1
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_changed_run_identity(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_changed_workflow(self):
  self.run["path"]="other.yml"
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_report_run(self):
  self.report["runner_claim"]["run_id"]="1"
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_report_commit(self):
  self.report["runner_claim"]["commit"]="f"*40
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_modified_check_order(self):
  self.items.reverse()
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_missing_check(self):
  self.items.pop()
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_invented_elevation(self):
  self.report["operational_authority"]="PASS"
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_extra_archive_member(self):
  with self.assertRaisesRegex(ValueError,"ARCHIVE_MEMBER"):
   m.zip_report(self.makezip({"diagnostic.json":b"{}","other":b"x"}))
 def test_path_traversal_member(self):
  with self.assertRaisesRegex(ValueError,"ARCHIVE_MEMBER"):
   m.zip_report(self.makezip({"../diagnostic.json":b"{}"}))
 def test_invalid_zip(self):
  with self.assertRaisesRegex(ValueError,"ZIP_INVALID"):m.zip_report(b"bad")
 def test_expired_artifact(self):
  self.art["expired"]=True
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_missing_artifact(self):
  self.listing={"total_count":0,"artifacts":[]}
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_incomplete_source_run(self):
  self.run["status"]="in_progress"
  self.assertEqual(self.inspect()["classification"],"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_api_unavailable(self):
  self.assertEqual(m.assess(self.run_id,lambda _:b"bad")["classification"],
                   "DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD")
 def test_truncated_digest_scope(self):
  self.assertEqual(self.inspect()["log_digest_scope"],
                   "TRUNCATED_STDOUT_STDERR_NOT_FULL_HOSTED_LOG")
 def test_timeout_cannot_pass(self):
  self.failed(0,code=None);self.items[0]["timed_out"]=True
  self.assertEqual(self.inspect()["classification"],"TUF_CHAIN_INVESTIGATION_HOLD")
 def test_source_failure_still_considered_report(self):
  self.run["conclusion"]="failure";self.failed(1)
  self.assertEqual(self.inspect()["classification"],"REKOR_SIGNATURE_INVESTIGATION_HOLD")
if __name__=="__main__":unittest.main()
