import dataclasses,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from finality import Frozen,freeze,verify
from succession import Enroll,Revoke,Ballot,canonical,ZERO
def h(x):return hashlib.sha256(x.encode()).hexdigest()
ZIP=h("synthetic-zip");PRIOR=h("prior-head");HEAD=h("head");FORK=h("fork")
class FrozenRevocations(unittest.TestCase):
 def setUp(self):
  self.keys=[Ed25519PrivateKey.generate() for _ in range(4)]
  self.enrolls=[self.enroll(i) for i in range(3)]
  self.ballots=[self.ballot(i) for i in range(3)]
  self.baseline=self.enrolls+self.ballots
  self.frozen=self.anchor(self.baseline)
 def enroll(self,i,gen=1,parent=ZERO,key_index=None,domain=None):
  key=self.keys[i if key_index is None else key_index]
  return Enroll("keeper-"+str(i),domain or "domain-"+str(i)+".example",
      gen,"key-"+str(i)+"-"+str(gen),
      key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),parent)
 def signed(self,e,key_index):
  return dataclasses.replace(e,signature=self.keys[key_index].sign(canonical(e.payload())))
 def ballot(self,i,epoch=1,head=HEAD,gen=1,key_index=None,prior=PRIOR):
  e=Ballot("keeper-"+str(i),gen,"key-"+str(i)+"-"+str(gen),
    15633242795,ZIP,epoch,prior,head,b"")
  return self.signed(e,i if key_index is None else key_index)
 def revoke(self,i):
  return self.signed(Revoke("keeper-"+str(i),1,"key-"+str(i)+"-1","retired",b""),i)
 def anchor(self,events):
  return freeze(events,artifact_id=15633242795,original_sha256=ZIP)
 def evaluate(self,events=None,frozen=None,code="FROZEN_REVOCATION_PARITY_CUSTODY_UNPROVEN_HOLD",**kw):
  r=verify(self.baseline if events is None else events,
      self.frozen if frozen is None else frozen,
      artifact_id=15633242795,original_sha256=ZIP,**kw)
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["accepted_witnesses"],0)
  for name in ("independent_anchor_readback","independent_custodian_verified",
               "recovery_authorized","historical_repair_authorized"):
   self.assertFalse(r[name])
  return r
 def test_01_frozen_parity(self):self.evaluate()
 def test_02_recovery_refused(self):
  self.evaluate(recovery_requested=True,code="UNAUTHORIZED_INDEPENDENT_RECOVERY_HOLD")
 def test_03_missing_anchor(self):
  self.evaluate(frozen="missing",code="FROZEN_REVOCATION_ANCHOR_MISSING_HOLD")
 def test_04_malformed_anchor(self):
  self.evaluate(frozen=dataclasses.replace(self.frozen,prefix_sha256="bad"),
    code="MALFORMED_FROZEN_REVOCATION_ANCHOR_HOLD")
 def test_05_truncated_frozen_history(self):
  self.evaluate(events=self.baseline[:-1],code="FROZEN_HISTORY_TRUNCATION_HOLD")
 def test_06_deleted_ballot_replaced(self):
  x=self.baseline[:-1]+[self.ballots[1]]
  self.evaluate(events=x,code="FROZEN_REVOCATION_OR_BALLOT_FORK_HOLD")
 def test_07_reordered_history(self):
  x=[self.enrolls[1],self.enrolls[0],self.enrolls[2],*self.ballots]
  self.evaluate(events=x,code="FROZEN_REVOCATION_OR_BALLOT_FORK_HOLD")
 def test_08_substituted_original_claim(self):
  x=self.baseline[:-1]+[dataclasses.replace(self.ballots[2],original_sha256=FORK)]
  self.evaluate(events=x,code="FROZEN_REVOCATION_OR_BALLOT_FORK_HOLD")
 def test_09_corrupt_frozen_revocations(self):
  self.evaluate(frozen=dataclasses.replace(self.frozen,revocation_sha256=FORK),
    code="FROZEN_REVOCATION_OR_BALLOT_FORK_HOLD")
 def test_10_corrupt_frozen_ballots(self):
  self.evaluate(frozen=dataclasses.replace(self.frozen,ballot_sha256=FORK),
    code="FROZEN_REVOCATION_OR_BALLOT_FORK_HOLD")
 def test_11_asserted_external_head_match_still_hold(self):
  self.evaluate(claimed_external_head=self.frozen.prefix_sha256)
 def test_12_asserted_external_head_fork(self):
  self.evaluate(claimed_external_head=FORK,
    code="CALLER_ASSERTED_EXTERNAL_ANCHOR_FORK_HOLD")
 def test_13_retirement_after_freeze(self):
  self.evaluate(events=self.baseline+[self.revoke(0)])
 def test_14_valid_signed_successor(self):
  successor=self.enroll(0,2,self.enrolls[0].digest(),key_index=3)
  self.evaluate(events=self.baseline+[self.revoke(0),successor])
 def test_15_reuse_retired_key_refused(self):
  successor=self.enroll(0,2,self.enrolls[0].digest(),key_index=3)
  x=self.baseline+[self.revoke(0),successor,self.ballot(0)]
  self.evaluate(events=x,code="POST_FREEZE_REVOCATION_OR_SUCCESSION_FORK_HOLD")
 def test_16_replaced_succession_parent(self):
  successor=self.enroll(0,2,FORK,key_index=3)
  self.evaluate(events=self.baseline+[self.revoke(0),successor],
    code="POST_FREEZE_REVOCATION_OR_SUCCESSION_FORK_HOLD")
 def test_17_unauthorized_succession(self):
  successor=self.enroll(0,2,self.enrolls[0].digest(),key_index=3)
  self.evaluate(events=self.baseline+[successor],
    code="POST_FREEZE_REVOCATION_OR_SUCCESSION_FORK_HOLD")
 def test_18_forged_retirement(self):
  self.evaluate(events=self.baseline+[dataclasses.replace(self.revoke(0),signature=b"bad")],
    code="POST_FREEZE_REVOCATION_OR_SUCCESSION_FORK_HOLD")
 def test_19_conflict_retained_after_freeze(self):
  x=self.baseline+[self.ballot(0,head=FORK)]
  out=self.evaluate(events=x,code="PRESERVED_HISTORICAL_EQUIVOCATION_HOLD")
  self.assertEqual(out["historical_conflicts_retained"],1)
 def test_20_conflict_retained_after_rotation(self):
  successor=self.enroll(0,2,self.enrolls[0].digest(),key_index=3)
  x=self.baseline+[self.ballot(0,head=FORK),self.revoke(0),successor]
  self.evaluate(events=x,code="PRESERVED_HISTORICAL_EQUIVOCATION_HOLD")
 def test_21_third_witness_fork_after_freeze(self):
  continuation=[self.ballot(0,2),self.ballot(1,2),self.ballot(2,2,head=FORK)]
  self.evaluate(events=self.baseline+continuation,code="POST_FREEZE_THREE_WITNESS_FORK_HOLD")
 def test_22_asymmetric_successor_epoch(self):
  self.evaluate(events=self.baseline+[self.ballot(0,2)],
    code="POST_FREEZE_THREE_WITNESS_FORK_HOLD")
 def test_23_repeated_history_deterministic(self):
  self.assertEqual(self.evaluate(),self.evaluate())
 def test_24_empty_freeze_refused(self):
  with self.assertRaises(ValueError):self.anchor([])
 def test_25_invalid_source_freeze_refused(self):
  with self.assertRaises(ValueError):self.anchor([self.enrolls[0]])
 def test_26_bounded_capacity(self):
  self.evaluate(maximum=1,code="EVENT_CAPACITY_OR_TYPE_HOLD")
 def test_27_malformed_tail(self):
  self.evaluate(events=self.baseline+["bad"],
    code="POST_FREEZE_REVOCATION_OR_SUCCESSION_FORK_HOLD")
 def test_28_explicit_recovery_remains_refused_even_after_retirement(self):
  self.evaluate(events=self.baseline+[self.revoke(0)],recovery_requested=True,
    code="UNAUTHORIZED_INDEPENDENT_RECOVERY_HOLD")
if __name__=="__main__":unittest.main()
