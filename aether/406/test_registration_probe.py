import json,unittest
import registration_probe as q
class Workflow406(unittest.TestCase):
 def setUp(self):
  self.detail={"id":481,"path":".github/workflows/"+q.WORKFLOW,"state":"active"}
  self.run={"id":882,"run_attempt":2,"head_sha":q.COMMIT,
   "path":self.detail["path"]+"@refs/heads/main","event":"push",
   "status":"completed","conclusion":"failure"}
  self.runs={"total_count":1,"workflow_runs":[self.run]}
 def source(self,url):
  return json.dumps(self.runs if "/runs?" in url else self.detail).encode()
 def probe(self):return q.assess(self.source)
 def test_matching_run_hold(self):
  r=self.probe()
  self.assertEqual(r["classification"],"WORKFLOW_RUN_IDENTIFIED_HOLD")
  self.assertEqual(r["matched_run_id"],882)
  self.assertFalse(r["independent_custody_verified"])
 def test_no_run_not_disabled(self):
  self.runs={"total_count":0,"workflow_runs":[]}
  self.assertEqual(self.probe()["classification"],"REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD")
 def test_explicit_disabled(self):
  self.detail["state"]="disabled_manually"
  self.assertEqual(self.probe()["classification"],"WORKFLOW_NOT_ACTIVE_HOLD")
 def test_unknown_state(self):
  self.detail["state"]="invented"
  self.assertEqual(self.probe()["classification"],"REGISTRATION_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_workflow(self):
  self.detail["path"]=".github/workflows/attacker.yml"
  self.assertEqual(self.probe()["classification"],"REGISTRATION_EVIDENCE_QUARANTINE_HOLD")
 def test_wrong_commit(self):
  self.run["head_sha"]="f"*40
  self.assertEqual(self.probe()["classification"],"REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD")
 def test_wrong_event(self):
  self.run["event"]="pull_request"
  self.assertEqual(self.probe()["classification"],"REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD")
 def test_missing_id(self):
  self.detail.pop("id")
  self.assertEqual(self.probe()["classification"],"REGISTRATION_EVIDENCE_QUARANTINE_HOLD")
 def test_partial_page(self):
  self.runs["total_count"]=101
  self.assertEqual(self.probe()["classification"],"REGISTRATION_EVIDENCE_QUARANTINE_HOLD")
 def test_bad_attempt(self):
  self.run["run_attempt"]=None
  self.assertEqual(self.probe()["classification"],"REGISTRATION_EVIDENCE_QUARANTINE_HOLD")
 def test_invalid_json(self):
  self.assertEqual(q.assess(lambda _:b"invalid")["classification"],"REGISTRATION_EVIDENCE_QUARANTINE_HOLD")
 def test_http_error(self):
  def offline(_):raise OSError("network unavailable")
  self.assertEqual(q.assess(offline)["classification"],"REGISTRATION_EVIDENCE_QUARANTINE_HOLD")
 def test_foreign_host(self):
  with self.assertRaisesRegex(ValueError,"API_URL_DENIED"):
   q.retrieve("https://attacker.invalid/api",self.source)
 def test_determinism(self):
  a=q.canonical(self.probe());b=q.canonical(self.probe())
  self.assertEqual(a,b)
  self.assertEqual(q.sha256(a),q.sha256(b))
 def test_later_attempt_selected(self):
  older={**self.run,"run_attempt":1,"created_at":"2026-11-30T18:00:00Z"}
  self.run["created_at"]="2026-11-30T19:00:00Z"
  self.runs={"total_count":2,"workflow_runs":[older,self.run]}
  self.assertEqual(self.probe()["matched_run_attempt"],2)
if __name__=="__main__":unittest.main()
