import io,json,unittest,zipfile
import archive_byte_admission as a

class Archive415(unittest.TestCase):
 def setUp(self):
  self.rid=411415
  self.artid=715
  self.locator={"classification":"UPSTREAM_RUN_AND_ARTIFACT_LOCATED_HOLD",
   "operational_authority":"HOLD","physical_act_allowed":False,
   "independent_custody_verified":False,"trusted_timestamp_verified":False,
   "historical_finality_verified":False,
   "upstream_run_id":self.rid,"upstream_attempt":2,
   "upstream_commit":a.COMMIT,"upstream_workflow":a.WORKFLOW,
   "artifact_name":a.ARTIFACT_NAME,"artifact_id":self.artid}
  self.run={"id":self.rid,"head_sha":a.COMMIT,
    "path":a.WORKFLOW+"@refs/heads/main","event":"push",
    "status":"completed","run_attempt":2,"conclusion":"failure"}
  self.item={"id":self.artid,"name":a.ARTIFACT_NAME,"expired":False,
   "workflow_run":{"id":self.rid}}
  self.listing={"total_count":1,"artifacts":[self.item]}
  self.report={"operational_authority":"HOLD","physical_act_allowed":False,
    "independent_custody_verified":False,"trusted_timestamp_verified":False,
    "historical_finality_verified":False,"classification":"HOSTED_RECEIPT_TRIAGED_HOLD",
    "source_commit":"02900cf7121b47dd62005dc821be165f8bd0b51d",
    "run_id":4091,"run_attempt":1,"artifact_id":4092,
    "artifact_report_sha256":"a"*64,
    "triage_classification":"NON_CRYPTOGRAPHIC_EVIDENCE_BLOCKER_HOLD",
    "remediation_domain":"DISCOVERY","next_action":"CHECK_RUN_DISCOVERY"}
 def metadata(self,url):
  return json.dumps(self.listing if "/artifacts?" in url else self.run).encode()
 def archive(self,url):
  s=io.BytesIO()
  with zipfile.ZipFile(s,"w") as z:
   z.writestr("aether411-output/intake.json",json.dumps(self.report).encode())
  return s.getvalue()
 def check(self):
  return a.assess(self.locator,self.metadata,self.archive)
 def test_byte_qualified_still_hold(self):
  r=self.check()
  self.assertEqual(r["classification"],"UPSTREAM_ARCHIVE_BYTES_QUALIFIED_HOLD")
  self.assertEqual(r["underlying_aether409_run_id"],4091)
  self.assertFalse(r["historical_finality_verified"])
 def test_missing_locator_stays_unobserved(self):
  self.locator["classification"]="UPSTREAM_ARTIFACT_NOT_OBSERVED_HOLD"
  self.assertEqual(self.check()["classification"],"UPSTREAM_ARTIFACT_BYTES_UNOBSERVED_HOLD")
 def test_altered_upstream_commit(self):
  self.locator["upstream_commit"]="f"*40
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_changed_run_commit(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_wrong_run_attempt(self):
  self.run["run_attempt"]=1
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_wrong_run_id(self):
  self.run["id"]=5
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_wrong_artifact_id(self):
  self.item["id"]=11
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_wrong_artifact_run(self):
  self.item["workflow_run"]["id"]=11
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_expired_artifact(self):
  self.item["expired"]=True
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_incomplete_artifact_listing(self):
  self.listing["total_count"]=4
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_report_authority_escalation(self):
  self.report["operational_authority"]="PASS"
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_wrong_report_commit(self):
  self.report["source_commit"]="f"*40
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_wrong_report_hash(self):
  self.report["artifact_report_sha256"]="bad"
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_simulated_triage_rejected(self):
  self.report["triage_classification"]="SIMULATED_EVIDENCE_NO_REMEDIATION_HOLD"
  self.assertEqual(self.check()["classification"],"AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_json_unknown_outcome_allowed_not_pass(self):
  self.report={"operational_authority":"HOLD","physical_act_allowed":False,
    "independent_custody_verified":False,"trusted_timestamp_verified":False,
    "historical_finality_verified":False,"classification":"RUN_NOT_OBSERVED_HOLD"}
  r=self.check()
  self.assertEqual(r["report_classification"],"RUN_NOT_OBSERVED_HOLD")
  self.assertNotIn("underlying_aether409_run_id",r)
 def test_archive_hash_exact_received_bytes(self):
  self.assertEqual(self.check()["archive_sha256"],a.sha(self.archive(None)))
 def test_invalid_zip(self):
  self.assertEqual(a.assess(self.locator,self.metadata,lambda _:b"wrong")["classification"],
   "AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_duplicate_zip_entries(self):
  s=io.BytesIO()
  with zipfile.ZipFile(s,"w") as z:
   z.writestr("intake.json",b"{}")
   z.writestr("other",b"x")
  with self.assertRaisesRegex(ValueError,"ZIP_ENTRY_COUNT"):a.zip_json(s.getvalue())
 def test_zip_path_traversal(self):
  s=io.BytesIO()
  with zipfile.ZipFile(s,"w") as z:z.writestr("../intake.json",b"{}")
  with self.assertRaisesRegex(ValueError,"ZIP_MEMBER_NAME"):a.zip_json(s.getvalue())
 def test_foreign_api_url_denied(self):
  with self.assertRaisesRegex(ValueError,"API_URL_DENIED"):
   a.api("https://bad.example",lambda _:b"x")
 def test_api_failure_fail_closed(self):
  self.assertEqual(a.assess(self.locator,lambda _:b"bad-json")["classification"],
   "AETHER415_ARCHIVE_QUARANTINE_HOLD")
 def test_no_physical_authority(self):
  r=self.check()
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["trusted_timestamp_verified"])
if __name__=="__main__":unittest.main()
