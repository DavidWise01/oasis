import base64,copy,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from checkpoint_qualification import verify,assess,sha,canon,node
class Checkpoint365(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,
      serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.old=["%064x"%i for i in range(1,4)]
  self.new=self.old+["%064x"%i for i in range(4,7)]
  self.history=self.new[4]
  self.old_ck=self.make(self.old,"2026-11-28T10:00:00Z")
  self.new_ck=self.make(self.new,"2026-11-29T10:00:00Z")
  self.plan={"schema":"AETHER-365/checkpoints-v1","log_id":"synthetic-log",
   "log_public_pem":pem,"log_key_sha256":hashlib.sha256(pem.encode()).hexdigest(),
   "old_checkpoint_sha256":sha(self.old_ck),"new_checkpoint_sha256":sha(self.new_ck),
   "observer_ids":["witness-a","witness-b","witness-c"]}
  self.pin=sha(self.plan);self.historical=sha(self.old_ck)
  self.observations=[{"observer_id":w,"old_checkpoint_sha256":self.historical,
   "new_checkpoint_sha256":sha(self.new_ck)} for w in self.plan["observer_ids"]]
 def make(self,leaves,t):
  body={"schema":"AETHER-365/checkpoint-v1","log_id":"synthetic-log",
        "size":len(leaves),"root":node(leaves),"issued_utc_claim":t}
  return {**body,"signature_b64":base64.b64encode(self.key.sign(canon(body))).decode()}
 def check(self):
  return verify(self.plan,self.pin,self.old_ck,self.new_ck,
      self.old,self.new,self.historical,self.history,self.observations)
 def reject(self,reason):
  with self.assertRaisesRegex(ValueError,reason):self.check()
 def test_valid_synthetic_still_hold(self):
  x=self.check();self.assertTrue(x["synthetic_prefix_consistent"])
  self.assertEqual(x["operational_authority"],"HOLD")
  self.assertFalse(x["independent_publication_verified"])
 def test_old_checkpoint_tampered(self):
  self.old_ck["root"]="f"*64;self.reject("CHECKPOINT_SIGNATURE_INVALID")
 def test_new_checkpoint_tampered(self):
  self.new_ck["root"]="f"*64;self.reject("CHECKPOINT_SIGNATURE_INVALID")
 def test_historical_pin_substituted(self):
  self.historical="f"*64;self.reject("HISTORICAL_CHECKPOINT_PIN_CHANGED")
 def test_plan_pin_substituted(self):
  self.pin="f"*64;self.reject("PLAN_PIN_CHANGED")
 def test_log_key_pin_substituted(self):
  self.plan["log_key_sha256"]="f"*64;self.pin=sha(self.plan);self.reject("LOG_KEY_PIN")
 def test_old_prefix_rewritten(self):
  self.old[0]="f"*64;self.reject("PREFIX_REWRITE")
 def test_new_prefix_rewritten(self):
  self.new[0]="f"*64;self.reject("PREFIX_REWRITE")
 def test_history_missing(self):
  self.history="f"*64;self.reject("HISTORY_NOT_INCLUDED")
 def test_observer_fork(self):
  self.observations[2]["new_checkpoint_sha256"]="f"*64
  self.reject("OBSERVER_CHECKPOINT_CONFLICT")
 def test_duplicate_observer(self):
  self.observations[2]["observer_id"]="witness-a";self.reject("OBSERVER_ID_REUSED")
 def test_missing_observer(self):
  self.observations.pop();self.reject("OBSERVATION_COUNT")
 def test_wrong_log_id(self):
  self.new_ck["log_id"]="attacker-log";self.reject("CHECKPOINT_SIGNATURE_INVALID")
 def test_new_checkpoint_pin_changed(self):
  self.plan["new_checkpoint_sha256"]="f"*64;self.pin=sha(self.plan)
  self.reject("NEW_CHECKPOINT_PIN_CHANGED")
 def test_bad_signature_base64(self):
  self.new_ck["signature_b64"]="!!";self.reject("CHECKPOINT_SIGNATURE_INVALID")
 def test_bool_size(self):
  self.new_ck["size"]=True;self.reject("CHECKPOINT_SIZE")
 def test_size_rollback(self):
  self.new=self.old[:-1];self.reject("SIZE_OR_ROLLBACK")
 def test_all_inputs_repin_counterexample(self):
  prior=self.old
  alternate=["%064x"%i for i in range(21,27)]
  self.old=alternate[:3];self.new=alternate;self.history=alternate[4]
  self.old_ck=self.make(self.old,"2026-11-28T10:00:00Z")
  self.new_ck=self.make(self.new,"2026-11-29T10:00:00Z")
  self.historical=sha(self.old_ck)
  self.plan["old_checkpoint_sha256"]=self.historical
  self.plan["new_checkpoint_sha256"]=sha(self.new_ck)
  self.pin=sha(self.plan)
  for o in self.observations:
   o["old_checkpoint_sha256"]=self.historical
   o["new_checkpoint_sha256"]=sha(self.new_ck)
  self.assertNotEqual(prior,self.old)
  x=self.check();self.assertTrue(x["synthetic_signed_checkpoints_valid"])
  self.assertFalse(x["historical_finality_verified"])
 def test_assess_quarantine(self):
  x=assess({},self.pin,self.old_ck,self.new_ck,self.old,self.new,self.historical,self.history,self.observations)
  self.assertEqual(x["classification"],"QUARANTINE_HOLD")
  self.assertFalse(x["physical_act_allowed"])
if __name__=="__main__":unittest.main()
