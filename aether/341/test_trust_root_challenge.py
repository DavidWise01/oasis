import base64,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"340"))
from test_dual_custody_highwater import DualCustody340
from trust_root_challenge import verify,sha,canon,rawsha
def pem(k):return k.public_key().public_bytes(serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo).decode()
def sign(k,body):
    return {**body,"signature_b64":base64.b64encode(k.sign(canon(body))).decode()}
class TrustRoot341(unittest.TestCase):
 def setUp(self):
  f=DualCustody340();f.setUp();self.f=f
  self.root=Ed25519PrivateKey.generate()
  pub=pem(self.root)
  self.plan={"schema":"AETHER-341/challenge-v1",
   "source340_plan_sha256":sha(f.plan),"source340_receipts_sha256":sha(f.receipts),
   "trust_root_pem":pub,"trust_root_key_sha256":rawsha(pub.encode()),
   "trust_root_controller_claim":"external-root-claim-341",
   "expected_challenge_id":"challenge-341-000001",
   "expected_previous_challenge_sha256":"e"*64,
   "minimum_challenge_sequence":35,"max_window_seconds":300}
  self.pin=sha(self.plan)
  self.challenge=sign(self.root,{"schema":"AETHER-341/signed-challenge-v1",
    "challenge_id":self.plan["expected_challenge_id"],"plan_sha256":self.pin,
    "receipt_head_sha256":sha(f.receipts[-1]),
    "previous_challenge_sha256":self.plan["expected_previous_challenge_sha256"],
    "sequence":35,"controller_claim":self.plan["trust_root_controller_claim"],
    "issued_utc_claim":"2026-11-29T03:00:00Z",
    "expires_utc_claim":"2026-11-29T03:04:00Z",
    "nonce_b64":base64.b64encode(b"c"*32).decode()})
  self.answers=[]
  for i,(participant,key) in enumerate(zip(f.participants,f.keys)):
   self.answers.append(sign(key,{"schema":"AETHER-341/signed-answer-v1",
      "challenge_sha256":sha(self.challenge),
      "custodian_id":participant["custodian_id"],
      "controller_claim":participant["controller_claim"],
      "highwater_head_sha256":sha(f.receipts[-1]),
      "response_sequence":36+i,
      "response_utc_claim":f"2026-11-29T03:0{i+1}:00Z",
      "nonce_b64":base64.b64encode(bytes([i+10])*32).decode()}))
 def check(self):
  f=self.f;g=f.f
  return verify(self.plan,self.pin,f.plan,g.plan,g.source,g.capture,
    g.manifest,g.prior,g.checkpoint,f.receipts,g.external,self.challenge,self.answers)
 def resign_challenge(self,**changes):
  body={k:v for k,v in self.challenge.items() if k!="signature_b64"}
  body.update(changes);self.challenge=sign(self.root,body)
 def resign_answer(self,i,**changes):
  body={k:v for k,v in self.answers[i].items() if k!="signature_b64"}
  body.update(changes);self.answers[i]=sign(self.f.keys[i],body)
 def test_two_answers_valid(self):
  self.assertTrue(self.check()["custodian_challenge_responses_matched"])
 def test_hold_governance(self):
  out=self.check()
  self.assertEqual(out["operational_authority"],"HOLD")
  self.assertFalse(out["custodians_independently_controlled"])
  self.assertFalse(out["physical_act_allowed"])
 def test_bad_root_signature(self):
  self.challenge["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"TRUST_ROOT_SIGNATURE_INVALID"):self.check()
 def test_wrong_answer_signature(self):
  self.answers[1]["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"CUSTODIAN_1_SIGNATURE_INVALID"):self.check()
 def test_root_key_equals_custodian_key(self):
  pub=pem(self.f.keys[0]);self.plan["trust_root_pem"]=pub
  self.plan["trust_root_key_sha256"]=rawsha(pub.encode());self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"TRUST_ROOT_REUSES_CUSTODIAN_KEY"):self.check()
 def test_root_controller_overlap(self):
  self.plan["trust_root_controller_claim"]=self.f.participants[0]["controller_claim"]
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"TRUST_ROOT_CONTROLLER_REUSED"):self.check()
 def test_challenge_prior_hash_substituted(self):
  self.resign_challenge(previous_challenge_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"CHALLENGE_BINDING_OR_REPLAY_CHANGED"):self.check()
 def test_challenge_highwater_substituted(self):
  self.resign_challenge(receipt_head_sha256="0"*64)
  with self.assertRaisesRegex(ValueError,"CHALLENGE_BINDING_OR_REPLAY_CHANGED"):self.check()
 def test_challenge_sequence_rollback(self):
  self.resign_challenge(sequence=34)
  with self.assertRaisesRegex(ValueError,"CHALLENGE_BINDING_OR_REPLAY_CHANGED"):self.check()
 def test_challenge_window_excessive(self):
  self.resign_challenge(expires_utc_claim="2026-11-29T03:20:00Z")
  with self.assertRaisesRegex(ValueError,"CHALLENGE_TIME_CLAIM_INVALID"):self.check()
 def test_answer_replay_other_challenge(self):
  self.resign_answer(0,challenge_sha256="0"*64)
  with self.assertRaisesRegex(ValueError,"CUSTODIAN_ANSWER_BINDING_CHANGED:0"):self.check()
 def test_answer_identity_substitution(self):
  self.resign_answer(1,custodian_id=self.f.participants[0]["custodian_id"])
  with self.assertRaisesRegex(ValueError,"CUSTODIAN_ANSWER_BINDING_CHANGED:1"):self.check()
 def test_answer_nonce_replay(self):
  self.resign_answer(1,nonce_b64=self.answers[0]["nonce_b64"])
  with self.assertRaisesRegex(ValueError,"CUSTODIAN_NONCE_REPLAY_OR_INVALID"):self.check()
 def test_answer_expired(self):
  self.resign_answer(1,response_utc_claim="2026-11-29T03:05:00Z")
  with self.assertRaisesRegex(ValueError,"ANSWER_TIME_CLAIM_OUTSIDE_WINDOW"):self.check()
 def test_answer_order_backwards(self):
  self.resign_answer(1,response_utc_claim="2026-11-29T03:00:30Z")
  with self.assertRaisesRegex(ValueError,"ANSWER_TIME_ORDER_CHANGED"):self.check()
 def test_reused_response_sequence(self):
  self.resign_answer(1,response_sequence=36)
  with self.assertRaisesRegex(ValueError,"CUSTODIAN_ANSWER_BINDING_CHANGED:1"):self.check()
 def test_tampered_frozen_receipt(self):
  self.f.receipts[1]["sequence"]=35
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source340_receipts_sha256"):self.check()
if __name__=="__main__":unittest.main()
