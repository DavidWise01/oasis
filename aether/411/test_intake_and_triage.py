import io,json,unittest,zipfile
import intake_and_triage as q

class Intake411(unittest.TestCase):
 def setUp(self):
  self.rid=40901
  self.run={"id":self.rid,"head_sha":q.COMMIT,"path":q.PATH+"@refs/heads/main",
    "event":"push","run_attempt":1,"status":"completed","conclusion":"failure"}
  self.art={"id":8881,"name":q.ARTIFACT,"expired":False,"workflow_run":{"id":self.rid}}
  self.items={"total_count":1,"artifacts":[self.art]}
  self.discovery={"total_count":1,"workflow_runs":[{**self.run,"created_at":"2026-12-01T12:00:00Z"}]}
  self.report={"classification":"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD",
    "reason":"REGISTERED_RUN_UNOBSERVED_HOLD",
    "evidence_origin":"GITHUB_API_UNCONFIRMED",
    "trace":{"registration":{"classification":"REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD"}},
    "operational_authority":"HOLD","physical_act_allowed":False,
    "independent_custody_verified":False,"trusted_timestamp_verified":False,
    "historical_finality_verified":False}
 def transport(self,url):
  if "/workflows/" in url:return json.dumps(self.discovery).encode()
  if "/artifacts?" in url:return json.dumps(self.items).encode()
  return json.dumps(self.run).encode()
 def zipped(self):
  stream=io.BytesIO()
  with zipfile.ZipFile(stream,"w") as z:
   z.writestr("aether409-results/acquisition.json",json.dumps(self.report))
  return stream.getvalue()
 def check(self):return q.assess(self.rid,self.transport,lambda _:self.zipped())
 def test_valid_source_is_triaged(self):
  result=self.check()
  self.assertEqual(result["classification"],"HOSTED_RECEIPT_TRIAGED_HOLD")
  self.assertEqual(result["remediation_domain"],"DISCOVERY")
  self.assertFalse(result["trusted_timestamp_verified"])
 def test_no_matching_run_is_unknown(self):
  self.discovery={"total_count":0,"workflow_runs":[]}
  self.assertEqual(q.assess(transport=self.transport)["classification"],"RUN_NOT_OBSERVED_HOLD")
 def test_discover_exact_id(self):
  self.assertEqual(q.discover(self.transport),self.rid)
 def test_changed_commit_quarantine(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.check()["classification"],"AETHER411_EVIDENCE_QUARANTINE_HOLD")
 def test_changed_workflow_quarantine(self):
  self.run["path"]="foreign.yml"
  self.assertEqual(self.check()["classification"],"AETHER411_EVIDENCE_QUARANTINE_HOLD")
 def test_not_finished_is_not_admitted(self):
  self.run["status"]="in_progress"
  self.assertEqual(self.check()["classification"],"AETHER411_EVIDENCE_QUARANTINE_HOLD")
 def test_expired_artifact(self):
  self.art["expired"]=True
  self.assertEqual(self.check()["classification"],"AETHER411_EVIDENCE_QUARANTINE_HOLD")
 def test_missing_artifact(self):
  self.items={"total_count":0,"artifacts":[]}
  self.assertEqual(self.check()["classification"],"AETHER411_EVIDENCE_QUARANTINE_HOLD")
 def test_report_forgery(self):
  self.report["operational_authority"]="PASS"
  self.assertEqual(self.check()["classification"],"AETHER411_EVIDENCE_QUARANTINE_HOLD")
 def test_simulated_source_rejected(self):
  self.report["classification"]="SIMULATED_THREE_WAY_CORRELATION_HOLD"
  self.report["evidence_origin"]="INJECTED_TEST"
  self.assertEqual(self.check()["classification"],"AETHER411_EVIDENCE_QUARANTINE_HOLD")
 def test_unreadable_zip(self):
  self.assertEqual(q.assess(self.rid,self.transport,lambda _:b"bad")["classification"],
    "AETHER411_EVIDENCE_QUARANTINE_HOLD")
 def test_duplicate_zip_members(self):
  stream=io.BytesIO()
  with zipfile.ZipFile(stream,"w") as z:
   z.writestr("acquisition.json","{}");z.writestr("other.txt","hello")
  with self.assertRaisesRegex(ValueError,"ZIP_MEMBER_COUNT"):q.archive_json(stream.getvalue())
 def test_traversal_zip_name(self):
  stream=io.BytesIO()
  with zipfile.ZipFile(stream,"w") as z:z.writestr("../acquisition.json","{}")
  with self.assertRaisesRegex(ValueError,"ZIP_FILENAME"):q.archive_json(stream.getvalue())
 def test_api_failure_quarantine(self):
  self.assertEqual(q.assess(self.rid,lambda _:b"not json")["classification"],
    "AETHER411_EVIDENCE_QUARANTINE_HOLD")
 def test_no_historical_promotion(self):
  r=self.check()
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["independent_custody_verified"])
  self.assertFalse(r["historical_finality_verified"])
if __name__=="__main__":unittest.main()
