import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"521"))
import test_phase521 as prior
from highwater import Custodian,HighWaterProof,HighWaterLedger,source_state,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def worker(reg,proofs,copies,head,q):
 q.put(reg.append(proofs,copies,expected_head=head)["classification"])
class HighWaterTests(unittest.TestCase):
 def setUp(self):
  f=prior.Phase521Tests("test_01_empty")
  f.setUp();self.addCleanup(f.doCleanups);self.f=f
  f.append();self.source=f.path.read_bytes()
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"highwater.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.custodians=[]
  for i,k in enumerate(self.keys):
   c=Custodian("simulated-custodian-"+str(i),"claimed-domain-"+str(i),
    k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.custodians.append(dataclasses.replace(c,enrollment_sha256=c.enrollment()))
  self.reg=self.open()
 def open(self):
  return HighWaterLedger(self.path,self.custodians,self.f.keepers,
   claimed_original_zip_sha256=self.f.reg.original_pin,frozen_sha256=self.f.reg.frozen)
 def proof(self,i=0,epoch=1,source=None,**changes):
  if source is None:source=self.source
  sha,n,tip,forks=source_state(source,self.f.keepers,self.reg.original,self.reg.frozen)
  c=HighWaterProof(self.custodians[i].identity,
   "https://claimed-"+str(i)+".example/remote", 
   "challenge-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
   self.reg.inspect()["head"],sha,n,tip,forks,h(b"claimed-remote-anchor"),
   self.reg.original,self.reg.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,copies=None):
  if copies is None:copies=[self.source,self.source]
  return [self.proof(i,epoch,copies[i]) for i in range(2)]
 def append(self,proofs=None,copies=None,epoch=1):
  if copies is None:copies=[self.source,self.source]
  if proofs is None:proofs=self.pair(epoch,copies)
  return self.reg.append(proofs,copies,expected_head=self.reg.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["independently_acquired_highwater_proofs"],0)
  self.assertFalse(r["separate_custodian_administration_verified"])
  self.assertFalse(r["externally_retained_history_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def grow(self):
  self.f.append(epoch=2)
  self.source=self.f.path.read_bytes()
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_HIGHWATER_REPLAY_HOLD")
 def test_02_signed_mirror(self):
  r=self.check(self.append(),"SIGNED_HIGHWATER_MIRROR_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["consumed_challenges"],1)
 def test_03_restart(self):
  x=self.append()
  self.check(self.open().inspect(expected_head=x["head"]),"LOCAL_HIGHWATER_REPLAY_HOLD")
 def test_04_fresh_second_epoch(self):
  self.append()
  self.assertEqual(self.check(self.append(epoch=2),
   "SIGNED_HIGHWATER_MIRROR_CUSTODY_UNPROVEN_HOLD")["consumed_challenges"],2)
 def test_05_replayed_epoch(self):
  self.append();self.check(self.append(),"ALIASED_OR_CONSUMED_HIGHWATER_CHALLENGE_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2)
  self.check(self.append(epoch=1),"ALIASED_OR_CONSUMED_HIGHWATER_CHALLENGE_HOLD")
 def test_07_consumed_nonce_new_epoch(self):
  self.append();p=self.pair(2)
  p[0]=self.proof(0,2,nonce=self.proof(0).nonce)
  self.check(self.append(p),"ALIASED_OR_CONSUMED_HIGHWATER_CHALLENGE_HOLD")
 def test_08_replay_across_restart(self):
  self.append();self.reg=self.open()
  self.check(self.append(),"ALIASED_OR_CONSUMED_HIGHWATER_CHALLENGE_HOLD")
 def test_09_duplicate_custodian(self):
  self.check(self.append([self.proof(),self.proof()]),"TWO_DISTINCT_CUSTODIANS_REQUIRED_HOLD")
 def test_10_duplicate_endpoint(self):
  p=self.pair();p[1]=self.proof(1,endpoint_claim=p[0].endpoint_claim)
  self.check(self.append(p),"ALIASED_OR_CONSUMED_HIGHWATER_CHALLENGE_HOLD")
 def test_11_bad_signature(self):
  p=self.pair();p[0]=dataclasses.replace(p[0],signature=b"invalid")
  self.check(self.append(p),"TWO_SIGNED_HIGHWATER_PROOFS_REQUIRED_HOLD")
 def test_12_frozen_commitment_substitution(self):
  p=self.pair();p[0]=self.proof(0,frozen_sha256=h(b"wrong"))
  self.check(self.append(p),"TWO_SIGNED_HIGHWATER_PROOFS_REQUIRED_HOLD")
 def test_13_original_archive_claim_substitution(self):
  p=self.pair();p[0]=self.proof(0,claimed_original_zip_sha256=h(b"wrong"))
  self.check(self.append(p),"TWO_SIGNED_HIGHWATER_PROOFS_REQUIRED_HOLD")
 def test_14_signed_parent_fork(self):
  p=self.pair();p[0]=self.proof(0,previous_522_sha256=h(b"wrong"))
  self.check(self.append(p),"SIGNED_HIGHWATER_PARENT_FORK_HOLD")
 def test_15_stale_caller_head(self):
  self.append()
  self.check(self.reg.append(self.pair(2),[self.source]*2,expected_head=ZERO),
    "EXPECTED_HIGHWATER_HEAD_FORK_HOLD")
 def test_16_missing_expected_head(self):
  self.check(self.reg.append(self.pair(),[self.source]*2,expected_head=None),
    "EXPECTED_HIGHWATER_HEAD_REQUIRED_HOLD")
 def test_17_wrong_source_digest(self):
  p=self.pair();p[0]=self.proof(0,source_521_sha256=h(b"fake"))
  self.check(self.append(p),"SIGNED_HIGHWATER_SOURCE_FORK_HOLD")
 def test_18_wrong_source_count(self):
  p=self.pair();p[0]=self.proof(0,source_521_count=3)
  self.check(self.append(p),"SIGNED_HIGHWATER_SOURCE_FORK_HOLD")
 def test_19_wrong_source_tip(self):
  p=self.pair();p[0]=self.proof(0,source_521_tip=h(b"fake"))
  self.check(self.append(p),"SIGNED_HIGHWATER_SOURCE_FORK_HOLD")
 def test_20_wrong_source_disputes(self):
  p=self.pair();p[0]=self.proof(0,source_521_disputes=8)
  self.check(self.append(p),"SIGNED_HIGHWATER_SOURCE_FORK_HOLD")
 def test_21_conflicting_remote_claims_retained(self):
  p=self.pair();p[0]=self.proof(0,externally_claimed_tip=h(b"conflict"))
  r=self.check(self.append(p),"RETAINED_HIGHWATER_DISPUTE_HOLD")
  self.assertEqual(r["retained_disputes"],1)
 def test_22_conflict_survives_restart(self):
  p=self.pair();p[0]=self.proof(0,externally_claimed_tip=h(b"conflict"))
  self.append(p)
  self.check(self.open().inspect(),"RETAINED_HIGHWATER_DISPUTE_HOLD")
 def test_23_conflict_survives_later_mirror(self):
  p=self.pair();p[0]=self.proof(0,externally_claimed_tip=h(b"conflict"))
  self.append(p);self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_HIGHWATER_DISPUTE_HOLD")
 def test_24_growing_source(self):
  self.append();self.grow()
  self.check(self.append(epoch=2),"SIGNED_HIGHWATER_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_25_old_source_rollback(self):
  old=self.source;self.grow();self.append()
  self.check(self.append(self.pair(2,[old,old]),[old,old]),"SOURCE_POPULATION_ROLLBACK_HOLD")
 def test_26_corrupted_source(self):
  self.check(self.append(self.pair(),[self.source,b"bad\n"]),"INVALID_SIGNED_521_HISTORY_HOLD")
 def test_27_truncated_source(self):
  self.check(self.append(self.pair(),[self.source,self.source[:-1]]),"INVALID_SIGNED_521_HISTORY_HOLD")
 def test_28_missing_source_copy(self):
  self.check(self.reg.append(self.pair(),[self.source],expected_head=ZERO),
   "TWO_EXACT_521_SOURCE_COPIES_REQUIRED_HOLD")
 def test_29_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_HIGHWATER_JOURNAL_HOLD")
 def test_30_corrupted_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_HIGHWATER_JOURNAL_HOLD")
 def test_31_tampered_digest(self):
  self.append();row=json.loads(self.path.read_text());row["digest"]=h(b"tampered")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"HIGHWATER_DIGEST_FORK_HOLD")
 def test_32_no_historical_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.reg.append(self.pair(),[self.source]*2,expected_head=ZERO),
    "CORRUPTED_HIGHWATER_JOURNAL_HOLD")
  self.assertEqual(before,self.path.read_bytes())
 def test_33_unavailable_storage(self):
  x=HighWaterLedger(self.path.parent/"missing"/"journal",self.custodians,self.f.keepers,
     claimed_original_zip_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(x.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_34_cloned_new_custodian_key(self):
  c=dataclasses.replace(self.custodians[1],public_key=self.custodians[0].public_key,enrollment_sha256="")
  c=dataclasses.replace(c,enrollment_sha256=c.enrollment())
  with self.assertRaises(ValueError):
   HighWaterLedger(self.path,[self.custodians[0],c],self.f.keepers,
    claimed_original_zip_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_35_reenrolled_prior_keeper_identity(self):
  c=dataclasses.replace(self.custodians[0],identity=self.f.keepers[0].identity,enrollment_sha256="")
  c=dataclasses.replace(c,enrollment_sha256=c.enrollment())
  with self.assertRaises(ValueError):
   HighWaterLedger(self.path,[c,self.custodians[1]],self.f.keepers,
    claimed_original_zip_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_36_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_37_two_process_single_use_race(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  p=self.pair();copies=[self.source,self.source];head=self.reg.inspect()["head"]
  a=ctx.Process(target=worker,args=(self.reg,p,copies,head,q))
  b=ctx.Process(target=worker,args=(self.reg,p,copies,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
    {"SIGNED_HIGHWATER_MIRROR_CUSTODY_UNPROVEN_HOLD","EXPECTED_HIGHWATER_HEAD_FORK_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
