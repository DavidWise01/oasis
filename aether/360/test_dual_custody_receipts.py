import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"359"),str(ROOT/"360")]
from test_recipient_delivery_ack import RecipientDeliveryAck359
from dual_custody_receipts import inspect,qualify,sha,rawsha,canon
def pem(k):return k.public_key().public_bytes(
    serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class DualCustody360(unittest.TestCase):
 def setUp(self):
  self.f=RecipientDeliveryAck359();self.f.setUp()
  self.private=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
  self.prior="e"*64
  self.plan={"schema":"AETHER-360/dual-custody-v1",
    "source359_plan_sha256":sha(self.f.plan),
    "ack_batch_sha256":sha(self.f.acks),
    "channels":[{"channel_id":"custodian-"+str(i),
      "controller_claim":"declared-controller-"+str(i),
      "endpoint_claim":"https://custodian-"+str(i)+".invalid",
      "public_pem":pem(k),"public_key_sha256":rawsha(pem(k).encode())}
       for i,k in enumerate(self.private)],
    "prior_custody_sha256":self.prior,
    "max_claimed_utc":"2026-11-28T17:30:00Z",
    "minimum_sequence":20}
  self.pin=sha(self.plan)
  self.custody={"schema":"AETHER-360/custody-batch-v1",
     "records":[self.make(0),self.make(1)]}
 def sign(self,body,i):
  return {**body,"signature_b64":base64.b64encode(
    self.private[i].sign(canon(body))).decode()}
 def make(self,i):
  c=self.plan["channels"][i]
  body={"schema":"AETHER-360/signed-custody-receipt-v1",
    "channel_id":c["channel_id"],
    "controller_claim":c["controller_claim"],
    "endpoint_claim":c["endpoint_claim"],
    "source359_sha256":sha(self.f.plan),
    "ack_batch_sha256":sha(self.f.acks),
    "ack_receipt_sha256":[sha(r) for r in self.f.acks["receipts"]],
    "prior_custody_sha256":self.prior,
    "sequence":20+i,"observed_utc_claim":"2026-11-28T17:20:0"+str(i)+"Z",
    "nonce_b64":base64.b64encode(bytes([90+i])*32).decode()}
  return self.sign(body,i)
 def mutate(self,i,**changes):
  body={k:v for k,v in self.custody["records"][i].items() if k!="signature_b64"}
  body.update(changes)
  self.custody["records"][i]=self.sign(body,i)
 def offline(self):
  return inspect(self.plan,self.pin,self.f.plan,self.f.acks,
    self.custody,self.prior)
 def full(self):
  f=self.f;g=f.f;h=g.f;i=h.f;j=i.f;k=j.f
  return qualify(self.plan,self.pin,f.plan,g.plan,h.plan,i.plan,j.plan,k.plan,
    k.bundle,k.capture,k.receipt,k.external,
    i.old,j.proof,i.new,i.proof,h.records,g.gossip,f.acks,self.custody,
    self.prior,i.external_old,i.external_new)
 def test_two_valid_custody_signatures(self):
  r=self.offline()
  self.assertEqual(r["custody_records_checked"],2)
  self.assertEqual(r["recipient_receipts_bound"],4)
 def test_full_frozen_359_chain(self):
  r=self.full()
  self.assertTrue(r["frozen_359_qualified"])
  self.assertEqual(r["operational_authority"],"HOLD")
 def test_custody_not_independently_authenticated(self):
  r=self.full()
  self.assertFalse(r["external_receipt_retrieval_authenticated"])
  self.assertFalse(r["historical_custody_verified"])
  self.assertFalse(r["physical_act_allowed"])
 def test_forged_channel_signature(self):
  self.custody["records"][1]["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"CUSTODY_SIGNATURE_INVALID"):self.offline()
 def test_changed_prior_pin(self):
  self.prior="f"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_PRIOR_CUSTODY_PIN_CHANGED"):self.offline()
 def test_changed_source_ack_hash(self):
  self.mutate(0,ack_batch_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"CUSTODY_ANCESTRY_CHANGED"):self.offline()
 def test_changed_receipt_hash_list(self):
  self.mutate(1,ack_receipt_sha256=["f"*64]*4)
  with self.assertRaisesRegex(ValueError,"CUSTODY_RECEIPT_SET_CHANGED"):self.offline()
 def test_controller_substitution(self):
  self.mutate(0,controller_claim="new-controller")
  with self.assertRaisesRegex(ValueError,"CUSTODY_ANCESTRY_CHANGED"):self.offline()
 def test_endpoint_substitution(self):
  self.mutate(1,endpoint_claim="https://malicious.invalid")
  with self.assertRaisesRegex(ValueError,"CUSTODY_ANCESTRY_CHANGED"):self.offline()
 def test_replay_sequence(self):
  self.mutate(0,sequence=19)
  with self.assertRaisesRegex(ValueError,"CUSTODY_ROLLBACK"):self.offline()
 def test_boolean_sequence(self):
  self.mutate(1,sequence=True)
  with self.assertRaisesRegex(ValueError,"CUSTODY_ROLLBACK"):self.offline()
 def test_pretend_early_custody(self):
  self.mutate(0,observed_utc_claim="2026-11-28T17:10:00Z")
  with self.assertRaisesRegex(ValueError,"CUSTODY_TIME_CLAIM_INVALID"):self.offline()
 def test_late_custody(self):
  self.mutate(1,observed_utc_claim="2026-11-28T18:00:00Z")
  with self.assertRaisesRegex(ValueError,"CUSTODY_TIME_CLAIM_INVALID"):self.offline()
 def test_reverse_channel_order(self):
  self.mutate(1,observed_utc_claim="2026-11-28T17:20:00Z")
  # Equal times are allowed; strictly earlier second observation fails.
  self.mutate(0,observed_utc_claim="2026-11-28T17:20:02Z")
  with self.assertRaisesRegex(ValueError,"CUSTODY_CHANNEL_ORDER_CLAIM_INVALID"):self.offline()
 def test_duplicate_channel_public_key(self):
  self.plan["channels"][1]["public_pem"]=self.plan["channels"][0]["public_pem"]
  self.plan["channels"][1]["public_key_sha256"]=self.plan["channels"][0]["public_key_sha256"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"CHANNELS_NOT_DISTINCT_BY_DECLARATION"):self.offline()
 def test_duplicate_controller(self):
  self.plan["channels"][1]["controller_claim"]=self.plan["channels"][0]["controller_claim"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"CHANNELS_NOT_DISTINCT_BY_DECLARATION"):self.offline()
 def test_one_channel_missing(self):
  self.custody["records"].pop()
  with self.assertRaisesRegex(ValueError,"EXACT_TWO_CUSTODY_RECORDS_REQUIRED"):self.offline()
 def test_frozen_ack_batch_changed(self):
  self.f.acks["receipts"][0]["recipient_sequence"]=77
  with self.assertRaisesRegex(ValueError,"FROZEN_359_SOURCE_CHANGED"):self.offline()
if __name__=="__main__":unittest.main()
