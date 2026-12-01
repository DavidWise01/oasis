import io,json,unittest,zipfile
import http_artifact_triage as q

class HostedHttp413(unittest.TestCase):
 def setUp(self):
  self.rid=412413
  self.run={"id":self.rid,"head_sha":q.SOURCE_SHA,
    "path":q.WORKFLOW_PATH+"@refs/heads/main",
    "event":"push","run_attempt":1,"status":"completed","conclusion":"failure",
    "created_at":"2026-12-01T14:00:00Z"}
  self.art={"id":777,"name":q.ARTIFACT,"expired":False,"workflow_run":{"id":self.rid}}
  self.artifacts={"total_count":1,"artifacts":[self.art]}
  self.listing={"total_count":1,"workflow_runs":[self.run]}
  self.report={"operational_authority":"HOLD","physical_act_allowed":False,
    "independent_custody_verified":False,"trusted_timestamp_verified":False,
    "historical_finality_verified":False,
    "classification":"API_PERMISSION_OR_POLICY_BLOCK_HOLD",
    "stage":"run_enumeration","http_status":403,"transport_reason":"HTTP_ERROR"}
 def transport(self,url):
  if "/workflows/" in url:return json.dumps(self.listing).encode()
  if "/artifacts?" in url:return json.dumps(self.artifacts).encode()
  return json.dumps(self.run).encode()
 def archive(self,url):
  stream=io.BytesIO()
  with zipfile.ZipFile(stream,"w") as z:
   z.writestr(q.MEMBER,json.dumps(self.report))
  return stream.getvalue()
 def check(self):return q.assess(self.rid,self.transport,self.archive)
 def test_permission_triaged_without_crypto(self):
  r=self.check()
  self.assertEqual(r["classification"],"HOSTED_HTTP_BOUNDARY_TRIAGED_HOLD")
  self.assertEqual(r["remediation_domain"],"ACCESS")
  self.assertFalse(r["physical_act_allowed"])
 def test_discover_run(self):
  self.assertEqual(q.discover(self.transport),self.rid)
 def test_no_matching_run_stays_unknown(self):
  self.listing={"total_count":0,"workflow_runs":[]}
  self.assertEqual(q.assess(transport=self.transport)["classification"],"SOURCE_RUN_NOT_OBSERVED_HOLD")
 def test_changed_sha_quarantined(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.check()["classification"],"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_changed_workflow_quarantined(self):
  self.run["path"]="wrong.yml"
  self.assertEqual(self.check()["classification"],"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_unfinished_source_quarantined(self):
  self.run["status"]="in_progress"
  self.assertEqual(self.check()["classification"],"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_expired_artifact_quarantined(self):
  self.art["expired"]=True
  self.assertEqual(self.check()["classification"],"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_foreign_artifact_quarantined(self):
  self.art["workflow_run"]={"id":999}
  self.assertEqual(self.check()["classification"],"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_missing_artifact_quarantined(self):
  self.artifacts={"total_count":0,"artifacts":[]}
  self.assertEqual(self.check()["classification"],"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_403_claim_without_403(self):
  self.report["http_status"]=200
  self.assertEqual(self.check()["classification"],"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_404_category(self):
  self.report.update(classification="WORKFLOW_NOT_VISIBLE_OR_NOT_REGISTERED_HOLD",
    http_status=404,stage="workflow_registration")
  self.assertEqual(self.check()["remediation_domain"],"REGISTRATION")
 def test_429_category(self):
  self.report.update(classification="GITHUB_API_RATE_LIMIT_OR_SERVER_HOLD",
    http_status=429)
  self.assertEqual(self.check()["remediation_domain"],"TRANSPORT")
 def test_disabled_workflow_category(self):
  self.report={"operational_authority":"HOLD","physical_act_allowed":False,
    "independent_custody_verified":False,"trusted_timestamp_verified":False,
    "historical_finality_verified":False,
    "classification":"WORKFLOW_REGISTERED_INACTIVE_HOLD",
    "workflow_path":".github/workflows/aether411-intake.yml",
    "target_commit":"59d21e599ea033ac88ed0d55e48e05e1ba581a30"}
  self.assertEqual(self.check()["remediation_domain"],"REGISTRATION")
 def test_matched_upstream_run_category(self):
  self.test_disabled_workflow_category()
  self.report.update(classification="MATCHING_HOSTED_RUN_DISCOVERED_HOLD",
    run_id=123,run_attempt=2)
  self.assertEqual(self.check()["reported_upstream_run_id"],123)
 def test_missing_upstream_run_id_quarantined(self):
  self.test_disabled_workflow_category()
  self.report.update(classification="MATCHING_HOSTED_RUN_DISCOVERED_HOLD")
  self.assertEqual(self.check()["classification"],"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_simulated_or_promoted_authority(self):
  self.report["operational_authority"]="PASS"
  self.assertEqual(self.check()["classification"],"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_invalid_zip(self):
  self.assertEqual(q.assess(self.rid,self.transport,lambda _:b"bad")["classification"],
                   "HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_duplicate_zip_entries(self):
  s=io.BytesIO()
  with zipfile.ZipFile(s,"w") as z:
   z.writestr(q.MEMBER,b"{}");z.writestr("extra.txt",b"x")
  with self.assertRaisesRegex(ValueError,"ZIP_MEMBER_COUNT"):q.unzip_report(s.getvalue())
 def test_api_error_quarantined(self):
  self.assertEqual(q.assess(self.rid,lambda _:b"bad json")["classification"],
                   "HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD")
 def test_finality_never_promoted(self):
  r=self.check()
  self.assertFalse(r["historical_finality_verified"])
  self.assertFalse(r["trusted_timestamp_verified"])
if __name__=="__main__":unittest.main()
