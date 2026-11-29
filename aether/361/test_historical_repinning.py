import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"360"),str(ROOT/"361")]
from test_dual_custody_receipts import DualCustody360
from historical_repinning import verify_anchor,challenge,qualify,sha,rawsha,canon
def pem(k):return k.public_key().public_bytes(
    serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class HistoricalRepinning361(unittest.TestCase):
 def setUp(self):
  self.f=DualCustody360();self.f.setUp()
  self.issuer=Ed25519PrivateKey.generate()
  pub=pem(self.issuer)
  self.plan={"schema":"AETHER-361/historical-receipt-v1",
     "source360_plan_sha256":sha(self.f.plan),
     "custody360_sha256":sha(self.f.custody),
     "historical_issuer_pem":pub,
     "historical_issuer_key_sha256":rawsha(pub.encode()),
     "historical_issuer_claim":"declared-external-issuer",
     "external_receipt_id":"receipt-361-synthetic",
     "external_receipt_sha256":"",
     "max_historical_utc_claim":"2026-11-28T17:40:00Z"}
  self.sign()
  self.repin()
 def sign(self,**changes):
  body={"schema":"AETHER-361/external-receipt-v1",
     "receipt_id":"receipt-361-synthetic",
     "issuer_claim":"declared-external-issuer",
     "source360_plan_sha256":sha(self.f.plan),
     "custody360_sha256":sha(self.f.custody),
     "ack_batch_sha256":self.f.plan["ack_batch_sha256"],
     "issued_utc_claim":"2026-11-28T17:22:00Z",
     "nonce_b64":base64.b64encode(b"j"*32).decode()}
  body.update(changes)
  self.receipt={**body,"signature_b64":base64.b64encode(
     self.issuer.sign(canon(body))).decode()}
 def repin(self):
  self.external=sha(self.receipt)
  self.plan["external_receipt_sha256"]=self.external
  self.pin=sha(self.plan)
 def offline(self):
  return verify_anchor(self.plan,self.pin,self.f.plan,
    self.f.custody,self.receipt,self.external)
 def full(self):
  f=self.f;g=f.f;h=g.f;i=h.f;j=i.f;k=j.f
  return qualify(self.plan,self.pin,f.plan,g.plan,h.plan,i.plan,
    j.plan,k.plan,k.f.plan,k.f.bundle,k.f.capture,k.f.receipt,k.f.external,
    j.old,k.proof,j.new,j.proof,i.records,h.gossip,g.acks,f.custody,
    f.prior,self.receipt,self.external,j.external_old,j.external_new)
 def test_valid_fixed_receipt_pin(self):
  self.assertEqual(self.offline()["historical_receipt_sha256"],self.external)
 def test_hold_independence_unproved(self):
  result=self.offline()
  self.assertTrue("historical_receipt_sha256" in result)
  self.assertNotIn("independent_operator_control_verified",result)
 def test_full_chain_frozen360(self):
  result=self.full()
  self.assertEqual(result["operational_authority"],"HOLD")
  self.assertFalse(result["physical_act_allowed"])
  self.assertTrue(result["frozen_360_qualified"])
 def test_fixed_pin_rejects_modified_record(self):
  self.receipt["receipt_id"]="reissued"
  with self.assertRaisesRegex(ValueError,"EXTERNAL_HISTORY_PIN_CHANGED"):self.offline()
 def test_fixed_pin_rejects_resigned_receipt(self):
  self.sign(issued_utc_claim="2026-11-28T17:23:00Z")
  with self.assertRaisesRegex(ValueError,"EXTERNAL_HISTORY_PIN_CHANGED"):self.offline()
 def test_invalid_signature_when_fully_rebound(self):
  self.receipt["signature_b64"]=base64.b64encode(b"x"*64).decode()
  self.repin()
  with self.assertRaisesRegex(ValueError,"HISTORICAL_SIGNATURE_INVALID"):self.offline()
 def test_wrong_source360_commitment(self):
  self.sign(source360_plan_sha256="a"*64);self.repin()
  with self.assertRaisesRegex(ValueError,"HISTORICAL_SOURCE_BINDING_CHANGED"):self.offline()
 def test_wrong_custody360_hash(self):
  self.sign(custody360_sha256="f"*64);self.repin()
  with self.assertRaisesRegex(ValueError,"HISTORICAL_SOURCE_BINDING_CHANGED"):self.offline()
 def test_wrong_ack_batch_hash(self):
  self.sign(ack_batch_sha256="f"*64);self.repin()
  with self.assertRaisesRegex(ValueError,"HISTORICAL_SOURCE_BINDING_CHANGED"):self.offline()
 def test_earlier_than_custody_claim(self):
  self.sign(issued_utc_claim="2026-11-28T17:10:00Z");self.repin()
  with self.assertRaisesRegex(ValueError,"HISTORICAL_UTC_CLAIM_BEFORE_CUSTODY"):self.offline()
 def test_later_than_cutoff_claim(self):
  self.sign(issued_utc_claim="2026-11-28T18:00:00Z");self.repin()
  with self.assertRaisesRegex(ValueError,"HISTORICAL_UTC_CLAIM_AFTER_CUTOFF"):self.offline()
 def test_frozen_plan360_replaced(self):
  self.f.plan["minimum_sequence"]=123
  with self.assertRaisesRegex(ValueError,"FROZEN_360_SOURCE_CHANGED"):self.offline()
 def test_frozen_custody360_replaced(self):
  self.f.custody["records"][0]["sequence"]=999
  with self.assertRaisesRegex(ValueError,"FROZEN_360_SOURCE_CHANGED"):self.offline()
 def test_issuer_key_reused_from_custodian(self):
  self.plan["historical_issuer_pem"]=self.f.plan["channels"][0]["public_pem"]
  self.plan["historical_issuer_key_sha256"]=rawsha(
      self.plan["historical_issuer_pem"].encode())
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"EXTERNAL_ISSUER_KEY_REUSED"):self.offline()
 def test_coordinated_local_repin_blocked_by_fixed_external_pin(self):
  alter_plan=copy.deepcopy(self.f.plan)
  alter_custody=copy.deepcopy(self.f.custody)
  alter_receipt=copy.deepcopy(self.receipt)
  alter_plan["minimum_sequence"]=21
  alter_custody["records"][0]["sequence"]=21
  result=challenge(self.plan,self.pin,self.f.plan,self.f.custody,
     self.receipt,self.external,alter_plan,alter_custody,alter_receipt)
  self.assertTrue(result["fixed_external_pin_rejects_variant"])
 def test_no_changed_variant(self):
  with self.assertRaisesRegex(ValueError,"NO_COORDINATED_REPINNING_VARIANT"):
   challenge(self.plan,self.pin,self.f.plan,self.f.custody,self.receipt,
     self.external,copy.deepcopy(self.f.plan),copy.deepcopy(self.f.custody),
     copy.deepcopy(self.receipt))
 def test_external_anchor_caller_control_limit(self):
  self.sign(issued_utc_claim="2026-11-28T17:23:00Z")
  self.repin()
  self.assertEqual(self.offline()["historical_receipt_sha256"],self.external)
  # Re-signing and re-pinning all local inputs passes when the external
  # historical trust root is also controlled by the same party.
 def test_channel_issuer_claim_reused(self):
  self.plan["historical_issuer_claim"]=self.f.plan["channels"][0]["controller_claim"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"EXTERNAL_ISSUER_CONTROLLER_CLAIM_REUSED"):self.offline()
if __name__=="__main__":unittest.main()
