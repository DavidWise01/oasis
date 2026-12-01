import io,json,unittest,zipfile
import reconcile_original as v

class Original416(unittest.TestCase):
 def setUp(self):
  self.runid=409416;self.artid=888
  self.report={**v.HOLD,"classification":"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD",
   "reason":"REGISTERED_RUN_UNOBSERVED_HOLD",
   "evidence_origin":"GITHUB_API_UNCONFIRMED","trace":{}}
  self.run={"id":self.runid,"head_sha":v.COMMIT,
   "path":v.WORKFLOW+"@refs/heads/main","event":"push",
   "run_attempt":1,"status":"completed","conclusion":"failure"}
  self.art={"id":self.artid,"name":v.ARTIFACT,"expired":False,
   "workflow_run":{"id":self.runid}}
  self.listing={"total_count":1,"artifacts":[self.art]}
  self.source={**v.HOLD,"classification":"UPSTREAM_ARCHIVE_BYTES_QUALIFIED_HOLD",
   "source_commit":"59d21e599ea033ac88ed0d55e48e05e1ba581a30",
   "report_classification":"HOSTED_RECEIPT_TRIAGED_HOLD",
   "underlying_aether409_run_id":self.runid,
   "underlying_aether409_artifact_id":self.artid,
   "triage_classification":"NON_CRYPTOGRAPHIC_EVIDENCE_BLOCKER_HOLD"}
  self.source["underlying_aether409_report_sha256"]=v.sha(json.dumps(self.report).encode())
 def meta(self,url):
  return json.dumps(self.listing if "/artifacts?" in url else self.run).encode()
 def archive(self,url):
  z=io.BytesIO()
  with zipfile.ZipFile(z,"w") as a:
   a.writestr("aether409-results/acquisition.json",json.dumps(self.report).encode())
  return z.getvalue()
 def check(self):return v.assess(self.source,self.meta,self.archive)
 def test_consistent_original_bytes_still_hold(self):
  result=self.check()
  self.assertEqual(result["classification"],"ORIGINAL_AETHER409_BYTES_RECONCILED_HOLD")
  self.assertFalse(result["historical_finality_verified"])
 def test_missing_aether415_is_unobserved(self):
  self.source["classification"]="UPSTREAM_LOCATOR_NOT_OBSERVED_HOLD"
  self.assertEqual(self.check()["classification"],"AETHER415_SOURCE_NOT_ADMITTED_HOLD")
 def test_nested_digest_substitution(self):
  self.source["underlying_aether409_report_sha256"]="f"*64
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_report_tampering_detected(self):
  self.report["reason"]="DIFFERENT"
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_run_commit(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_run_identity(self):
  self.run["id"]=4
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_workflow_path(self):
  self.run["path"]="wrong.yml"
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_incomplete_run_stays_incomplete(self):
  self.run["status"]="in_progress"
  self.assertEqual(self.check()["classification"],"ORIGINAL_RUN_INCOMPLETE_HOLD")
 def test_wrong_artifact_id(self):
  self.art["id"]=2
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_artifact_source(self):
  self.art["workflow_run"]["id"]=33
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_expired_artifact(self):
  self.art["expired"]=True
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_partial_artifact_page(self):
  self.listing["total_count"]=2
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_simulated_source_with_recomputed_digest(self):
  self.report["evidence_origin"]="INJECTED_TEST"
  self.source["underlying_aether409_report_sha256"]=v.sha(json.dumps(self.report).encode())
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_fake_original_authority_with_recomputed_digest(self):
  self.report["operational_authority"]="PASS"
  self.source["underlying_aether409_report_sha256"]=v.sha(json.dumps(self.report).encode())
  self.assertEqual(self.check()["classification"],"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_bad_zip(self):
  self.assertEqual(v.assess(self.source,self.meta,lambda _:b"bad")["classification"],
                   "AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD")
 def test_zip_extra_member(self):
  z=io.BytesIO()
  with zipfile.ZipFile(z,"w") as f:
   f.writestr("acquisition.json",b"{}")
   f.writestr("other.txt",b"x")
  with self.assertRaisesRegex(ValueError,"ZIP_COUNT"):v.unpack(z.getvalue())
 def test_zip_traversal(self):
  z=io.BytesIO()
  with zipfile.ZipFile(z,"w") as f:f.writestr("../acquisition.json",b"{}")
  with self.assertRaisesRegex(ValueError,"ZIP_MEMBER"):v.unpack(z.getvalue())
 def test_foreign_api_forbidden(self):
  with self.assertRaisesRegex(ValueError,"URL_DENIED"):
   v.fetch("https://foreign.example/test",lambda _:b"test")
 def test_all_hold_flags(self):
  result=self.check()
  for key in ("physical_act_allowed","trusted_timestamp_verified",
    "independent_custody_verified","historical_finality_verified"):
   self.assertFalse(result[key])
if __name__=="__main__":unittest.main()
