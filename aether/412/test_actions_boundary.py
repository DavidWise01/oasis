import json,tempfile,unittest
from pathlib import Path
import actions_boundary as a
class Boundary412(unittest.TestCase):
 def setUp(self):
  self.workflow={"id":412,"path":a.PATH,"state":"active"}
  self.run={"id":555,"run_attempt":1,"head_sha":a.SOURCE_SHA,
    "path":a.PATH+"@refs/heads/main","event":"push",
    "status":"completed","conclusion":"failure"}
  self.runs={"total_count":1,"workflow_runs":[self.run]}
 def response(self,url):
  if "/runs?" in url:return json.dumps(self.runs).encode()
  return json.dumps(self.workflow).encode()
 def test_matching_run_only_locator(self):
  r=a.inspect(self.response)
  self.assertEqual(r["classification"],"MATCHING_HOSTED_RUN_DISCOVERED_HOLD")
  self.assertEqual(r["run_id"],555)
  self.assertFalse(r["physical_act_allowed"])
 def test_no_run_explicitly_distinct(self):
  self.runs={"total_count":0,"workflow_runs":[]}
  self.assertEqual(a.inspect(self.response)["classification"],
                   "ACTIVE_WORKFLOW_NO_MATCHING_RUN_RETURNED_HOLD")
 def test_inactive_workflow(self):
  self.workflow["state"]="disabled_manually"
  self.assertEqual(a.inspect(self.response)["classification"],
                   "WORKFLOW_REGISTERED_INACTIVE_HOLD")
 def test_403_permission(self):
  r=a.inspect(lambda _: (403,b"{}"))
  self.assertEqual(r["classification"],"API_PERMISSION_OR_POLICY_BLOCK_HOLD")
  self.assertEqual(r["stage"],"workflow_registration")
 def test_401_authentication(self):
  self.assertEqual(a.inspect(lambda _: (401,b"{}"))["classification"],
                   "API_PERMISSION_OR_POLICY_BLOCK_HOLD")
 def test_404_missing_workflow(self):
  self.assertEqual(a.inspect(lambda _: (404,b"{}"))["classification"],
                   "WORKFLOW_NOT_VISIBLE_OR_NOT_REGISTERED_HOLD")
 def test_429_rate_limit(self):
  self.assertEqual(a.inspect(lambda _: (429,b"{}"))["classification"],
                   "GITHUB_API_RATE_LIMIT_OR_SERVER_HOLD")
 def test_503_server_failure(self):
  self.assertEqual(a.inspect(lambda _: (503,b"{}"))["classification"],
                   "GITHUB_API_RATE_LIMIT_OR_SERVER_HOLD")
 def test_api_failure_at_run_stage(self):
  def stage(url):
   if "/runs?" in url:return (403,b"{}")
   return self.response(url)
  r=a.inspect(stage)
  self.assertEqual(r["stage"],"run_enumeration")
  self.assertEqual(r["classification"],"API_PERMISSION_OR_POLICY_BLOCK_HOLD")
 def test_partial_page_rejected(self):
  self.runs["total_count"]=2
  self.assertEqual(a.inspect(self.response)["classification"],
                   "MALFORMED_REGISTRATION_EVIDENCE_HOLD")
 def test_wrong_workflow_path(self):
  self.workflow["path"]=".github/workflows/other.yml"
  self.assertEqual(a.inspect(self.response)["classification"],
                   "MALFORMED_REGISTRATION_EVIDENCE_HOLD")
 def test_wrong_sha_never_selected(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(a.inspect(self.response)["classification"],
                   "ACTIVE_WORKFLOW_NO_MATCHING_RUN_RETURNED_HOLD")
 def test_wrong_trigger_never_selected(self):
  self.run["event"]="pull_request"
  self.assertEqual(a.inspect(self.response)["classification"],
                   "ACTIVE_WORKFLOW_NO_MATCHING_RUN_RETURNED_HOLD")
 def test_invalid_run_attempt(self):
  self.run["run_attempt"]=0
  self.assertEqual(a.inspect(self.response)["classification"],
                   "MALFORMED_REGISTRATION_EVIDENCE_HOLD")
 def test_bad_json(self):
  self.assertEqual(a.inspect(lambda _:b"not json")["classification"],
                   "MALFORMED_REGISTRATION_EVIDENCE_HOLD")
 def test_denied_foreign_host(self):
  with self.assertRaisesRegex(ValueError,"ENDPOINT_NOT_ALLOWED"):
   a.get_json("https://evil.example/actions",self.response)
 def test_create_only_receipt(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"receipt.json"
   h=a.save(p,a.inspect(self.response))
   self.assertEqual(h,a.digest(p.read_bytes()))
   with self.assertRaises(FileExistsError):a.save(p,a.inspect(self.response))
 def test_no_custody_elevation(self):
  r=a.inspect(self.response)
  for k in ("trusted_timestamp_verified","historical_finality_verified",
            "independent_custody_verified","physical_act_allowed"):
   self.assertFalse(r[k])
if __name__=="__main__":unittest.main()
