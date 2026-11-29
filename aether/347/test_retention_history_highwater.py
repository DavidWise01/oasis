import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"346"))
from test_object_lock_custody import LockCustody346
from retention_history_highwater import verify,sha,canon,rawsha
def pem(k):return k.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class RetentionHistory347(unittest.TestCase):
 def setUp(self):
  f=LockCustody346();f.setUp();self.f=f
  self.capture=f.capture()
  self.private=Ed25519PrivateKey.generate();public=pem(self.private)
  self.history=[];prior=sha(self.capture)
  for i in range(2):
   entry={"schema":"AETHER-347/retention-observation-v1",
    "sequence":50+i,"previous_sha256":prior,
    "observed_utc_claim":f"2026-11-29T0{i+1}:00:00Z",
    "capture346_sha256":sha(self.capture),
    "records":[{"role":r["role"],"version":r["version"],
        "mode":r["retention_mode"],"retain_until_utc_claim":r["retain_until_utc_claim"],
        "legal_hold_status":r["legal_hold_status"]} for r in self.capture["records"]]}
   self.history.append(entry);prior=sha(entry)
  self.plan={"schema":"AETHER-347/history-v1",
    "source346_plan_sha256":sha(f.plan),
    "source346_capture_sha256":sha(self.capture),
    "history_sha256":sha(self.history),
    "prior_highwater_sha256":"a"*64,
    "signer_pem":public,"signer_pem_sha256":rawsha(public.encode()),
    "controller_claim":"custodian-claim-347",
    "start_sequence":50,"max_observation_gap_seconds":7200}
  self.external="a"*64
  self.sign()
 def sign(self,**changes):
  self.pin=sha(self.plan)
  body={"schema":"AETHER-347/signed-highwater-v1",
   "controller_claim":self.plan["controller_claim"],
   "history_head_sha256":sha(self.history[-1]),
   "source346_capture_sha256":sha(self.capture),
   "prior_highwater_sha256":self.external,"sequence":52,
   "observed_utc_claim":"2026-11-29T03:00:00Z",
   "nonce_b64":base64.b64encode(b"3"*32).decode()}
  body.update(changes)
  self.highwater={**body,"signature_b64":base64.b64encode(self.private.sign(canon(body))).decode()}
 def check(self):
  f=self.f;g=f.f
  return verify(self.plan,self.pin,f.plan,g.plan,g.source.plan,
     g.saved,g.bundle,g.source.f.plan,self.capture,
     self.history,self.highwater,self.external)
 def update_history_pin(self):
  self.plan["history_sha256"]=sha(self.history);self.sign()
 def test_valid_signed_history(self):
  out=self.check()
  self.assertTrue(out["retention_history_consistent"])
  self.assertEqual(out["observations"],2)
 def test_hold_and_no_independent_custody(self):
  out=self.check();self.assertEqual(out["operational_authority"],"HOLD")
  self.assertFalse(out["physical_act_allowed"])
  self.assertFalse(out["external_custody_independently_verified"])
 def test_changed_frozen_346_capture(self):
  self.capture["records"][0]["version"]="replaced"
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_prior_pin_substitution(self):
  self.external="f"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_PRIOR_HIGHWATER_CHANGED"):self.check()
 def test_missing_history_entry(self):
  self.history.pop();self.update_history_pin()
  with self.assertRaisesRegex(ValueError,"HISTORY_LENGTH_INVALID"):self.check()
 def test_sequence_rollback(self):
  self.history[1]["sequence"]=50;self.update_history_pin()
  with self.assertRaisesRegex(ValueError,"HISTORY_ANCESTRY_OR_ROLLBACK"):self.check()
 def test_predecessor_fork(self):
  self.history[1]["previous_sha256"]="f"*64;self.update_history_pin()
  with self.assertRaisesRegex(ValueError,"HISTORY_ANCESTRY_OR_ROLLBACK"):self.check()
 def test_observation_time_backward(self):
  self.history[1]["observed_utc_claim"]="2026-11-29T00:00:00Z";self.update_history_pin()
  with self.assertRaisesRegex(ValueError,"HISTORY_TIME_ORDER_CLAIM_INVALID"):self.check()
 def test_observation_gap_too_large(self):
  self.history[1]["observed_utc_claim"]="2026-11-29T09:00:00Z";self.update_history_pin()
  with self.assertRaisesRegex(ValueError,"HISTORY_TIME_ORDER_CLAIM_INVALID"):self.check()
 def test_version_mutated(self):
  self.history[1]["records"][1]["version"]="old";self.update_history_pin()
  with self.assertRaisesRegex(ValueError,"HISTORY_VERSION_CHANGED"):self.check()
 def test_compliance_lost(self):
  self.history[1]["records"][1]["mode"]="GOVERNANCE";self.update_history_pin()
  with self.assertRaisesRegex(ValueError,"HISTORY_COMPLIANCE_LOST"):self.check()
 def test_hold_lost(self):
  self.history[1]["records"][2]["legal_hold_status"]="OFF";self.update_history_pin()
  with self.assertRaisesRegex(ValueError,"HISTORY_LEGAL_HOLD_LOST"):self.check()
 def test_insufficient_retention(self):
  self.history[1]["records"][0]["retain_until_utc_claim"]="2026-01-01T00:00:00Z"
  self.update_history_pin()
  with self.assertRaisesRegex(ValueError,"HISTORY_RETENTION_BELOW_FROZEN_BASELINE"):self.check()
 def test_highwater_signature_forged(self):
  self.highwater["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"HIGHWATER_SIGNATURE_INVALID"):self.check()
 def test_highwater_head_replayed(self):
  self.sign(history_head_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"HIGHWATER_CHAIN_OR_REPLAY"):self.check()
 def test_highwater_sequence_rollback(self):
  self.sign(sequence=51)
  with self.assertRaisesRegex(ValueError,"HIGHWATER_CHAIN_OR_REPLAY"):self.check()
 def test_highwater_time_backwards(self):
  self.sign(observed_utc_claim="2026-11-28T03:00:00Z")
  with self.assertRaisesRegex(ValueError,"HIGHWATER_TIME_BACKWARD"):self.check()
if __name__=="__main__":unittest.main()
