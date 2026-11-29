import base64,copy,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"355"),str(ROOT/"356")]
from test_transparency_checkpoint import TransparencyCheckpoint355
from append_only_consistency import validate,qualify,consistency,sha,canon,leaf,node
class AppendOnly356(unittest.TestCase):
 def setUp(self):
  f=TransparencyCheckpoint355();f.setUp();self.f=f
  self.old=copy.deepcopy(f.receipt)
  # RFC6962 2-leaf root was node(other,target). A third right leaf
  # extends it to node(root_2,leaf_3), with consistency path [leaf_3].
  self.third=leaf(b"synthetic-third-tree-leaf")
  self.new_root=node(bytes.fromhex(f.root),self.third).hex()
  self.new=copy.deepcopy(self.old)
  self.new.update({"tree_size":3,"root_sha256":self.new_root,
    "previous_root_sha256":self.old["root_sha256"],
    "issued_utc_claim":"2026-11-28T17:12:00Z"})
  self.sign()
  self.proof={"schema":"AETHER-356/rfc6962-consistency-v1",
    "old_size":2,"new_size":3,"audit_path":[self.third.hex()]}
  self.plan={"schema":"AETHER-356/consistency-v1",
    "source355_plan_sha256":sha(f.plan),"old_head_sha256":sha(self.old),
    "new_head_sha256":sha(self.new),
    "consistency_proof_sha256":sha(self.proof),
    "log_id":f.plan["log_id"],
    "observer_key_sha256":f.plan["observer_key_sha256"],
    "max_new_utc_claim":"2026-11-28T17:20:00Z"}
  self.pin=sha(self.plan);self.external_old=f.root;self.external_new=self.new_root
 def sign(self):
  body={k:v for k,v in self.new.items() if k!="signature_b64"}
  self.new["signature_b64"]=base64.b64encode(self.f.private.sign(canon(body))).decode()
 def rebind(self):
  self.plan["new_head_sha256"]=sha(self.new)
  self.plan["consistency_proof_sha256"]=sha(self.proof)
  self.pin=sha(self.plan)
 def check_offline(self):
  f=self.f
  return validate(self.plan,self.pin,f.plan,f.f.plan,f.f.capture,
        f.f.receipt,self.old,self.new,self.proof,self.external_old,self.external_new)
 def check_full(self):
  f=self.f;old=f.f
  return qualify(self.plan,self.pin,f.plan,old.plan,old.bundle,old.capture,
        old.receipt,old.external,self.old,f.proof,self.new,self.proof,
        self.external_old,self.external_new)
 def test_native_frozen_355_plus_growth(self):
  out=self.check_full()
  self.assertTrue(out["frozen_355_verified"])
  self.assertTrue(out["append_only_consistency_valid"])
  self.assertEqual((out["old_size"],out["new_size"]),(2,3))
 def test_hold_survives_matched_roots(self):
  r=self.check_full();self.assertEqual(r["operational_authority"],"HOLD")
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["independent_log_operator_verified"])
  self.assertFalse(r["preexisting_third_party_checkpoint_verified"])
 def test_wrong_historical_external_root(self):
  self.external_old="f"*64
  with self.assertRaisesRegex(ValueError,"HISTORICAL_ROOT_PIN_CHANGED"):self.check_offline()
 def test_wrong_current_external_root(self):
  self.external_new="f"*64
  with self.assertRaisesRegex(ValueError,"CURRENT_ROOT_PIN_CHANGED"):self.check_offline()
 def test_forged_new_head_signature(self):
  self.new["signature_b64"]=base64.b64encode(b"q"*64).decode()
  self.rebind()
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_SIGNATURE_INVALID"):self.check_offline()
 def test_new_head_log_substituted(self):
  self.new["log_id"]="another-log";self.sign();self.rebind()
  with self.assertRaisesRegex(ValueError,"LOG_TREE_ID_CHANGED"):self.check_offline()
 def test_head_rollback(self):
  self.new["tree_size"]=1;self.sign();self.rebind()
  with self.assertRaisesRegex(ValueError,"TREE_ROLLBACK_OR_UTC_CLAIM_INVALID"):self.check_offline()
 def test_utc_claim_backward(self):
  self.new["issued_utc_claim"]="2026-11-28T16:00:00Z"
  self.sign();self.rebind()
  with self.assertRaisesRegex(ValueError,"TREE_ROLLBACK_OR_UTC_CLAIM_INVALID"):self.check_offline()
 def test_utc_claim_after_bound(self):
  self.new["issued_utc_claim"]="2026-11-28T18:00:00Z"
  self.sign();self.rebind()
  with self.assertRaisesRegex(ValueError,"TREE_ROLLBACK_OR_UTC_CLAIM_INVALID"):self.check_offline()
 def test_wrong_previous_root(self):
  self.new["previous_root_sha256"]="f"*64;self.sign();self.rebind()
  with self.assertRaisesRegex(ValueError,"NEW_HEAD_PREVIOUS_ROOT_CHANGED"):self.check_offline()
 def test_wrong_audit_node(self):
  self.proof["audit_path"][0]="f"*64;self.rebind()
  with self.assertRaisesRegex(ValueError,"CONSISTENCY_ROOT_DIVERGENCE"):self.check_offline()
 def test_missing_audit_path(self):
  self.proof["audit_path"]=[];self.rebind()
  with self.assertRaisesRegex(ValueError,"CONSISTENCY_PROOF_INCOMPLETE"):self.check_offline()
 def test_trailing_audit_path(self):
  self.proof["audit_path"].append("a"*64);self.rebind()
  with self.assertRaisesRegex(ValueError,"CONSISTENCY_TRAILING_PROOF"):self.check_offline()
 def test_proof_tree_size_changed(self):
  self.proof["new_size"]=4;self.rebind()
  with self.assertRaisesRegex(ValueError,"CONSISTENCY_PROOF_SIZE_CHANGED"):self.check_offline()
 def test_equal_size_same_root(self):
  self.assertTrue(consistency(2,2,self.old["root_sha256"],
    self.old["root_sha256"],[]))
 def test_equal_size_different_root(self):
  with self.assertRaisesRegex(ValueError,"EQUAL_SIZE_ROOT_FORK"):
   consistency(2,2,self.old["root_sha256"],self.new_root,[])
 def test_equal_size_with_audit_path(self):
  with self.assertRaisesRegex(ValueError,"EQUAL_SIZE_ROOT_FORK"):
   consistency(2,2,self.old["root_sha256"],self.old["root_sha256"],[self.third.hex()])
 def test_old_root_swapped_in_plan(self):
  self.old["root_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:old_head_sha256"):self.check_offline()
if __name__=="__main__":unittest.main()
