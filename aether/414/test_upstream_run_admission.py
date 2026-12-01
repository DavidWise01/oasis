import json,tempfile,unittest
from pathlib import Path
import upstream_run_admission as m
class Upstream414(unittest.TestCase):
 def setUp(self):
  self.rid=411123
  self.boundary={"operational_authority":"HOLD","physical_act_allowed":False,
   "independent_custody_verified":False,"trusted_timestamp_verified":False,
   "historical_finality_verified":False,"classification":"HOSTED_HTTP_BOUNDARY_TRIAGED_HOLD",
   "source_commit":"ff329e1140d0ed5c954a8a35429e4ac2dcb1a803",
   "source_run_id":412123,"reported_upstream_run_id":self.rid,
   "remediation_domain":"RUN_ACQUISITION",
   "source_classification":"MATCHING_HOSTED_RUN_DISCOVERED_HOLD"}
  self.run={"id":self.rid,"head_sha":m.UPSTREAM_COMMIT,
   "path":m.UPSTREAM_PATH+"@refs/heads/main","event":"push",
   "run_attempt":1,"status":"completed","conclusion":"failure"}
  self.artifact={"id":999,"name":m.UPSTREAM_ARTIFACT,"expired":False,
   "workflow_run":{"id":self.rid}}
  self.artifacts={"total_count":1,"artifacts":[self.artifact]}
 def api(self,url):
  if "/artifacts?" in url:return json.dumps(self.artifacts).encode()
  return json.dumps(self.run).encode()
 def check(self):return m.assess(self.boundary,self.api)
 def test_verified_metadata_is_not_pass(self):
  r=self.check()
  self.assertEqual(r["classification"],"UPSTREAM_RUN_AND_ARTIFACT_LOCATED_HOLD")
  self.assertFalse(r["independent_custody_verified"])
 def test_missing_boundary(self):
  self.boundary["classification"]="SOURCE_RUN_NOT_OBSERVED_HOLD"
  self.assertEqual(self.check()["classification"],"UPSTREAM_NOT_ATTESTED_HOLD")
 def test_unrelated_remediation_skips_api(self):
  self.boundary["remediation_domain"]="ACCESS"
  self.boundary["reported_upstream_run_id"]=None
  self.assertEqual(self.check()["classification"],"NON_RUN_REMEDIATION_HOLD")
 def test_mismatched_run_classification(self):
  self.boundary["source_classification"]="HTTP_ERROR"
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_upstream_id_without_discovery(self):
  self.boundary["remediation_domain"]="ACCESS"
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_forged_boundary_authority(self):
  self.boundary["operational_authority"]="PASS"
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_wrong_original_commit(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_wrong_workflow(self):
  self.run["path"]="other.yml"
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_wrong_run_id(self):
  self.run["id"]=5
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_incomplete_run(self):
  self.run["status"]="in_progress"
  self.assertEqual(self.check()["classification"],"UPSTREAM_RUN_INCOMPLETE_HOLD")
 def test_missing_artifact(self):
  self.artifacts={"total_count":0,"artifacts":[]}
  self.assertEqual(self.check()["classification"],"UPSTREAM_ARTIFACT_NOT_OBSERVED_HOLD")
 def test_expired_artifact(self):
  self.artifact["expired"]=True
  self.assertEqual(self.check()["classification"],"UPSTREAM_ARTIFACT_EXPIRED_HOLD")
 def test_duplicate_artifact(self):
  self.artifacts={"total_count":2,"artifacts":[self.artifact,self.artifact]}
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_foreign_artifact(self):
  self.artifact["workflow_run"]["id"]=25
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_artifact_page_incomplete(self):
  self.artifacts["total_count"]=2
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_wrong_attempt(self):
  self.run["run_attempt"]=0
  self.assertEqual(self.check()["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_github_api_unavailable(self):
  r=m.assess(self.boundary,lambda _:b"not JSON")
  self.assertEqual(r["classification"],"UPSTREAM_CUSTODY_QUARANTINE_HOLD")
 def test_no_external_host(self):
  with self.assertRaisesRegex(ValueError,"URL_NOT_ALLOWED"):
   m.get_json("https://attacker.example/secret",self.api)
 def test_source_file_symlink(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"source.json";p.write_text(json.dumps(self.boundary))
   q=Path(d)/"alias.json";q.symlink_to(p)
   with self.assertRaisesRegex(ValueError,"INPUT_SYMLINK"):m.load(q)
 def test_no_finality_promotion(self):
  r=self.check()
  self.assertFalse(r["historical_finality_verified"])
  self.assertFalse(r["trusted_timestamp_verified"])
if __name__=="__main__":unittest.main()
