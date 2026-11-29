import base64,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"341"))
from test_trust_root_challenge import TrustRoot341
from external_registration_gate import verify,sha,canon,rawsha
def pub(k):return k.public_key().public_bytes(serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo).decode()
def sign(k,body):return {**body,"signature_b64":base64.b64encode(k.sign(canon(body))).decode()}
class ExternalRegistration342(unittest.TestCase):
 def setUp(self):
  self.f=TrustRoot341();f=self.f;g=f.f
  self.observer=Ed25519PrivateKey.generate()
  self.witnesses=[Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()]
  self.participants=[{"witness_id":"transport-342-"+str(i),
       "controller_claim":"transport-controller-342-"+str(i),
       "public_key_pem":pub(k),"public_key_sha256":rawsha(pub(k).encode())}
       for i,k in enumerate(self.witnesses)]
  self.plan={"schema":"AETHER-342/plan-v1",
      "source341_plan_sha256":sha(f.plan),
      "source341_challenge_sha256":sha(f.challenge),
      "source341_answers_sha256":sha(f.answers),
      "source340_plan_sha256":sha(g.plan),
      "source340_receipts_sha256":sha(g.receipts),
      "observer_id":"external-observer-342",
      "observer_controller_claim":"observer-controller-342",
      "observer_pem":pub(self.observer),
      "observer_key_sha256":rawsha(pub(self.observer).encode()),
      "transport_witnesses":self.participants,
      "expected_registration_sequence":38,
      "expected_transport_sequences":[39,40],
      "prior_registration_sha256":"b"*64}
  self.pin=sha(self.plan)
  self.registration=sign(self.observer,{
      "schema":"AETHER-342/signed-registration-v1",
      "observer_id":self.plan["observer_id"],
      "controller_claim":self.plan["observer_controller_claim"],
      "challenge_sha256":sha(f.challenge),
      "prior_registration_sha256":self.plan["prior_registration_sha256"],
      "receipt_head_sha256":sha(g.receipts[-1]),
      "sequence":38,"registration_utc_claim":"2026-11-29T03:00:30Z",
      "nonce_b64":base64.b64encode(b"r"*32).decode()})
  self.transport=[];previous=sha(self.registration)
  for i,(k,w) in enumerate(zip(self.witnesses,self.participants)):
   row=sign(k,{"schema":"AETHER-342/signed-transport-v1",
      "witness_id":w["witness_id"],"controller_claim":w["controller_claim"],
      "challenge_sha256":sha(f.challenge),
      "answer_sha256":sha(f.answers[i]),"registration_sha256":sha(self.registration),
      "previous_receipt_sha256":previous,"sequence":39+i,
      "observed_utc_claim":f"2026-11-29T03:0{i+1}:20Z",
      "nonce_b64":base64.b64encode(bytes([i+20])*32).decode()})
   self.transport.append(row);previous=sha(row)
 def resign_registration(self,**changes):
  body={k:v for k,v in self.registration.items() if k!="signature_b64"}
  body.update(changes);self.registration=sign(self.observer,body)
 def resign_transport(self,i,**changes):
  body={k:v for k,v in self.transport[i].items() if k!="signature_b64"}
  body.update(changes);self.transport[i]=sign(self.witnesses[i],body)
 def check(self):
  f=self.f;g=f.f;h=g.f
  return verify(self.plan,self.pin,f.plan,g.plan,h.plan,h.source,h.capture,
     h.manifest,h.prior,h.checkpoint,g.receipts,h.external,
     f.challenge,f.answers,self.registration,self.transport)
 def test_signed_registration_and_two_receipts(self):
  r=self.check()
  self.assertTrue(r["registered_challenge_claims_match"])
  self.assertTrue(r["two_transport_receipts_match"])
 def test_independence_remains_unverified(self):
  r=self.check()
  self.assertFalse(r["external_registration_independently_authenticated"])
  self.assertFalse(r["physical_act_allowed"])
  self.assertEqual(r["physical_qualification_percent"],0)
 def test_registration_signature_corrupted(self):
  self.registration["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"REGISTRATION_SIGNATURE_INVALID"):self.check()
 def test_transport_signature_corrupted(self):
  self.transport[1]["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"TRANSPORT_1_SIGNATURE_INVALID"):self.check()
 def test_shared_observer_and_custodian_key(self):
  old=self.plan["observer_pem"]
  self.plan["observer_pem"]=self.f.f.participants[0]["public_key_pem"]
  self.plan["observer_key_sha256"]=rawsha(self.plan["observer_pem"].encode())
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"OBSERVER_REUSES_SOURCE_KEY"):self.check()
 def test_observer_controller_reused(self):
  self.plan["observer_controller_claim"]=self.f.f.participants[0]["controller_claim"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"OBSERVER_CONTROLLER_REUSED"):self.check()
 def test_transport_key_reused(self):
  self.participants[1]["public_key_pem"]=self.participants[0]["public_key_pem"]
  self.participants[1]["public_key_sha256"]=self.participants[0]["public_key_sha256"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESS_KEY_REUSED"):self.check()
 def test_transport_controller_reused(self):
  self.participants[1]["controller_claim"]=self.participants[0]["controller_claim"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESS_CONTROLLER_REUSED"):self.check()
 def test_prior_registration_replaced(self):
  self.resign_registration(prior_registration_sha256="a"*64)
  with self.assertRaisesRegex(ValueError,"REGISTRATION_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
 def test_frozen_challenge_tampered(self):
  self.f.challenge["sequence"]=35+1
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source341_challenge_sha256"):self.check()
 def test_frozen_answer_tampered(self):
  self.f.answers[0]["response_sequence"]=99
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source341_answers_sha256"):self.check()
 def test_registration_time_postdates_first_answer(self):
  self.resign_registration(registration_utc_claim="2026-11-29T03:01:30Z")
  with self.assertRaisesRegex(ValueError,"REGISTRATION_TIME_ORDER_CLAIM_INVALID"):self.check()
 def test_receipt_predecessor_fork(self):
  self.resign_transport(1,previous_receipt_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"TRANSPORT_ANCESTRY_OR_REPLAY_CHANGED:1"):self.check()
 def test_response_hash_substituted(self):
  self.resign_transport(0,answer_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"TRANSPORT_ANCESTRY_OR_REPLAY_CHANGED:0"):self.check()
 def test_transport_nonce_replay(self):
  self.resign_transport(1,nonce_b64=self.transport[0]["nonce_b64"])
  with self.assertRaisesRegex(ValueError,"TRANSPORT_NONCE_REUSED_OR_INVALID"):self.check()
 def test_transport_receipt_before_response(self):
  self.resign_transport(1,observed_utc_claim="2026-11-29T03:01:40Z")
  with self.assertRaisesRegex(ValueError,"TRANSPORT_BEFORE_ANSWER_CLAIM"):self.check()
 def test_transport_sequence_rollback(self):
  self.resign_transport(1,sequence=39)
  with self.assertRaisesRegex(ValueError,"TRANSPORT_ANCESTRY_OR_REPLAY_CHANGED:1"):self.check()
 def test_transport_time_expires(self):
  self.resign_transport(1,observed_utc_claim="2026-11-29T03:05:00Z")
  with self.assertRaisesRegex(ValueError,"TRANSPORT_TIME_ORDER_CLAIM_INVALID"):self.check()
if __name__=="__main__":unittest.main()
