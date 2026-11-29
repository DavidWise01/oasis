import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"356"),str(ROOT/"357")]
from test_append_only_consistency import AppendOnly356
from split_view_witness import qualify,validate,sha,rawsha,canon
def pem(k):return k.public_key().public_bytes(
 serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class SplitView357(unittest.TestCase):
 def setUp(self):
  self.f=AppendOnly356();self.f.setUp()
  self.private=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
  self.plan={"schema":"AETHER-357/split-view-v1",
   "source356_plan_sha256":sha(self.f.plan),
   "old_head_sha256":sha(self.f.old),
   "new_head_sha256":sha(self.f.new),
   "consistency_proof_sha256":sha(self.f.proof),
   "log_id":self.f.f.plan["log_id"],
   "witnesses":[{"witness_id":"mirror-"+str(i),
      "endpoint_claim":"https://synthetic-"+str(i)+".invalid",
      "controller_claim":"synthetic-operator-"+str(i),
      "public_pem":pem(k),"public_key_sha256":rawsha(pem(k).encode())}
        for i,k in enumerate(self.private)],
   "earliest_witness_utc_claim":"2026-11-28T17:10:00Z",
   "latest_witness_utc_claim":"2026-11-28T17:25:00Z"}
  self.pin=sha(self.plan)
  self.records={"schema":"AETHER-357/witness-batch-v1",
    "old":[self.make(i,self.f.old,10,"2026-11-28T17:11:00Z") for i in (0,1)],
    "new":[self.make(i,self.f.new,11,"2026-11-28T17:13:00Z") for i in (0,1)]}
 def make(self,i,head,sequence,when):
  w=self.plan["witnesses"][i]
  body={"schema":"AETHER-357/tree-head-observation-v1",
      "witness_id":w["witness_id"],"endpoint_claim":w["endpoint_claim"],
      "controller_claim":w["controller_claim"],
      "source_tree_head_sha256":sha(head),"log_id":self.plan["log_id"],
      "tree_size":head["tree_size"],"root_sha256":head["root_sha256"],
      "observed_utc_claim":when,"sequence":sequence,
      "nonce_b64":base64.b64encode(bytes([i+50])*32).decode()}
  return {**body,"signature_b64":base64.b64encode(
    self.private[i].sign(canon(body))).decode()}
 def resign(self,epoch,i,**changes):
  record={k:v for k,v in self.records[epoch][i].items() if k!="signature_b64"}
  record.update(changes)
  self.records[epoch][i]={**record,"signature_b64":base64.b64encode(
    self.private[i].sign(canon(record))).decode()}
 def offline(self):
  f=self.f
  return validate(self.plan,self.pin,f.plan,f.old,f.new,f.proof,self.records)
 def full(self):
  f=self.f;old=f.f;before=old.f
  return qualify(self.plan,self.pin,f.plan,old.plan,before.plan,
    before.bundle,before.capture,before.receipt,before.external,
    f.old,old.proof,f.new,f.proof,self.records,
    f.external_old,f.external_new)
 def test_two_witnesses_full_frozen_356(self):
  r=self.full()
  self.assertTrue(r["frozen_356_qualified"])
  self.assertTrue(r["same_size_root_agreement"])
  self.assertEqual(r["witness_records_checked"],4)
 def test_hold_custody_not_independent(self):
  r=self.full()
  self.assertEqual(r["operational_authority"],"HOLD")
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["beneficial_control_separation_verified"])
  self.assertFalse(r["split_view_globally_excluded"])
 def test_genuine_signed_split_view_on_new_head(self):
  self.resign("new",1,root_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"SPLIT_VIEW_DETECTED:new"):self.offline()
 def test_signed_split_view_on_old_head(self):
  self.resign("old",0,root_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"SPLIT_VIEW_DETECTED:old"):self.offline()
 def test_signature_forged(self):
  self.records["new"][0]["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"WITNESS_SIGNATURE_INVALID"):self.offline()
 def test_frozen_head_replaced(self):
  self.f.new["root_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:new_head_sha256"):self.offline()
 def test_decreased_sequence(self):
  self.resign("new",1,sequence=10)
  with self.assertRaisesRegex(ValueError,"WITNESS_ROLLBACK_OR_REPLAY"):self.offline()
 def test_backward_witness_time(self):
  self.resign("new",0,observed_utc_claim="2026-11-28T17:09:00Z")
  with self.assertRaisesRegex(ValueError,"WITNESS_TIME_CLAIM_OUT_OF_BOUNDS"):self.offline()
 def test_witness_after_cutoff(self):
  self.resign("new",1,observed_utc_claim="2026-11-28T18:00:00Z")
  with self.assertRaisesRegex(ValueError,"WITNESS_TIME_CLAIM_OUT_OF_BOUNDS"):self.offline()
 def test_endpoint_substitution(self):
  self.resign("new",0,endpoint_claim="https://attacker.invalid")
  with self.assertRaisesRegex(ValueError,"WITNESS_CLAIM_SUBSTITUTED"):self.offline()
 def test_witness_key_reuse(self):
  self.plan["witnesses"][1]["public_pem"]=self.plan["witnesses"][0]["public_pem"]
  self.plan["witnesses"][1]["public_key_sha256"]=self.plan["witnesses"][0]["public_key_sha256"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESSES_NOT_DISTINCT_BY_DECLARATION"):self.offline()
 def test_controller_label_reuse(self):
  self.plan["witnesses"][1]["controller_claim"]=self.plan["witnesses"][0]["controller_claim"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESSES_NOT_DISTINCT_BY_DECLARATION"):self.offline()
 def test_missing_second_observer(self):
  self.records["old"].pop()
  with self.assertRaisesRegex(ValueError,"EXACT_TWO_PER_EPOCH_REQUIRED"):self.offline()
 def test_wrong_issued_head_sha(self):
  self.resign("old",0,source_tree_head_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"WITNESS_TREE_HEAD_DISAGREEMENT"):self.offline()
 def test_root_claim_replay(self):
  self.resign("new",0,root_sha256=self.f.old["root_sha256"])
  with self.assertRaisesRegex(ValueError,"SPLIT_VIEW_DETECTED"):self.offline()
 def test_wrong_log_identity(self):
  self.resign("new",0,log_id="forged-log")
  with self.assertRaisesRegex(ValueError,"WITNESS_CLAIM_SUBSTITUTED"):self.offline()
 def test_wrong_sequence_type(self):
  self.resign("new",0,sequence=True)
  with self.assertRaisesRegex(ValueError,"WITNESS_CLAIM_SUBSTITUTED"):self.offline()
 def test_wrong_signed_controller(self):
  self.resign("new",1,controller_claim="attacker-controller")
  with self.assertRaisesRegex(ValueError,"WITNESS_CLAIM_SUBSTITUTED"):self.offline()
if __name__=="__main__":unittest.main()
