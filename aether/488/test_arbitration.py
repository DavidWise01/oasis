import dataclasses,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from arbitration import Pin,Ballot,canonical,qualify
def h(x):return hashlib.sha256(x.encode()).hexdigest()
ZIP=h("original");PARENT=h("parent");HEAD=h("head")
class ArbitrationTests(unittest.TestCase):
 def setUp(self):
  self.keys=[Ed25519PrivateKey.generate() for _ in range(3)]
  self.pins=[];self.ch={}
  for i,k in enumerate(self.keys):
   name="witness-"+str(i)
   p=Pin(name,"keeper-"+str(i)+".example","key-"+str(i),
    k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.pins.append(dataclasses.replace(p,enrollment_sha256=p.commitment()))
   self.ch[name]=("session-"+str(i)+"-12345678","nonce-"+str(i)+"-abcdefghijklmnop")
  self.ballots=[self.make(i) for i in range(3)]
 def make(self,i,**kw):
  p=self.pins[i];session,nonce=self.ch[p.witness]
  b=Ballot(p.witness,p.domain,p.key_id,15633242795,ZIP,7,PARENT,HEAD,session,nonce,b"")
  b=dataclasses.replace(b,**kw)
  return dataclasses.replace(b,signature=self.keys[i].sign(canonical(b.payload())))
 def check(self,ballots=None,code="THREE_SIGNED_BALLOTS_CUSTODY_UNPROVEN_HOLD",pins=None,challenges=None,**kw):
  r=qualify(self.pins if pins is None else pins,
    self.ballots if ballots is None else ballots,
    self.ch if challenges is None else challenges,
    artifact_id=15633242795,original_sha256=ZIP,epoch=7,**kw)
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD");self.assertEqual(r["accepted_witnesses"],0)
  for field in ("actual_remote_readback","separately_controlled_keys_verified",
   "independently_retained_head_verified","historical_repair_authorized","recovery_authorized"):
   self.assertFalse(r[field])
  return r
 def test_01_consensus(self):self.check()
 def test_02_absent_third_pin(self):self.check(pins=self.pins[:2],code="THREE_ENROLLMENTS_REQUIRED_HOLD")
 def test_03_absent_third_ballot(self):self.check(ballots=self.ballots[:2],code="THREE_BALLOTS_REQUIRED_HOLD")
 def test_04_cloned_signing_key(self):
  p=dataclasses.replace(self.pins[2],key=self.pins[0].key,enrollment_sha256="")
  p=dataclasses.replace(p,enrollment_sha256=p.commitment())
  self.check(pins=[*self.pins[:2],p],code="CLONED_IDENTITY_OR_KEY_HOLD")
 def test_05_reused_domain(self):
  p=dataclasses.replace(self.pins[2],domain=self.pins[0].domain,enrollment_sha256="")
  p=dataclasses.replace(p,enrollment_sha256=p.commitment())
  self.check(pins=[*self.pins[:2],p],code="CLONED_IDENTITY_OR_KEY_HOLD")
 def test_06_reused_witness_id(self):
  p=dataclasses.replace(self.pins[2],witness=self.pins[0].witness,enrollment_sha256="")
  p=dataclasses.replace(p,enrollment_sha256=p.commitment())
  self.check(pins=[*self.pins[:2],p],code="CLONED_IDENTITY_OR_KEY_HOLD")
 def test_07_unpinned_enrollment(self):
  p=dataclasses.replace(self.pins[0],enrollment_sha256=h("wrong"))
  self.check(pins=[p,*self.pins[1:]],code="ENROLLMENT_PIN_INVALID_HOLD")
 def test_08_same_provider(self):
  p=dataclasses.replace(self.pins[0],domain="github.com",enrollment_sha256="")
  p=dataclasses.replace(p,enrollment_sha256=p.commitment())
  self.check(pins=[p,*self.pins[1:]],code="ENROLLMENT_PIN_INVALID_HOLD")
 def test_09_missing_challenge(self):
  c=dict(self.ch);c.pop("witness-2")
  self.check(challenges=c,code="THREE_CHALLENGES_REQUIRED_HOLD")
 def test_10_reused_challenge_nonce(self):
  c=dict(self.ch);c["witness-2"]=(c["witness-2"][0],c["witness-0"][1])
  self.check(challenges=c,code="REPLAYED_OR_MALFORMED_CHALLENGE_HOLD")
 def test_11_wrong_nonce(self):
  self.check(ballots=[*self.ballots[:2],self.make(2,nonce="wrongnonce-0123456789")],code="CHALLENGE_REPLAY_HOLD")
 def test_12_wrong_session(self):
  self.check(ballots=[*self.ballots[:2],self.make(2,session_id="unrequested")],code="CHALLENGE_REPLAY_HOLD")
 def test_13_signature_forgery(self):
  self.check(ballots=[self.ballots[0],self.ballots[1],dataclasses.replace(self.ballots[2],signature=b"bad")],code="SIGNATURE_INVALID_HOLD")
 def test_14_original_fork(self):
  self.check(ballots=[*self.ballots[:2],self.make(2,original_sha256=h("forged"))],code="ORIGINAL_ARTIFACT_FORK_HOLD")
 def test_15_artifact_swap(self):
  self.check(ballots=[*self.ballots[:2],self.make(2,artifact_id=99)],code="ORIGINAL_ARTIFACT_FORK_HOLD")
 def test_16_third_head_fork(self):
  self.check(ballots=[*self.ballots[:2],self.make(2,epoch_head=h("different"))],code="THREE_WITNESS_EPOCH_FORK_HOLD")
 def test_17_predecessor_fork(self):
  self.check(ballots=[*self.ballots[:2],self.make(2,previous_head=h("other"))],code="THREE_WITNESS_EPOCH_FORK_HOLD")
 def test_18_held_previous_head_fork(self):
  self.check(expected_previous=h("wrong"),code="PREVIOUS_FROZEN_HEAD_FORK_HOLD")
 def test_19_matching_held_head(self):
  self.check(expected_previous=PARENT)
 def test_20_epoch_rollback(self):
  self.check(ballots=[*self.ballots[:2],self.make(2,epoch=6)],code="EPOCH_OR_HEAD_INVALID_HOLD")
 def test_21_signed_equivocation(self):
  r=self.check(ballots=[*self.ballots,self.make(0,epoch_head=h("conflict"))],code="SIGNED_WITNESS_EQUIVOCATION_HOLD")
  self.assertEqual(r["conflicts"][0]["kind"],"SIGNED_WITNESS_EQUIVOCATION")
 def test_22_duplicate_ballot(self):
  self.check(ballots=[*self.ballots,self.ballots[0]],code="DUPLICATE_WITNESS_BALLOT_HOLD")
 def test_23_invalid_ballot(self):
  self.check(ballots=[*self.ballots[:2],"not a ballot"],code="INVALID_BALLOT_HOLD")
 def test_24_capacity(self):
  self.check(maximum=2,code="BALLOT_CAPACITY_OR_TYPE_HOLD")
 def test_25_unrecognized_witness(self):
  self.check(ballots=[*self.ballots[:2],self.make(2,witness="fake")],code="WITNESS_SUBSTITUTION_HOLD")
 def test_26_bad_epoch_head(self):
  self.check(ballots=[*self.ballots[:2],self.make(2,epoch_head="bad")],code="EPOCH_OR_HEAD_INVALID_HOLD")
 def test_27_invalid_original_input(self):
  with self.assertRaises(ValueError):
   qualify(self.pins,self.ballots,self.ch,artifact_id=0,original_sha256=ZIP,epoch=7)
 def test_28_deterministic(self):self.assertEqual(self.check(),self.check())
if __name__=="__main__":unittest.main()
