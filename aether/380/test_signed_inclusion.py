import base64,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from signed_inclusion import verify,assess,canonical,sha,leaf_hash,node_hash,inclusion

def b64(x):return base64.b64encode(x).decode()
class SignedInclusion380(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,
   serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.leaves=[b"checkpoint-a",b"checkpoint-b",b"checkpoint-c"]
  a,b,c=[leaf_hash(x) for x in self.leaves]
  root=node_hash(node_hash(a,b),c).hex()
  self.ck={"schema":"AETHER-380/checkpoint-v1","log_id":"synthetic-log",
   "root_sha256":root,"tree_size":3,"issued_utc_claim":"2026-11-30T17:00:00Z"}
  self.sign()
  self.trust={"schema":"AETHER-380/trust-v1","log_id":"synthetic-log",
   "key_pem":pem,"key_sha256":sha(pem.encode()),
   "minimum_tree_size":1,"historical_root_sha256":root}
  self.pin=sha(canonical(self.trust))
  self.rec={"schema":"AETHER-380/proof-v1","checkpoint":self.ck,
   "leaf_b64":b64(self.leaves[0]),"leaf_index":0,
   "audit_path":[b.hex(),c.hex()]}
 def sign(self):
  self.ck["signature_b64"]=b64(self.key.sign(canonical(
   {k:v for k,v in self.ck.items() if k!="signature_b64"})))
 def repin(self):
  self.trust["historical_root_sha256"]=self.ck["root_sha256"]
  self.pin=sha(canonical(self.trust))
 def test_valid_hold(self):
  a=verify(self.trust,self.pin,self.rec)
  self.assertTrue(a["inclusion_proof_valid"])
  self.assertFalse(a["external_root_authenticated"])
 def test_second_leaf(self):
  a,b,c=[leaf_hash(x) for x in self.leaves]
  self.rec["leaf_index"]=1;self.rec["leaf_b64"]=b64(self.leaves[1])
  self.rec["audit_path"]=[a.hex(),c.hex()]
  self.assertTrue(verify(self.trust,self.pin,self.rec)["inclusion_proof_valid"])
 def test_last_leaf(self):
  a,b,c=[leaf_hash(x) for x in self.leaves]
  self.rec["leaf_index"]=2;self.rec["leaf_b64"]=b64(self.leaves[2])
  self.rec["audit_path"]=[node_hash(a,b).hex()]
  self.assertTrue(verify(self.trust,self.pin,self.rec)["inclusion_proof_valid"])
 def test_wrong_leaf(self):
  self.rec["leaf_b64"]=b64(b"forged")
  with self.assertRaisesRegex(ValueError,"INCLUSION_MISMATCH"):verify(self.trust,self.pin,self.rec)
 def test_wrong_index(self):
  self.rec["leaf_index"]=2
  with self.assertRaisesRegex(ValueError,"INCLUSION_MISMATCH"):verify(self.trust,self.pin,self.rec)
 def test_wrong_sibling(self):
  self.rec["audit_path"][0]="f"*64
  with self.assertRaisesRegex(ValueError,"INCLUSION_MISMATCH"):verify(self.trust,self.pin,self.rec)
 def test_short_proof(self):
  self.rec["audit_path"].pop()
  with self.assertRaisesRegex(ValueError,"PROOF_INCOMPLETE"):verify(self.trust,self.pin,self.rec)
 def test_long_proof(self):
  self.rec["audit_path"].append("f"*64)
  with self.assertRaisesRegex(ValueError,"PROOF_OVERLONG"):verify(self.trust,self.pin,self.rec)
 def test_malformed_proof(self):
  self.rec["audit_path"][0]="z"*64
  with self.assertRaisesRegex(ValueError,"PROOF_HASH"):verify(self.trust,self.pin,self.rec)
 def test_negative_index(self):
  self.rec["leaf_index"]=-1
  with self.assertRaisesRegex(ValueError,"TREE_POSITION"):verify(self.trust,self.pin,self.rec)
 def test_boolean_index(self):
  self.rec["leaf_index"]=True
  with self.assertRaisesRegex(ValueError,"TREE_POSITION"):verify(self.trust,self.pin,self.rec)
 def test_tree_zero(self):
  self.ck["tree_size"]=0;self.sign()
  with self.assertRaisesRegex(ValueError,"TREE_SIZE"):verify(self.trust,self.pin,self.rec)
 def test_trust_pin(self):
  with self.assertRaisesRegex(ValueError,"TRUST_PIN_CHANGED"):verify(self.trust,"f"*64,self.rec)
 def test_key_pin(self):
  self.trust["key_sha256"]="f"*64;self.pin=sha(canonical(self.trust))
  with self.assertRaisesRegex(ValueError,"KEY_PIN_CHANGED"):verify(self.trust,self.pin,self.rec)
 def test_signature_forged(self):
  self.ck["signature_b64"]=b64(b"z"*64)
  with self.assertRaisesRegex(ValueError,"SIGNATURE_INVALID"):verify(self.trust,self.pin,self.rec)
 def test_log_id_changed(self):
  self.ck["log_id"]="another-log";self.sign()
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_ID"):verify(self.trust,self.pin,self.rec)
 def test_changed_root(self):
  self.ck["root_sha256"]="f"*64;self.sign()
  with self.assertRaisesRegex(ValueError,"ROOT_MISMATCH"):verify(self.trust,self.pin,self.rec)
 def test_bad_base64(self):
  self.rec["leaf_b64"]="!!!"
  with self.assertRaisesRegex(ValueError,"BASE64_INVALID"):verify(self.trust,self.pin,self.rec)
 def test_extra_checkpoint_field(self):
  self.ck["bogus"]=True
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_SCHEMA"):verify(self.trust,self.pin,self.rec)
 def test_full_repin_fixed_pin(self):
  self.trust["log_id"]="replaced-log"
  with self.assertRaisesRegex(ValueError,"TRUST_PIN_CHANGED"):verify(self.trust,self.pin,self.rec)
 def test_full_repin_mutable_pin(self):
  self.key=Ed25519PrivateKey.generate()
  pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,
   serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.trust["key_pem"]=pem;self.trust["key_sha256"]=sha(pem.encode())
  self.ck["log_id"]="replaced-log";self.trust["log_id"]="replaced-log"
  self.sign();self.repin()
  result=verify(self.trust,self.pin,self.rec)
  self.assertTrue(result["signature_valid_against_caller_pinned_key"])
  self.assertFalse(result["historical_finality_verified"])
 def test_bad_date_format(self):
  self.ck["issued_utc_claim"]="yesterday";self.sign()
  with self.assertRaisesRegex(ValueError,"TIME_CLAIM"):verify(self.trust,self.pin,self.rec)
 def test_quarantine(self):
  result=assess({},self.pin,self.rec)
  self.assertEqual(result["classification"],"QUARANTINE_HOLD")
if __name__=="__main__":unittest.main()
