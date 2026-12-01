import io,json,unittest,zipfile
import artifact_intake as a
class Artifact401(unittest.TestCase):
 def setUp(self):
  self.run_id=654321
  self.run={"id":self.run_id,"head_sha":a.COMMIT_400,
   "path":a.WORKFLOW_400+"@refs/heads/main","event":"push",
   "status":"completed","run_attempt":1,"conclusion":"success"}
  self.art={"id":888,"name":a.ARTIFACT_NAME,"expired":False,
            "workflow_run":{"id":self.run_id}}
  self.artifacts={"total_count":1,"artifacts":[self.art]}
  self.report={"classification":"HOSTED_RUN_FAILURE_EVIDENCE_HOLD",
   "operational_authority":"HOLD","physical_act_allowed":False,
   "independent_custody_verified":False,"trusted_timestamp_verified":False,
   "historical_finality_verified":False,"run_id":123,"commit_sha":a.COMMIT_398,
   "failed_steps":[{"step":"Execute published Sigstore TUF root rotation and metadata checks",
                    "job_id":100,"conclusion":"failure"}]}
 def zip(self,members=None):
  b=io.BytesIO()
  with zipfile.ZipFile(b,"w") as z:
   for name,raw in (members or {"job-report.json":json.dumps(self.report).encode()}).items():
    z.writestr(name,raw)
  return b.getvalue()
 def loader(self,url):
  if url.endswith("/artifacts?per_page=100"):return json.dumps(self.artifacts).encode()
  return json.dumps(self.run).encode()
 def runit(self):
  return a.assess(self.run_id,self.loader,lambda _:self.zip())
 def test_no_id_unknown(self):
  self.assertEqual(a.assess()["classification"],"SOURCE_RUN_NOT_OBSERVED_HOLD")
 def test_failure_qualifies_only_report(self):
  v=self.runit()
  self.assertEqual(v["classification"],"HOSTED_FAILURE_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD")
  self.assertFalse(v["trusted_timestamp_verified"])
 def test_success_only_report(self):
  self.report["classification"]="HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD"
  self.report["required_steps_successful"]=5
  self.report.pop("failed_steps")
  self.assertEqual(self.runit()["classification"],"HOSTED_SUCCESS_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD")
 def test_other_commit(self):
  self.run["head_sha"]="0"*40
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_other_workflow(self):
  self.run["path"]=".github/workflows/other.yml"
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_partial_source_run(self):
  self.run["status"]="in_progress"
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_missing_artifact(self):
  self.artifacts={"total_count":0,"artifacts":[]}
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_expired_artifact(self):
  self.art["expired"]=True
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_duplicate_artifacts(self):
  self.artifacts={"total_count":2,"artifacts":[self.art,self.art]}
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_artifact_run(self):
  self.art["workflow_run"]={"id":99}
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_target_commit_in_report(self):
  self.report["commit_sha"]="f"*40
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_missing_failure_step(self):
  self.report["failed_steps"]=[]
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_authority_escalation(self):
  self.report["operational_authority"]="PASS"
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_injected_extra_zip_file(self):
  with self.assertRaisesRegex(ValueError,"ZIP_MEMBERS"):
   a.extract_zip(self.zip({"job-report.json":b"{}","extra.txt":b"bad"}))
 def test_zip_path_traversal(self):
  with self.assertRaisesRegex(ValueError,"ZIP_MEMBER_NAME"):
   a.extract_zip(self.zip({"../job-report.json":b"{}"}))
 def test_invalid_zip(self):
  with self.assertRaisesRegex(ValueError,"ZIP_INVALID"):
   a.extract_zip(b"not-zip")
 def test_unrecognized_classification(self):
  self.report["classification"]="PASS"
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
 def test_missing_step_success_count(self):
  self.report["classification"]="HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD"
  self.report["required_steps_successful"]=4
  self.assertEqual(self.runit()["classification"],"ARTIFACT_EVIDENCE_QUARANTINE_HOLD")
if __name__=="__main__":unittest.main()
