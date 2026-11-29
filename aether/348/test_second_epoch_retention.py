import base64,copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"347"))
from test_retention_history_highwater import RetentionHistory347
from second_epoch_retention import verify,verify_second,transition_events,sha,rawsha
from rotated_key_custody import canon
def pem(k):return k.public_key().public_bytes(serialization.Encoding.PEM,
 serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class SecondEpoch348(unittest.TestCase):
 def setUp(self):
  f=RetentionHistory347();f.setUp();self.f=f
  g=f.f;h=g.f
  self.private=Ed25519PrivateKey.generate();pub=pem(self.private)
  self.ids=["transition-348-"+str(i) for i in range(3)]
  self.plan={"schema":"AETHER-348/second-epoch-v1",
   "source347_plan_sha256":sha(f.plan),
   "source346_capture_sha256":sha(f.capture),
   "history347_sha256":sha(f.history),
   "highwater347_sha256":sha(f.highwater),
   "native_bundle_sha256":sha(h.bundle),"account":"111111111111",
   "profile":"synthetic348","witness_pem":pub,
   "witness_pem_sha256":rawsha(pub.encode()),
   "witness_controller_claim":"separate-witness-348",
   "expected_transition_request_ids":self.ids.copy(),
   "minimum_epoch_gap_seconds":60,"maximum_epoch_gap_seconds":7200,
   "prior_timestamp_sha256":"c"*64}
  self.pin=sha(self.plan)
  self.second={"schema":"AETHER-348/second-readback-v1",
    "plan_sha256":self.pin,"sts_account":"111111111111",
    "records":copy.deepcopy(f.capture["records"])}
  for r in self.second["records"]:
   r["retain_until_utc_claim"]="2027-12-29T00:00:00Z"
   r["retention_request_id"]="synthetic-348-new-readback"
  self.events=[{"eventID":"transition-event-348-"+str(i),
     "eventTime":"2026-11-29T03:30:00Z"} for i in range(3)]
  self.native={"cloudtrail_signature_matches_selected_key":True,
      "log_uncompressed_sha256":"f"*64}
  self.sign()
 def sign(self,**changes):
  body={"schema":"AETHER-348/signed-time-claim-v1",
    "controller_claim":self.plan["witness_controller_claim"],
    "plan_sha256":self.pin,"highwater347_sha256":sha(self.f.highwater),
    "second_capture_sha256":sha(self.second),
    "transition_ids":[e["eventID"] for e in self.events],
    "prior_timestamp_sha256":self.plan["prior_timestamp_sha256"],
    "observation_utc_claim":"2026-11-29T04:00:00Z",
    "nonce_b64":base64.b64encode(b"t"*32).decode()}
  body.update(changes)
  self.receipt={**body,"signature_b64":base64.b64encode(self.private.sign(canon(body))).decode()}
 def check(self):
  f=self.f;g=f.f;h=g.f
  with patch("second_epoch_retention.transition_events",return_value=(self.native,self.events)):
   return verify(self.plan,self.pin,f.plan,g.plan,h.plan,h.source.plan,h.saved,
      h.bundle,h.source.f.plan,f.capture,f.history,f.highwater,f.external,
      self.second,self.receipt)
 def test_valid_second_epoch_with_synthetic_events(self):
  out=self.check()
  self.assertTrue(out["second_epoch_retention_consistent"])
  self.assertEqual(out["matched_transition_events"],3)
 def test_hold_persists(self):
  result=self.check()
  self.assertFalse(result["physical_act_allowed"])
  self.assertFalse(result["independent_timestamp_verified"])
  self.assertFalse(result["separate_beneficial_custody_verified"])
 def test_prior_history_changed(self):
  self.f.history[0]["sequence"]=99
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:history347_sha256"):self.check()
 def test_prior_highwater_changed(self):
  self.f.highwater["sequence"]=99
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:highwater347_sha256"):self.check()
 def test_second_version_swapped(self):
  self.second["records"][0]["version"]="old"
  with self.assertRaisesRegex(ValueError,"SECOND_VERSION_CHANGED"):self.check()
 def test_retention_rollback(self):
  self.second["records"][1]["retain_until_utc_claim"]="2027-01-01T00:00:00Z"
  with self.assertRaisesRegex(ValueError,"SECOND_RETENTION_ROLLBACK"):self.check()
 def test_no_extension_rejected(self):
  for row,base in zip(self.second["records"],self.f.capture["records"]):
   row["retain_until_utc_claim"]=base["retain_until_utc_claim"]
  with self.assertRaisesRegex(ValueError,"ALL_THREE_RETENTION_EXTENSIONS_REQUIRED"):self.check()
 def test_hold_lost(self):
  self.second["records"][0]["legal_hold_status"]="OFF"
  with self.assertRaisesRegex(ValueError,"SECOND_LOCK_POLICY_LOST"):self.check()
 def test_mode_downgraded(self):
  self.second["records"][0]["retention_mode"]="GOVERNANCE"
  with self.assertRaisesRegex(ValueError,"SECOND_LOCK_POLICY_LOST"):self.check()
 def test_timestamp_signature_forged(self):
  self.receipt["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"TIMESTAMP_SIGNATURE_INVALID"):self.check()
 def test_timestamp_second_epoch_changed(self):
  self.sign(second_capture_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"TIMESTAMP_ANCESTRY_CHANGED"):self.check()
 def test_timestamp_prior_pin_changed(self):
  self.sign(prior_timestamp_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"TIMESTAMP_ANCESTRY_CHANGED"):self.check()
 def test_timestamp_before_highwater(self):
  self.sign(observation_utc_claim="2026-11-29T02:00:00Z")
  with self.assertRaisesRegex(ValueError,"EPOCH_TIME_CLAIM_OUT_OF_RANGE"):self.check()
 def test_transition_after_timestamp(self):
  self.events[0]["eventTime"]="2026-11-29T05:00:00Z";self.sign()
  with self.assertRaisesRegex(ValueError,"TRANSITION_CLAIM_AFTER_WITNESS"):self.check()
 def test_witness_same_signer(self):
  self.plan["witness_pem"]=self.f.plan["signer_pem"]
  self.plan["witness_pem_sha256"]=self.f.plan["signer_pem_sha256"];self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESS_REUSES_347_SIGNER"):self.check()
 def test_witness_same_controller(self):
  self.plan["witness_controller_claim"]=self.f.plan["controller_claim"];self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESS_CONTROLLER_REUSED"):self.check()
 def test_unsigned_transition_log_missing_selected_events(self):
  h=self.f.f.f
  with self.assertRaisesRegex(ValueError,"SIGNED_RETENTION_EVENT_MISSING_OR_AMBIGUOUS"):
   transition_events(self.plan,h.source.f.plan,self.f.capture,self.second,h.bundle)
if __name__=="__main__":unittest.main()
