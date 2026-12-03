import dataclasses,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from succession import Enroll,Revoke,Ballot,canonical,qualify,ZERO
def h(x):return hashlib.sha256(x.encode()).hexdigest()
ZIP=h("original");PRIOR=h("prior");HEAD=h("head");FORK=h("fork")
class ThreeWitnessSuccession(unittest.TestCase):
 def setUp(self):
  self.keys=[Ed25519PrivateKey.generate() for _ in range(4)]
  self.genesis=[self.enroll(i) for i in range(3)]
  self.ballots=[self.ballot(i) for i in range(3)]
  self.baseline=self.genesis+self.ballots
 def enroll(self,i,generation=1,parent=ZERO,key_index=None,domain=None):
  key=self.keys[i if key_index is None else key_index]
  pub=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
  return Enroll("keeper-"+str(i),domain or "external-"+str(i)+".example",
    generation,"key-"+str(i)+"-"+str(generation),pub,parent)
 def sign(self,e,keyindex):
  return dataclasses.replace(e,signature=self.keys[keyindex].sign(canonical(e.payload())))
 def ballot(self,i,epoch=1,head=HEAD,generation=1,keyindex=None,prior=PRIOR):
  e=Ballot("keeper-"+str(i),generation,"key-"+str(i)+"-"+str(generation),
     15633242795,ZIP,epoch,prior,head,b"")
  return self.sign(e,i if keyindex is None else keyindex)
 def revoke(self,i,reason="retired"):
  return self.sign(Revoke("keeper-"+str(i),1,"key-"+str(i)+"-1",reason,b""),i)
 def rotated(self):
  successor=self.enroll(0,2,self.genesis[0].digest(),key_index=3)
  return [self.revoke(0),successor]
 def check(self,events=None,expected="THREE_WITNESS_SUCCESSION_CUSTODY_UNPROVEN_HOLD",**kwargs):
  o=qualify(self.baseline if events is None else events,
    artifact_id=15633242795,original_sha256=ZIP,**kwargs)
  self.assertEqual(o["classification"],expected)
  self.assertEqual(o["authority"],"HOLD")
  self.assertEqual(o["accepted_witnesses"],0)
  for k in ("independent_custody_verified","external_history_retained",
            "historical_repair_authorized","recovery_authorized"):
   self.assertFalse(o[k])
  return o
 def test_01_baseline(self):self.check()
 def test_02_missing_third(self):
  self.check(self.genesis[:2]+self.ballots[:2],"THREE_WITNESSES_REQUIRED_HOLD")
 def test_03_key_rotation_preserves_ballots(self):
  self.check(self.baseline+self.rotated())
 def test_04_rotated_signer_new_epoch(self):
  r=self.rotated()
  continuation=[self.ballot(0,2,generation=2,keyindex=3),self.ballot(1,2),self.ballot(2,2)]
  self.check(self.baseline+r+continuation)
 def test_05_retired_key_replay(self):
  self.check(self.baseline+self.rotated()+[self.ballot(0)],"RETIRED_KEY_REPLAY_HOLD")
 def test_06_old_key_replay_after_successor(self):
  self.check(self.baseline+self.rotated()+[self.ballot(0,2)],"RETIRED_KEY_REPLAY_HOLD")
 def test_07_successor_without_revocation(self):
  r=self.rotated()
  self.check(self.baseline+[r[1]],"UNAUTHORIZED_SUCCESSION_HOLD")
 def test_08_wrong_parent(self):
  r=self.rotated()
  self.check(self.baseline+[r[0],dataclasses.replace(r[1],parent=FORK)],
    "UNAUTHORIZED_SUCCESSION_HOLD")
 def test_09_changed_domain(self):
  r=self.rotated()
  self.check(self.baseline+[r[0],dataclasses.replace(r[1],domain="else.example")],
    "UNAUTHORIZED_SUCCESSION_HOLD")
 def test_10_cloned_successor_key(self):
  r=self.rotated()
  replacement=dataclasses.replace(r[1],public_key=self.genesis[1].public_key)
  self.check(self.baseline+[r[0],replacement],"CLONED_SIGNING_KEY_HOLD")
 def test_11_cloned_genesis_domain(self):
  bad=dataclasses.replace(self.genesis[2],domain=self.genesis[1].domain)
  self.check(self.genesis[:2]+[bad]+self.ballots,"CLONED_DOMAIN_HOLD")
 def test_12_signed_historical_equivocation(self):
  r=self.check(self.baseline+[self.ballot(0,head=FORK)],
     "HISTORICAL_EQUIVOCATION_PRESERVED_HOLD")
  self.assertEqual(len(r["historical_conflicts"]),1)
 def test_13_conflict_survives_rotation(self):
  fork=self.ballot(0,head=FORK)
  self.check(self.baseline+[fork]+self.rotated(),
     "HISTORICAL_EQUIVOCATION_PRESERVED_HOLD")
 def test_14_three_witness_head_fork(self):
  self.check(self.genesis+[self.ballot(0),self.ballot(1),self.ballot(2,head=FORK)],
     "THREE_WITNESS_HEAD_FORK_HOLD")
 def test_15_asymmetric_epoch(self):
  self.check(self.baseline+[self.ballot(0,2)],"ASYMMETRIC_WITNESS_SUCCESSION_HOLD")
 def test_16_forged_revoke(self):
  self.check(self.baseline+[dataclasses.replace(self.revoke(0),signature=b"bad")],
    "INVALID_SIGNATURE_HOLD")
 def test_17_forged_ballot(self):
  self.check(self.genesis+self.ballots[:2]+[dataclasses.replace(self.ballots[2],signature=b"bad")],
    "INVALID_SIGNATURE_HOLD")
 def test_18_original_zip_fork(self):
  changed=self.sign(dataclasses.replace(self.ballots[2],original_sha256=FORK,signature=b""),2)
  self.check(self.genesis+self.ballots[:2]+[changed],"ORIGINAL_COMMITMENT_FORK_HOLD")
 def test_19_epoch_invalid(self):
  changed=self.ballot(2,epoch=0)
  self.check(self.genesis+self.ballots[:2]+[changed],"INVALID_EPOCH_HEAD_HOLD")
 def test_20_wrong_signing_generation(self):
  wrong=self.sign(dataclasses.replace(self.ballots[0],generation=4,signature=b""),0)
  self.check(self.genesis+[wrong,*self.ballots[1:]],"UNKNOWN_SIGNER_HOLD")
 def test_21_invalid_revocation_reason(self):
  self.check(self.baseline+[self.revoke(0,reason="")],"INVALID_REVOCATION_HOLD")
 def test_22_revocation_replay(self):
  rev=self.revoke(0)
  self.check(self.baseline+[rev,rev],"RETIRED_KEY_REPLAY_HOLD")
 def test_23_unknown_event(self):
  self.check(self.baseline+["garbage"],"INVALID_EVENT_TYPE_HOLD")
 def test_24_capacity(self):
  self.check(max_events=5,expected="INVALID_CAPACITY_HOLD")
 def test_25_invalid_parent_genesis(self):
  bad=dataclasses.replace(self.genesis[0],parent=FORK)
  self.check([bad,*self.genesis[1:],*self.ballots],"ENROLLMENT_ANCESTRY_FORK_HOLD")
 def test_26_no_ballots(self):
  self.check(self.genesis,"NO_BALLOTS_HOLD")
 def test_27_deterministic(self):
  self.assertEqual(self.check(),self.check())
 def test_28_invalid_original(self):
  with self.assertRaises(ValueError):
   qualify(self.baseline,artifact_id=0,original_sha256=ZIP)
if __name__=="__main__":unittest.main()
