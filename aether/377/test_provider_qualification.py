import base64, unittest
from provider_qualification import qualify, assess, sha, sha_bytes
DATA=b"AETHER-377 provider-snapshot\x00\xff"
def b64(x):return base64.b64encode(x).decode("ascii")
class Provider377(unittest.TestCase):
 def setUp(self):
  self.plan={"schema":"AETHER-377/provider-plan-v1","anchor_id":"synthetic-anchor",
    "body_sha256":sha_bytes(DATA),"challenge_sha256":"0"*64,"max_bytes":4096,
    "providers":[{"id":f"provider-{i}","host":f"archive{i}.example.org",
      "operator_claim":f"synthetic-operator-{i}"} for i in range(3)]}
  self.challenge={"schema":"AETHER-377/challenge-v1","event_id":"challenged-event",
    "event_utc_claim":"2026-11-20T12:00:00Z","body_sha256":sha_bytes(DATA)}
  self.plan["challenge_sha256"]=sha(self.challenge);self.pin=sha(self.plan)
  self.records=[{"schema":"AETHER-377/provider-export-v1",
    "provider_id":p["id"],"host":p["host"],"body_b64":b64(DATA),
    "content_sha256":sha_bytes(DATA),"archived_utc_claim":"2026-11-10T12:00:00Z",
    "retrieved_utc_claim":"2026-11-30T12:00:00Z","transport_claim":"OFFLINE_EXPORT",
    "archive_receipt_sha256":f"{i+1:064x}","operator_claim":p["operator_claim"]}
    for i,p in enumerate(self.plan["providers"])]
 def check(self):return qualify(self.plan,self.pin,self.challenge,self.records)
 def reject(self,code):
  with self.assertRaisesRegex(ValueError,code):self.check()
 def repin(self):self.pin=sha(self.plan)
 def test_nominal_still_hold(self):
  result=self.check();self.assertTrue(result["synthetic_provider_agreement"])
  self.assertFalse(result["independent_custody_verified"])
 def test_claimed_authentication_flag_never_authorizes(self):
  result=qualify(self.plan,self.pin,self.challenge,self.records,externally_authenticated=True)
  self.assertFalse(result["provider_identity_authenticated"])
 def test_fixed_anchor_fork(self):
  self.plan["body_sha256"]="f"*64;self.reject("FIXED_ANCHOR_CHANGED")
 def test_anchor_pin_replacement(self):
  self.pin="f"*64;self.reject("FIXED_ANCHOR_CHANGED")
 def test_duplicate_provider(self):
  self.plan["providers"][1]["id"]="provider-0";self.repin()
  self.reject("DUPLICATE_PROVIDER_OR_HOST")
 def test_shared_host(self):
  self.plan["providers"][1]["host"]="archive0.example.org";self.repin()
  self.reject("DUPLICATE_PROVIDER_OR_HOST")
 def test_unknown_provider(self):
  self.records[0]["provider_id"]="unknown";self.reject("RECORD_DUPLICATE_OR_UNKNOWN")
 def test_repeated_capture(self):
  self.records[1]["provider_id"]="provider-0";self.reject("RECORD_DUPLICATE_OR_UNKNOWN")
 def test_missing_capture(self):
  self.records.pop();self.reject("RECORD_COUNT")
 def test_wrong_operator(self):
  self.records[0]["operator_claim"]="different";self.reject("PROVIDER_BINDING")
 def test_wrong_host(self):
  self.records[0]["host"]="other.example.org";self.reject("PROVIDER_BINDING")
 def test_capture_modified(self):
  self.records[0]["body_b64"]=b64(b"wrong");self.reject("CONTENT_FORK")
 def test_capture_digest_modified(self):
  self.records[0]["content_sha256"]="f"*64;self.reject("CONTENT_FORK")
 def test_bad_base64(self):
  self.records[0]["body_b64"]="!!";self.reject("INVALID_BASE64")
 def test_oversize(self):
  self.plan["max_bytes"]=1;self.repin();self.reject("CAPTURE_BOUND")
 def test_boolean_limit(self):
  self.plan["max_bytes"]=True;self.repin();self.reject("SIZE_BOUND")
 def test_bad_receipt(self):
  self.records[0]["archive_receipt_sha256"]="not-hash";self.reject("RECEIPT_FORMAT")
 def test_bad_transport_claim(self):
  self.records[0]["transport_claim"]="TLS_CERTIFIED";self.reject("TRANSPORT_CLAIM")
 def test_retrieval_before_archive(self):
  self.records[0]["retrieved_utc_claim"]="2026-11-01T00:00:00Z";self.reject("TIME_ORDER_CONFLICT")
 def test_archive_after_challenge(self):
  self.records[0]["archived_utc_claim"]="2026-11-21T00:00:00Z";self.reject("TIME_ORDER_CONFLICT")
 def test_invalid_calendar(self):
  self.records[0]["archived_utc_claim"]="2026-02-30T01:00:00Z";self.reject("UTC_CALENDAR")
 def test_challenge_fork(self):
  self.challenge["event_utc_claim"]="2026-11-19T12:00:00Z";self.reject("CHALLENGE_PIN_CHANGED")
 def test_repin_all_inputs_counterexample(self):
  new=b"single-controller replacement"
  self.plan["body_sha256"]=sha_bytes(new)
  self.challenge["body_sha256"]=sha_bytes(new)
  self.plan["challenge_sha256"]=sha(self.challenge)
  for record in self.records:
   record["body_b64"]=b64(new);record["content_sha256"]=sha_bytes(new)
  self.repin();result=self.check()
  self.assertTrue(result["synthetic_provider_agreement"])
  self.assertFalse(result["historical_finality_verified"])
 def test_quarantine(self):
  result=assess({},self.pin,self.challenge,self.records)
  self.assertEqual(result["classification"],"QUARANTINE_HOLD")
  self.assertFalse(result["physical_act_allowed"])
if __name__=="__main__":unittest.main()
