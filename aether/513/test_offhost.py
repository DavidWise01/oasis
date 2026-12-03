import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"512"))
import test_readback as predecessor
from offhost import Keeper,Checkpoint,ExternalCheckpoint,canonical,digest,scan512,ZERO

def h(x):return hashlib.sha256(x.encode()).hexdigest()
class OffhostTests(unittest.TestCase):
 def setUp(self):
  f=predecessor.ReadbackTests("test_01_empty")
  f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append()
  self.source=f.path.read_bytes()
  self.keep=[]
  for k in f.keepers:
   x=Keeper(k.identity,k.domain,k.public_key,"")
   self.keep.append(dataclasses.replace(x,enrollment_sha256=x.enrollment()))
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"offhost.jsonl"
  self.r=self.open()
 def open(self):
  return ExternalCheckpoint(self.path,self.keep,
   original_sha256=self.f.r.original,frozen_sha256=self.f.r.frozen)
 def claim(self,i=0,epoch=1,source=None,**changes):
  if source is None:source=self.source
  count,tip,forks,epochs,nonces,revoked,*_=scan512(source,self.keep,
     self.r.original,self.r.frozen)
  c=Checkpoint(self.keep[i].identity,"keeper-"+str(i)+".external.example",
   "epoch-"+str(i)+"-"+str(epoch)+"-abcdefghijkl",
   "challenge-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
   hashlib.sha256(source).hexdigest(),len(source),count,tip,
   tuple(sorted(revoked)),self.r.original,self.r.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.f.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,copies=None):
  if copies is None:copies=[self.source,self.source]
  return [self.claim(i,epoch,copies[i]) for i in range(2)]
 def submit(self,claims=None,copies=None,epoch=1):
  if copies is None:copies=[self.source,self.source]
  if claims is None:claims=self.pair(epoch,copies)
  return self.r.submit(claims,copies,expected_head=self.r.inspect()["journal_tip"])
 def check(self,x,classification):
  self.assertEqual(x["classification"],classification)
  self.assertEqual(x["authority"],"HOLD")
  self.assertEqual(x["independently_acquired_offhost_receipts"],0)
  self.assertFalse(x["independent_custody_verified"])
  self.assertFalse(x["original_444_zip_observed"])
  self.assertEqual(x["accepted_witnesses"],0)
  self.assertFalse(x["recovery_authorized"])
  self.assertFalse(x["historical_repair_authorized"])
  self.assertEqual(len(x["unresolved_evidence_gaps"]),5)
  return x
 def test_01_empty(self):self.check(self.r.inspect(),"LOCAL_CHECKPOINT_REPLAY_HOLD")
 def test_02_signed_parity_without_custody(self):
  r=self.check(self.submit(),"SIGNED_OFFHOST_CLAIM_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["records"],1)
 def test_03_restart(self):
  r=self.submit()
  self.check(self.open().inspect(expected_head=r["journal_tip"]),"LOCAL_CHECKPOINT_REPLAY_HOLD")
 def test_04_two_distinct_challenges(self):
  self.submit()
  r=self.check(self.submit(epoch=2),"SIGNED_OFFHOST_CLAIM_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["records"],2)
 def test_05_replayed_challenge(self):
  self.submit();self.check(self.submit(),"ALIASED_OR_CONSUMED_KEEPER_CHALLENGE_HOLD")
 def test_06_replayed_nonce_new_epoch(self):
  self.submit()
  c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim().nonce)
  self.check(self.submit(c),"ALIASED_OR_CONSUMED_KEEPER_CHALLENGE_HOLD")
 def test_07_replayed_after_restart(self):
  self.submit();self.r=self.open()
  self.check(self.submit(),"ALIASED_OR_CONSUMED_KEEPER_CHALLENGE_HOLD")
 def test_08_duplicate_keeper_signature(self):
  self.check(self.submit([self.claim(),self.claim()]),"TWO_KEEPER_IDENTITIES_REQUIRED_HOLD")
 def test_09_same_endpoint_alias(self):
  c=self.pair();c[1]=self.claim(1,endpoint_label=c[0].endpoint_label)
  self.check(self.submit(c),"ALIASED_OR_CONSUMED_KEEPER_CHALLENGE_HOLD")
 def test_10_forged_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"forged")
  self.check(self.submit(c),"TWO_SIGNED_OFFHOST_CLAIMS_REQUIRED_HOLD")
 def test_11_original_zip_substituted(self):
  c=self.pair();c[0]=self.claim(original_sha256=h("substitute"))
  self.check(self.submit(c),"TWO_SIGNED_OFFHOST_CLAIMS_REQUIRED_HOLD")
 def test_12_frozen_head_substituted(self):
  c=self.pair();c[0]=self.claim(frozen_sha256=h("substitute"))
  self.check(self.submit(c),"TWO_SIGNED_OFFHOST_CLAIMS_REQUIRED_HOLD")
 def test_13_signed_wrong_source_hash(self):
  c=self.pair();c[0]=self.claim(readback_sha256=h("wrong"))
  self.check(self.submit(c),"SIGNED_OFFHOST_SOURCE_MISMATCH_HOLD")
 def test_14_signed_wrong_source_length(self):
  c=self.pair();c[0]=self.claim(readback_length=5)
  self.check(self.submit(c),"SIGNED_OFFHOST_SOURCE_MISMATCH_HOLD")
 def test_15_signed_wrong_history_tip(self):
  c=self.pair();c[0]=self.claim(readback_head=h("wrong"))
  self.check(self.submit(c),"SIGNED_OFFHOST_SOURCE_MISMATCH_HOLD")
 def test_16_invented_revocation(self):
  c=self.pair();c[0]=self.claim(inherited_revocations=("imaginary-keeper",))
  self.check(self.submit(c),"SIGNED_OFFHOST_SOURCE_MISMATCH_HOLD")
 def test_17_missing_second_source(self):
  self.check(self.r.submit(self.pair(),[self.source],expected_head=ZERO),
   "TWO_EXACT_READBACK_COPIES_REQUIRED_HOLD")
 def test_18_corrupt_source(self):
  self.check(self.submit(claims=self.pair(),copies=[self.source,b"garbage\n"]),
    "INVALID_SIGNED_READBACK_SOURCE_HOLD")
 def test_19_truncated_source(self):
  self.check(self.submit(claims=self.pair(),copies=[self.source,self.source[:-1]]),
    "INVALID_SIGNED_READBACK_SOURCE_HOLD")
 def test_20_two_valid_divergent_source_claims(self):
  old=self.source
  self.f.append(n=2);self.source=self.f.path.read_bytes()
  copies=[old,self.source]
  r=self.check(self.submit(copies=copies),"RETAINED_SIGNED_CHECKPOINT_FORK_HOLD")
  self.assertEqual(r["retained_forks"],1)
 def test_21_retained_fork_after_restart(self):
  old=self.source
  self.f.append(n=2);self.source=self.f.path.read_bytes()
  self.submit(copies=[old,self.source])
  self.check(self.open().inspect(),"RETAINED_SIGNED_CHECKPOINT_FORK_HOLD")
 def test_22_retained_fork_after_parity(self):
  old=self.source
  self.f.append(n=2);self.source=self.f.path.read_bytes()
  self.submit(copies=[old,self.source])
  self.submit(epoch=2)
  self.check(self.open().inspect(),"RETAINED_SIGNED_CHECKPOINT_FORK_HOLD")
 def test_23_growing_source_lineage(self):
  self.submit()
  self.f.append(n=2);self.source=self.f.path.read_bytes()
  self.check(self.submit(epoch=2),"SIGNED_OFFHOST_CLAIM_PARITY_CUSTODY_UNPROVEN_HOLD")
 def test_24_inherited_revocation_survives(self):
  self.submit()
  self.f.add_source_receipt(event="REVOKE")
  self.f.append(n=2);self.source=self.f.path.read_bytes()
  r=self.check(self.submit(epoch=2),"SIGNED_OFFHOST_CLAIM_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["inherited_revocations"],1)
  self.assertEqual(self.open().inspect()["inherited_revocations"],1)
 def test_25_revocation_rollback_denied(self):
  old=self.source
  self.f.add_source_receipt(event="REVOKE")
  self.f.append(n=2);self.source=self.f.path.read_bytes()
  self.submit()
  self.check(self.submit(self.pair(2,[old,old]),[old,old]),
   "REVOKED_LINEAGE_ROLLBACK_HOLD")
 def test_26_historical_prefix_fork_denied(self):
  self.submit()
  self.f.path.write_bytes(b"")
  self.f.append(n=2)
  self.source=self.f.path.read_bytes()
  self.check(self.submit(epoch=2),"ORIGINAL_SOURCE_PREFIX_FORK_HOLD")
 def test_27_stale_external_claimed_head(self):
  self.submit()
  self.check(self.r.submit(self.pair(2),[self.source,self.source],expected_head=ZERO),
    "EXPECTED_CHECKPOINT_HEAD_FORK_HOLD")
 def test_28_truncated_local_history(self):
  self.submit();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_CHECKPOINT_JOURNAL_HOLD")
 def test_29_corrupt_local_history(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_CHECKPOINT_JOURNAL_HOLD")
 def test_30_historical_digest_fork(self):
  self.submit();row=json.loads(self.path.read_text());row["digest"]=h("other")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"CHECKPOINT_DIGEST_FORK_HOLD")
 def test_31_no_historical_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.r.submit(self.pair(),[self.source,self.source],expected_head=ZERO),
    "CORRUPTED_CHECKPOINT_JOURNAL_HOLD")
  self.assertEqual(before,self.path.read_bytes())
 def test_32_unavailable_storage(self):
  other=ExternalCheckpoint(self.path.parent/"missing"/"journal",self.keep,
   original_sha256=self.r.original,frozen_sha256=self.r.frozen)
  self.check(other.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_33_duplicate_keeper_key_refused(self):
  k=dataclasses.replace(self.keep[1],public_key=self.keep[0].public_key,enrollment_sha256="")
  k=dataclasses.replace(k,enrollment_sha256=k.enrollment())
  with self.assertRaises(ValueError):
   ExternalCheckpoint(self.path,[self.keep[0],k],original_sha256=self.r.original,frozen_sha256=self.r.frozen)
 def test_34_deterministic_reopen(self):
  self.submit();self.assertEqual(self.r.inspect(),self.open().inspect())
if __name__=="__main__":unittest.main()
