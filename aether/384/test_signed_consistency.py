import base64,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from signed_consistency import verify,assess,canonical,sha,c367

def pem(key):
 return key.public_key().public_bytes(serialization.Encoding.PEM,
  serialization.PublicFormat.SubjectPublicKeyInfo).decode()
def sign(key,record):
 record["signature_b64"]=base64.b64encode(key.sign(canonical(
  {k:v for k,v in record.items() if k!="signature_b64"}))).decode()
class SignedConsistency384(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  self.leaves=[f"{i+1:064x}" for i in range(4)]
  self.old={"schema":"AETHER-384/signed-root-v1","log_id":"synthetic-log",
   "tree_size":2,"root_sha256":c367.root(self.leaves[:2]).hex(),
   "issued_utc_claim":"2026-11-10T00:00:00Z"}
  self.new={"schema":"AETHER-384/signed-root-v1","log_id":"synthetic-log",
   "tree_size":4,"root_sha256":c367.root(self.leaves).hex(),
   "issued_utc_claim":"2026-11-15T00:00:00Z"}
  self.resign()
  self.proof=c367.consistency_proof(self.leaves,2)
  self.trust={"schema":"AETHER-384/consistency-trust-v1","log_id":"synthetic-log",
   "public_key_pem":pem(self.key),"key_sha256":sha(pem(self.key).encode()),
   "old_checkpoint_sha256":sha(canonical(self.old)),"maximum_size":64}
  self.pin=sha(canonical(self.trust))
  self.challenge="2026-11-20T00:00:00Z"
 def resign(self):
  sign(self.key,self.old);sign(self.key,self.new)
 def pin_again(self):self.pin=sha(canonical(self.trust))
 def runit(self):return verify(self.trust,self.pin,self.old,self.new,self.proof,self.challenge)
 def reject(self,code):
  with self.assertRaisesRegex(ValueError,code):self.runit()
 def test_nominal_hold(self):
  r=self.runit();self.assertTrue(r["signed_root_consistency_valid"])
  self.assertFalse(r["external_root_authenticated"])
 def test_frozen_pin(self):self.pin="f"*64;self.reject("FROZEN_TRUST_CHANGED")
 def test_old_checkpoint_tamper(self):self.old["root_sha256"]="f"*64;self.reject("OLD_CHECKPOINT_PIN_CHANGED")
 def test_bad_key_pin(self):
  self.trust["key_sha256"]="f"*64;self.pin_again();self.reject("KEY_PIN_CHANGED")
 def test_forged_old_signature(self):
  self.old["signature_b64"]=base64.b64encode(b"z"*64).decode()
  self.trust["old_checkpoint_sha256"]=sha(canonical(self.old));self.pin_again()
  self.reject("SIGNATURE_INVALID")
 def test_forged_new_signature(self):
  self.new["signature_b64"]=base64.b64encode(b"z"*64).decode();self.reject("SIGNATURE_INVALID")
 def test_wrong_new_root(self):
  self.new["root_sha256"]="f"*64;sign(self.key,self.new);self.reject("CONSISTENCY_MISMATCH")
 def test_wrong_consistency_node(self):
  self.proof[0]="f"*64;self.reject("CONSISTENCY_MISMATCH")
 def test_missing_consistency_node(self):
  self.proof=[];self.reject("PROOF_MISSING")
 def test_extra_consistency_node(self):
  self.proof.append("f"*64);self.reject("EXTRA_PROOF_NODE")
 def test_tree_size_reversal(self):
  self.new["tree_size"]=1;sign(self.key,self.new);self.reject("TREE_SIZE_BOUND")
 def test_boolean_tree_size(self):
  self.new["tree_size"]=True;sign(self.key,self.new);self.reject("CHECKPOINT_SIZE")
 def test_log_id_fork(self):
  self.new["log_id"]="another-log";sign(self.key,self.new);self.reject("CHECKPOINT_LOG_ID")
 def test_signed_claim_time_reversal(self):
  self.new["issued_utc_claim"]="2026-11-09T00:00:00Z"
  sign(self.key,self.new);self.reject("CLAIMED_TIME_ORDER")
 def test_time_after_challenge(self):
  self.new["issued_utc_claim"]="2026-11-21T00:00:00Z"
  sign(self.key,self.new);self.reject("CLAIMED_TIME_ORDER")
 def test_invalid_calendar(self):
  self.new["issued_utc_claim"]="2026-02-30T00:00:00Z";self.reject("TIME_INVALID")
 def test_unknown_checkpoint_field(self):
  self.new["extra"]=True;self.reject("CHECKPOINT_SCHEMA")
 def test_reused_same_size_root(self):
  self.new["tree_size"]=2;self.new["root_sha256"]=self.old["root_sha256"]
  sign(self.key,self.new);self.proof=[]
  self.assertTrue(self.runit()["signed_root_consistency_valid"])
 def test_equal_size_fork(self):
  self.new["tree_size"]=2;self.new["root_sha256"]="f"*64
  sign(self.key,self.new);self.proof=[]
  self.reject("EQUAL_SIZE_CONFLICT")
 def test_maximum_size_bound(self):
  self.trust["maximum_size"]=1;self.pin_again();self.reject("CHECKPOINT_SIZE")
 def test_fixed_pin_rejects_controller_repin(self):
  self.trust["log_id"]="replacement";self.reject("FROZEN_TRUST_CHANGED")
 def test_all_input_repin_counterexample(self):
  self.key=Ed25519PrivateKey.generate()
  self.trust["public_key_pem"]=pem(self.key)
  self.trust["key_sha256"]=sha(pem(self.key).encode())
  self.trust["log_id"]="replacement"
  self.old["log_id"]=self.new["log_id"]="replacement"
  self.resign()
  self.trust["old_checkpoint_sha256"]=sha(canonical(self.old))
  self.pin_again()
  r=self.runit()
  self.assertTrue(r["signed_root_consistency_valid"])
  self.assertFalse(r["historical_finality_verified"])
 def test_bad_proof_hash(self):self.proof[0]="z"*64;self.reject("PROOF_FORMAT")
 def test_quarantine(self):
  r=assess({},self.pin,self.old,self.new,self.proof,self.challenge)
  self.assertEqual(r["classification"],"QUARANTINE_HOLD")
  self.assertFalse(r["physical_act_allowed"])
if __name__=="__main__":unittest.main()
