import base64,copy,unittest
from datetime import datetime,timezone
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from unified_evidence import verify,assess,proof380,capture381

def b64(x):return base64.b64encode(x).decode("ascii")
class Unified382(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,
   serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.leaf=b"synthetic-transparent-entry"
  root=proof380.leaf_hash(self.leaf).hex()
  self.ck={"schema":"AETHER-380/checkpoint-v1","log_id":"synthetic-log",
   "root_sha256":root,"tree_size":1,"issued_utc_claim":"2026-11-01T00:00:00Z"}
  self.resign()
  self.trust={"schema":"AETHER-380/trust-v1","log_id":"synthetic-log",
   "key_pem":pem,"key_sha256":proof380.sha(pem.encode()),"minimum_tree_size":1,
   "historical_root_sha256":root}
  self.proof={"schema":"AETHER-380/proof-v1","checkpoint":self.ck,
   "leaf_b64":b64(self.leaf),"leaf_index":0,"audit_path":[]}
  self.publication={"schema":"AETHER-381/publication-claim-v1",
   "source_id":"public-log-a","checkpoint_sha256":"","published_utc_claim":"2026-11-01T12:00:00Z",
   "public_record_id":"synthetic-record-001","archive_operator_claim":"synthetic-operator"}
  self.plan={"schema":"AETHER-381/acquisition-plan-v1","source_id":"public-log-a",
   "url":"https://public.example.org/checkpoints/one","checkpoint_sha256":"",
   "root_publication_sha256":"","event_utc_claim":"2026-11-20T12:00:00Z",
   "max_bytes":4096,"timeout_seconds":5}
  self.refresh()
 def resign(self):
  self.ck["signature_b64"]=b64(self.key.sign(proof380.canonical(
   {k:v for k,v in self.ck.items() if k!="signature_b64"})))
 def refresh(self):
  raw=capture381.canonical(self.ck)
  h=capture381.digest(raw)
  self.publication["checkpoint_sha256"]=h
  self.plan["checkpoint_sha256"]=h
  pubpin=capture381.digest(capture381.canonical(self.publication))
  self.plan["root_publication_sha256"]=pubpin
  planpin=capture381.digest(capture381.canonical(self.plan))
  self.capture=capture381.acquire(self.plan,planpin,
   lambda *_:(200,{},raw),lambda:datetime(2026,11,30,17,30,tzinfo=timezone.utc))
  self.bundle={"schema":"AETHER-382/unified-v1","trust":self.trust,
   "fixed_trust_sha256":proof380.sha(proof380.canonical(self.trust)),
   "proof_record":self.proof,"acquisition_plan":self.plan,"acquisition_pin":planpin,
   "capture":self.capture,"publication":self.publication,
   "fixed_publication_sha256":pubpin}
 def check(self):return verify(self.bundle)
 def reject(self,pattern):
  with self.assertRaisesRegex(ValueError,pattern):self.check()
 def test_valid_still_hold(self):
  s=self.check();self.assertTrue(s["checkpoint_byte_binding_verified"])
  self.assertFalse(s["historical_finality_verified"])
 def test_invalid_bundle(self):
  self.bundle["extra"]=1;self.reject("BUNDLE_SCHEMA")
 def test_wrong_version(self):
  self.bundle["schema"]="other";self.reject("BUNDLE_VERSION")
 def test_wrong_key_pin(self):
  self.trust["key_sha256"]="f"*64;self.reject("TRUST_PIN_CHANGED")
 def test_forged_signature(self):
  self.ck["signature_b64"]=b64(b"x"*64);self.refresh()
  self.reject("SIGNATURE_INVALID")
 def test_forged_inclusion_leaf(self):
  self.proof["leaf_b64"]=b64(b"wrong");self.reject("INCLUSION_MISMATCH")
 def test_wrong_leaf_index(self):
  self.proof["leaf_index"]=2;self.reject("TREE_POSITION")
 def test_capture_changed(self):
  self.capture["raw_base64"]=b64(b"wrong");self.reject("RAW_CAPTURE_CHANGED")
 def test_capture_hash_changed(self):
  self.capture["raw_sha256"]="f"*64;self.reject("RAW_CAPTURE_CHANGED")
 def test_capture_hold_changed(self):
  self.capture["physical_act_allowed"]=True;self.reject("CAPTURE_AUTHORITY_CHANGED")
 def test_publication_changed(self):
  self.publication["published_utc_claim"]="2026-11-02T12:00:00Z";self.reject("PUBLICATION_PIN_CHANGED")
 def test_plan_pin_changed(self):
  self.bundle["acquisition_pin"]="f"*64;self.reject("PLAN_PIN_CHANGED")
 def test_missing_network_capture(self):
  self.bundle["capture"]=capture381.acquire(self.plan,self.bundle["acquisition_pin"])
  self.reject("CAPTURE_NOT_PRESENT")
 def test_capture_differs_from_signed_checkpoint(self):
  alt=dict(self.ck);alt["extra"]="forged"
  raw=capture381.canonical(alt)
  self.plan["checkpoint_sha256"]=capture381.digest(raw)
  self.publication["checkpoint_sha256"]=capture381.digest(raw)
  pubpin=capture381.digest(capture381.canonical(self.publication))
  self.plan["root_publication_sha256"]=pubpin
  pin=capture381.digest(capture381.canonical(self.plan))
  self.bundle["acquisition_pin"]=pin
  self.bundle["fixed_publication_sha256"]=pubpin
  self.capture=capture381.acquire(self.plan,pin,lambda *_:(200,{},raw),
   lambda:datetime(2026,11,30,17,30,tzinfo=timezone.utc))
  self.bundle["capture"]=self.capture
  self.reject("SIGNED_CHECKPOINT_BYTES_DIVERGE")
 def test_noncanonical_checkpoint_bytes(self):
  raw=b" "+capture381.canonical(self.ck)
  self.plan["checkpoint_sha256"]=capture381.digest(raw)
  self.publication["checkpoint_sha256"]=capture381.digest(raw)
  pubpin=capture381.digest(capture381.canonical(self.publication))
  self.plan["root_publication_sha256"]=pubpin
  pin=capture381.digest(capture381.canonical(self.plan))
  self.bundle["acquisition_pin"]=pin;self.bundle["fixed_publication_sha256"]=pubpin
  self.bundle["capture"]=capture381.acquire(self.plan,pin,lambda *_:(200,{},raw),
   lambda:datetime(2026,11,30,17,30,tzinfo=timezone.utc))
  self.reject("SIGNED_CHECKPOINT_BYTES_DIVERGE")
 def test_repin_with_fixed_trust_rejected(self):
  self.trust["log_id"]="rewritten";self.reject("TRUST_PIN_CHANGED")
 def test_all_pins_replaced_counterexample(self):
  self.key=Ed25519PrivateKey.generate()
  pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,
   serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.trust["key_pem"]=pem;self.trust["key_sha256"]=proof380.sha(pem.encode())
  self.ck["log_id"]="rewritten";self.trust["log_id"]="rewritten";self.resign()
  self.refresh()
  self.assertTrue(self.check()["checkpoint_byte_binding_verified"])
  self.assertFalse(self.check()["independent_custody_verified"])
 def test_claimed_published_after_event(self):
  self.publication["published_utc_claim"]="2026-11-25T00:00:00Z";self.refresh()
  self.reject("PUBLICATION_TIME_ORDER")
 def test_claimed_impossible_date(self):
  self.publication["published_utc_claim"]="2026-02-30T00:00:00Z";self.refresh()
  self.reject("UTC_INVALID")
 def test_quarantine(self):
  r=assess({})
  self.assertEqual(r["classification"],"QUARANTINE_HOLD")
  self.assertFalse(r["physical_act_allowed"])
if __name__=="__main__":unittest.main()
