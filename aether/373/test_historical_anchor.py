import base64,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from historical_anchor import canon,sha,rawsha,qualify,assess
def pem(k):return k.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class Anchor373(unittest.TestCase):
 def setUp(self):
  self.keys=[Ed25519PrivateKey.generate() for _ in range(3)]
  self.checkpoint="a"*64
  self.trust={"schema":"AETHER-373/trust-v1","anchor_id":"outside-custody-synthetic",
   "anchor_key_pem":pem(self.keys[0]),"anchor_key_sha256":rawsha(pem(self.keys[0]).encode()),
   "mirror_keys":[{"id":f"mirror-{i}","public_pem":pem(self.keys[i]),
   "key_sha256":rawsha(pem(self.keys[i]).encode())} for i in (1,2)],"minimum_sequence":7}
  self.fixed_pin=sha(self.trust)
  self.receipt={"schema":"AETHER-373/historical-receipt-v1","anchor_id":self.trust["anchor_id"],
   "checkpoint_sha256":self.checkpoint,"log_key_sha256":"b"*64,
   "sequence":7,"published_utc_claim":"2026-11-29T12:00:00Z",
   "nonce_b64":base64.b64encode(b"n"*32).decode()}
  self.sign(self.receipt,0)
  self.mirrors=[{"schema":"AETHER-373/mirror-v1","mirror_id":f"mirror-{i}",
   "receipt_sha256":sha(self.receipt),"checkpoint_sha256":self.checkpoint,
   "observed_utc_claim":"2026-11-30T12:00:00Z"} for i in (1,2)]
  for i,m in enumerate(self.mirrors,1):self.sign(m,i)
 def sign(self,r,i):
  r["signature_b64"]=base64.b64encode(self.keys[i].sign(canon(
   {k:v for k,v in r.items() if k!="signature_b64"}))).decode()
 def check(self):return qualify(self.trust,self.fixed_pin,self.receipt,self.mirrors,self.checkpoint)
 def reject(self,msg):
  with self.assertRaisesRegex(ValueError,msg):self.check()
 def test_valid_synthetic_hold(self):
  r=self.check();self.assertEqual(r["signed_mirror_claims_valid"],2)
  self.assertFalse(r["independent_custody_verified"]);self.assertEqual(r["operational_authority"],"HOLD")
 def test_changed_trust_pin(self):self.fixed_pin="f"*64;self.reject("FIXED_TRUST_PIN_CHANGED")
 def test_changed_trust_key(self):
  self.trust["anchor_key_sha256"]="f"*64;self.fixed_pin=sha(self.trust);self.reject("ANCHOR_KEY_PIN")
 def test_anchor_key_reused(self):
  self.trust["mirror_keys"][0]["public_pem"]=self.trust["anchor_key_pem"]
  self.trust["mirror_keys"][0]["key_sha256"]=self.trust["anchor_key_sha256"]
  self.fixed_pin=sha(self.trust);self.reject("REUSED_MIRROR_KEY")
 def test_duplicate_mirror_id(self):
  self.trust["mirror_keys"][1]["id"]="mirror-1";self.fixed_pin=sha(self.trust);self.reject("DUPLICATE_MIRROR_ID")
 def test_wrong_checkpoint(self):self.checkpoint="f"*64;self.reject("CHECKPOINT_OR_LOG_BINDING")
 def test_receipt_edit(self):self.receipt["sequence"]=8;self.reject("SIGNATURE_INVALID")
 def test_mirror_edit(self):self.mirrors[0]["observed_utc_claim"]="2026-11-30T13:00:00Z";self.reject("SIGNATURE_INVALID")
 def test_mirror_missing(self):self.mirrors.pop();self.reject("MIRROR_EVIDENCE_COUNT")
 def test_mirror_duplicate(self):self.mirrors[1]["mirror_id"]="mirror-1";self.reject("MIRROR_DUPLICATE_OR_UNKNOWN")
 def test_mirror_wrong_receipt(self):self.mirrors[0]["receipt_sha256"]="f"*64;self.reject("MIRROR_BINDING_CHANGED")
 def test_mirror_wrong_checkpoint(self):self.mirrors[0]["checkpoint_sha256"]="f"*64;self.reject("MIRROR_BINDING_CHANGED")
 def test_bad_nonce(self):self.receipt["nonce_b64"]="!!";self.reject("NONCE_FORMAT")
 def test_bad_time(self):self.receipt["published_utc_claim"]="yesterday";self.reject("TIME_FORMAT")
 def test_sequence_boolean(self):self.receipt["sequence"]=True;self.reject("RECEIPT_SEQUENCE")
 def test_sequence_rollback(self):self.receipt["sequence"]=6;self.reject("RECEIPT_SEQUENCE")
 def test_invalid_mirror_signature(self):
  self.mirrors[0]["signature_b64"]=base64.b64encode(b"x"*64).decode();self.reject("SIGNATURE_INVALID")
 def test_extra_receipt_field(self):self.receipt["extra"]=True;self.reject("RECEIPT_SCHEMA")
 def test_separate_fixed_pin_detects_full_repin(self):
  frozen=self.fixed_pin;self.trust["anchor_id"]="replacement-controlled"
  self.receipt["anchor_id"]=self.trust["anchor_id"];self.sign(self.receipt,0)
  for i,m in enumerate(self.mirrors,1):m["receipt_sha256"]=sha(self.receipt);self.sign(m,i)
  self.assertEqual(self.fixed_pin,frozen);self.reject("FIXED_TRUST_PIN_CHANGED")
 def test_attacker_controls_fixed_pin_counterexample(self):
  self.trust["anchor_id"]="replacement-controlled"
  self.receipt["anchor_id"]=self.trust["anchor_id"];self.sign(self.receipt,0)
  for i,m in enumerate(self.mirrors,1):m["receipt_sha256"]=sha(self.receipt);self.sign(m,i)
  self.fixed_pin=sha(self.trust)
  a=self.check();self.assertTrue(a["signature_chain_valid_against_supplied_trust_pin"])
  self.assertFalse(a["outside_anchor_provenance_verified"])
 def test_quarantine_holds(self):
  a=assess({},self.fixed_pin,self.receipt,self.mirrors,self.checkpoint)
  self.assertEqual(a["classification"],"QUARANTINE_HOLD");self.assertFalse(a["physical_act_allowed"])
if __name__=="__main__":unittest.main()
