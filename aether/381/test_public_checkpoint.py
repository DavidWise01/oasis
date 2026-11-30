import base64, unittest
from datetime import datetime,timezone
from public_checkpoint import acquire,verify,assess,canonical,digest
BYTES=b"AETHER-381 synthetic public checkpoint\x00"
NOW=datetime(2026,11,30,17,30,tzinfo=timezone.utc)
class PublicCheckpoint381(unittest.TestCase):
 def setUp(self):
  self.publication={"schema":"AETHER-381/publication-claim-v1",
   "source_id":"public-log-a","checkpoint_sha256":digest(BYTES),
   "published_utc_claim":"2026-11-10T10:00:00Z",
   "public_record_id":"synthetic-record-0001","archive_operator_claim":"synthetic-external-operator"}
  self.pubpin=digest(canonical(self.publication))
  self.plan={"schema":"AETHER-381/acquisition-plan-v1","source_id":"public-log-a",
   "url":"https://public.example.org/checkpoint/1","checkpoint_sha256":digest(BYTES),
   "root_publication_sha256":self.pubpin,"event_utc_claim":"2026-11-20T10:00:00Z",
   "max_bytes":1024,"timeout_seconds":5}
  self.pin=digest(canonical(self.plan))
 def fetch(self,transport=None):
  return acquire(self.plan,self.pin,transport or (lambda *_:(200,{},BYTES)),lambda:NOW)
 def check(self,record=None):
  return verify(self.plan,self.pin,record if record is not None else self.fetch(),self.publication,self.pubpin)
 def pin_plan(self):self.pin=digest(canonical(self.plan))
 def fail(self,pattern,record=None):
  with self.assertRaisesRegex(ValueError,pattern):self.check(record)
 def test_valid_synthetic_hold(self):
  r=self.check()
  self.assertTrue(r["captured_bytes_match_supplied_hash"])
  self.assertFalse(r["independent_custody_verified"])
 def test_opt_in_default_no_network(self):
  r=acquire(self.plan,self.pin)
  self.assertEqual(r["status"],"NOT_ATTEMPTED")
  self.fail("CAPTURE_NOT_PRESENT",r)
 def test_http_scheme_denied(self):
  self.plan["url"]="http://public.example.org/checkpoint/1";self.pin_plan()
  with self.assertRaisesRegex(ValueError,"URL_POLICY"):self.fetch()
 def test_private_dns_suffix_denied(self):
  self.plan["url"]="https://metadata.internal/checkpoint";self.pin_plan()
  with self.assertRaisesRegex(ValueError,"HOST_POLICY"):self.fetch()
 def test_url_credentials_denied(self):
  self.plan["url"]="https://a:b@public.example.org/checkpoint";self.pin_plan()
  with self.assertRaisesRegex(ValueError,"URL_POLICY"):self.fetch()
 def test_nonstandard_port_denied(self):
  self.plan["url"]="https://public.example.org:8080/checkpoint";self.pin_plan()
  with self.assertRaisesRegex(ValueError,"URL_POLICY"):self.fetch()
 def test_plan_pin(self):
  self.pin="f"*64
  with self.assertRaisesRegex(ValueError,"PLAN_PIN_CHANGED"):self.fetch()
 def test_changed_capture_body(self):
  r=self.fetch();r["raw_base64"]=base64.b64encode(b"replacement").decode()
  self.fail("RAW_CAPTURE_CHANGED",r)
 def test_changed_capture_hash(self):
  r=self.fetch();r["raw_sha256"]="f"*64;self.fail("RAW_CAPTURE_CHANGED",r)
 def test_capture_authority_mutation(self):
  r=self.fetch();r["physical_act_allowed"]=True
  self.fail("CAPTURE_AUTHORITY_CHANGED",r)
 def test_bad_capture_schema(self):
  r=self.fetch();r["unexpected"]="field";self.fail("CAPTURE_SCHEMA",r)
 def test_false_https_label_still_hold(self):
  r=self.fetch();r["transport"]="SYSTEM_CA_HTTPS"
  self.assertFalse(self.check(r)["external_root_authenticated"])
 def test_bad_http_status(self):
  r=self.fetch(lambda *_:(404,{},BYTES));self.assertEqual(r["status"],"INVALID")
  self.fail("CAPTURE_NOT_PRESENT",r)
 def test_bad_encoding(self):
  r=self.fetch(lambda *_:(200,{"Content-Encoding":"gzip"},BYTES))
  self.assertEqual(r["status"],"INVALID")
 def test_oversized(self):
  r=self.fetch(lambda *_:(200,{},b"x"*1025))
  self.assertEqual(r["status"],"INVALID")
 def test_hash_mismatch(self):
  r=self.fetch(lambda *_:(200,{},b"wrong"));self.assertEqual(r["status"],"INVALID")
 def test_pubpin_changed(self):
  self.pubpin="f"*64;self.fail("PUBLICATION_PIN_CHANGED")
 def test_publication_identity_changed(self):
  self.publication["source_id"]="forged";self.fail("PUBLICATION_BINDING")
 def test_publication_after_challenge(self):
  self.publication["published_utc_claim"]="2026-11-25T10:00:00Z"
  self.pubpin=digest(canonical(self.publication))
  self.plan["root_publication_sha256"]=self.pubpin;self.pin_plan()
  self.fail("PUBLICATION_TIME_ORDER")
 def test_impossible_publication_date(self):
  self.publication["published_utc_claim"]="2026-02-30T10:00:00Z"
  self.pubpin=digest(canonical(self.publication))
  self.plan["root_publication_sha256"]=self.pubpin;self.pin_plan()
  self.fail("UTC_INVALID")
 def test_short_record_id(self):
  self.publication["public_record_id"]="x"
  self.pubpin=digest(canonical(self.publication))
  self.plan["root_publication_sha256"]=self.pubpin;self.pin_plan()
  self.fail("PUBLICATION_CLAIM")
 def test_frozen_plan_rejects_repin(self):
  self.plan["checkpoint_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"PLAN_PIN_CHANGED"):self.fetch()
 def test_all_input_repin_counterexample(self):
  changed=b"attacker-controlled alternate history"
  self.publication["checkpoint_sha256"]=digest(changed)
  self.pubpin=digest(canonical(self.publication))
  self.plan["checkpoint_sha256"]=digest(changed)
  self.plan["root_publication_sha256"]=self.pubpin;self.pin_plan()
  r=self.fetch(lambda *_:(200,{},changed))
  out=self.check(r);self.assertTrue(out["publication_claim_matches_supplied_pin"])
  self.assertFalse(out["historical_finality_verified"])
 def test_quarantine(self):
  x=assess({},self.pin,{},self.pubpin)
  self.assertEqual(x["classification"],"QUARANTINE_HOLD")
  self.assertFalse(x["physical_act_allowed"])
if __name__=="__main__":unittest.main()
