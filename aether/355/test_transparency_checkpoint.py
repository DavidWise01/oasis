import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"354"),str(ROOT/"355")]
from test_versioned_cloudtrail_ingress import CloudTrailIngress354
from transparency_checkpoint import qualify,validate,sha,rawsha,canon,leaf,node
def pem(key):return key.public_key().public_bytes(
    serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class TransparencyCheckpoint355(unittest.TestCase):
 def setUp(self):
  f=CloudTrailIngress354();f.setUp();self.f=f
  self.private=Ed25519PrivateKey.generate()
  public=pem(self.private)
  self.plan={"schema":"AETHER-355/transparency-inclusion-v1",
    "source354_plan_sha256":sha(f.plan),
    "source354_capture_sha256":sha(f.capture),
    "source354_checkpoint_sha256":sha(f.receipt),
    "observer_pem":public,"observer_key_sha256":rawsha(public.encode()),
    "observer_claim":"test-observer-355","log_id":"synthetic-log-355",
    "max_checkpoint_utc_claim":"2026-11-28T18:00:00Z"}
  self.pin=sha(self.plan)
  message=canon({"schema":"AETHER-355/leaf-v1",
    "capture354_sha256":sha(f.capture),"checkpoint354_sha256":sha(f.receipt),
    "source354_plan_sha256":sha(f.plan)})
  self.target=leaf(message)
  self.other=leaf(b"synthetic-other-record")
  self.root=node(self.other,self.target).hex()
  self.proof={"schema":"AETHER-355/inclusion-v1",
    "leaf_sha256":self.target.hex(),"leaf_index":1,"tree_size":2,
    "audit_path":[self.other.hex()]}
  self.sign()
 def sign(self,**changes):
  record={"schema":"AETHER-355/signed-tree-head-v1",
    "log_id":"synthetic-log-355","tree_size":2,"root_sha256":self.root,
    "issued_utc_claim":"2026-11-28T17:10:00Z",
    "previous_root_sha256":"a"*64}
  record.update(changes)
  self.receipt={**record,"signature_b64":base64.b64encode(
       self.private.sign(canon(record))).decode()}
 def check(self):
  f=self.f
  return qualify(self.plan,self.pin,f.plan,f.bundle,f.capture,f.receipt,
    f.external,self.receipt,self.proof,self.root)
 def check_root_only(self):
  return validate(self.plan,self.pin,self.f.plan,self.f.capture,
    self.f.receipt,self.receipt,self.proof,self.root)
 def test_native_354_and_signed_inclusion(self):
  out=self.check()
  self.assertTrue(out["frozen_354_verified"])
  self.assertTrue(out["merkle_inclusion_valid"])
 def test_hold_despite_matching_anchor(self):
  r=self.check()
  self.assertEqual(r["operational_authority"],"HOLD")
  self.assertFalse(r["historical_publication_independently_verified"])
  self.assertFalse(r["physical_act_allowed"])
 def test_exact_external_pin_changed(self):
  self.root="f"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_ROOT_PIN_MISMATCH"):self.check_root_only()
 def test_signature_tampered(self):
  self.receipt["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_SIGNATURE_INVALID"):self.check_root_only()
 def test_audit_node_tampered(self):
  self.proof["audit_path"][0]="f"*64
  with self.assertRaisesRegex(ValueError,"MERKLE_ROOT_DIVERGENCE"):self.check_root_only()
 def test_merkle_leaf_tampered(self):
  self.proof["leaf_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"INCLUSION_LEAF_CHANGED"):self.check_root_only()
 def test_merkle_index_changed(self):
  self.proof["leaf_index"]=0
  with self.assertRaisesRegex(ValueError,"MERKLE_ROOT_DIVERGENCE"):self.check_root_only()
 def test_merkle_trailing_node(self):
  self.proof["audit_path"].append("a"*64)
  with self.assertRaisesRegex(ValueError,"MERKLE_PATH_TRAILING_NODES"):self.check_root_only()
 def test_merkle_path_missing(self):
  self.proof["audit_path"]=[]
  with self.assertRaisesRegex(ValueError,"MERKLE_PATH_INCOMPLETE"):self.check_root_only()
 def test_tree_size_changed(self):
  self.proof["tree_size"]=4
  with self.assertRaisesRegex(ValueError,"INCLUSION_TREE_CHANGED"):self.check_root_only()
 def test_checkpoint_time_after_cutoff(self):
  self.sign(issued_utc_claim="2026-11-28T19:00:00Z")
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_ISSUED_AFTER_CUTOFF_CLAIM"):self.check_root_only()
 def test_checkpoint_time_before_source(self):
  self.sign(issued_utc_claim="2026-11-28T17:03:00Z")
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_ISSUED_BEFORE_CAPTURE_CLAIM"):self.check_root_only()
 def test_duplicate_observer_key(self):
  self.plan["observer_pem"]=self.f.plan["checkpoint_pem"]
  self.plan["observer_key_sha256"]=rawsha(self.plan["observer_pem"].encode())
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"OBSERVER_REUSES_354_KEY"):self.check_root_only()
 def test_duplicate_controller_label(self):
  self.plan["observer_claim"]=self.f.plan["checkpoint_controller"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"OBSERVER_CONTROLLER_CLAIM_REUSED"):self.check_root_only()
 def test_capture_changed(self):
  self.f.capture["rows"][0]["version_id"]="swapped"
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source354_capture_sha256"):self.check_root_only()
 def test_checkpoint_354_tampered(self):
  self.f.receipt["sequence"]=0
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source354_checkpoint_sha256"):self.check_root_only()
if __name__=="__main__":unittest.main()
