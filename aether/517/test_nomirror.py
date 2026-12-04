import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"516"))
import test_inventory as upstream
from nomirror import Challenge,NoMirrorLedger,source_state,canonical,ZERO
def h(x):return hashlib.sha256(x.encode()).hexdigest()
class NoMirrorTests(unittest.TestCase):
 def setUp(self):
  f=upstream.OperatorTests("test_01_empty")
  f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.record()
  self.source=f.path.read_bytes()
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"no-mirror.jsonl"
  self.ledger=self.open()
 def open(self):
  return NoMirrorLedger(self.path,self.f.ops,self.f.f.f.f.keep,
   original_sha256=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def claim(self,i=0,epoch=1,source=None,prior_tip=None,**changes):
  if source is None:source=self.source
  if prior_tip is None:prior_tip=self.ledger.inspect()["tip"]
  a=source_state(source,self.f.ops,self.f.f.f.f.keep,self.ledger.original,self.ledger.frozen)
  op=self.f.ops[i]
  c=Challenge(op.identity,op.key_id,"claimed-endpoint-"+str(i)+".example",
   epoch,"challenge-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
   prior_tip,a[0],a[1],a[2],a[3],a[4],h("external-unverified-anchor"),
   self.ledger.original,self.ledger.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.f.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,copies=None,prior_tip=None):
  if copies is None:copies=[self.source,self.source]
  return [self.claim(i,epoch,copies[i],prior_tip) for i in range(2)]
 def append(self,claims=None,copies=None,epoch=1):
  if copies is None:copies=[self.source,self.source]
  if claims is None:claims=self.pair(epoch,copies)
  return self.ledger.challenge(claims,copies,expected_tip=self.ledger.inspect()["tip"])
 def check(self,v,code):
  self.assertEqual(v["classification"],code)
  self.assertEqual(v["authority"],"HOLD")
  self.assertEqual(v["external_acquisitions"],0)
  self.assertFalse(v["independent_source_operator_verified"])
  self.assertFalse(v["external_tip_anchor_verified"])
  self.assertFalse(v["original_444_zip_observed"])
  self.assertEqual(v["accepted_witnesses"],0)
  self.assertFalse(v["recovery_authorized"])
  self.assertFalse(v["historical_repair_authorized"])
  self.assertEqual(len(v["unresolved_evidence_gaps"]),5)
  return v
 def grow(self):
  self.f.record(epoch=2)
  self.source=self.f.path.read_bytes()
 def test_01_empty(self):self.check(self.ledger.inspect(),"LOCAL_NO_MIRROR_REPLAY_HOLD")
 def test_02_mirror_never_admitted(self):
  v=self.check(self.append(),"MIRRORED_BYTES_NO_INDEPENDENT_CUSTODY_HOLD")
  self.assertEqual(v["retained_mirror_events"],1)
 def test_03_same_mirror_with_different_keys_still_hold(self):
  self.assertNotEqual(self.f.ops[0].public_key,self.f.ops[1].public_key)
  self.check(self.append(),"MIRRORED_BYTES_NO_INDEPENDENT_CUSTODY_HOLD")
 def test_04_reopen(self):
  r=self.append()
  self.check(self.open().inspect(expected_tip=r["tip"]),"LOCAL_NO_MIRROR_REPLAY_HOLD")
 def test_05_fresh_challenge_epoch(self):
  self.append()
  r=self.check(self.append(epoch=2),"MIRRORED_BYTES_NO_INDEPENDENT_CUSTODY_HOLD")
  self.assertEqual(r["operator_highwater"],2)
 def test_06_epoch_replay(self):
  self.append()
  self.check(self.append(),"ALIased_OR_CONSUMED_CHALLENGE_HOLD")
 def test_07_decreasing_epoch(self):
  self.append(epoch=2)
  self.check(self.append(epoch=1),"ALIased_OR_CONSUMED_CHALLENGE_HOLD")
 def test_08_reused_nonce_across_restart(self):
  self.append();self.ledger=self.open()
  c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(c),"ALIased_OR_CONSUMED_CHALLENGE_HOLD")
 def test_09_duplicate_operator_identity(self):
  self.check(self.append([self.claim(),self.claim()]),"TWO_OPERATOR_IDENTITIES_REQUIRED_HOLD")
 def test_10_mirrored_endpoint_label(self):
  c=self.pair();c[1]=self.claim(1,endpoint_claim=c[0].endpoint_claim)
  self.check(self.append(c),"ALIased_OR_CONSUMED_CHALLENGE_HOLD")
 def test_11_forged_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"forged")
  self.check(self.append(c),"TWO_SIGNED_CHALLENGES_REQUIRED_HOLD")
 def test_12_original_archive_substitution(self):
  c=self.pair();c[0]=self.claim(original_sha256=h("forged"))
  self.check(self.append(c),"TWO_SIGNED_CHALLENGES_REQUIRED_HOLD")
 def test_13_frozen_archive_substitution(self):
  c=self.pair();c[0]=self.claim(frozen_sha256=h("forged"))
  self.check(self.append(c),"TWO_SIGNED_CHALLENGES_REQUIRED_HOLD")
 def test_14_prev_tip_substitution(self):
  c=self.pair();c[0]=self.claim(prior_inventory_sha256=h("forged"))
  self.check(self.append(c),"SIGNED_PREVIOUS_TIP_SUBSTITUTION_HOLD")
 def test_15_missing_expected_tip(self):
  self.check(self.ledger.challenge(self.pair(),[self.source]*2,expected_tip=None),
   "EXPECTED_NO_MIRROR_TIP_REQUIRED_HOLD")
 def test_16_stale_expected_tip(self):
  self.append()
  self.check(self.ledger.challenge(self.pair(2),[self.source]*2,expected_tip=ZERO),
   "EXPECTED_NO_MIRROR_TIP_FORK_HOLD")
 def test_17_wrong_source_digest(self):
  c=self.pair();c[0]=self.claim(acquisition_sha256=h("wrong"))
  self.check(self.append(c),"SIGNED_ACQUISITION_BYTE_FORK_HOLD")
 def test_18_wrong_source_length(self):
  c=self.pair();c[0]=self.claim(acquisition_length=1)
  self.check(self.append(c),"SIGNED_ACQUISITION_BYTE_FORK_HOLD")
 def test_19_wrong_source_count(self):
  c=self.pair();c[0]=self.claim(acquisition_count=3)
  self.check(self.append(c),"SIGNED_ACQUISITION_BYTE_FORK_HOLD")
 def test_20_wrong_source_tip(self):
  c=self.pair();c[0]=self.claim(acquisition_tip=h("wrong"))
  self.check(self.append(c),"SIGNED_ACQUISITION_BYTE_FORK_HOLD")
 def test_21_signed_source_dispute(self):
  old=self.source;self.grow()
  copies=[old,self.source]
  r=self.check(self.append(copies=copies),"RETAINED_NO_MIRROR_DISPUTE_HOLD")
  self.assertEqual(r["retained_disputes"],1)
 def test_22_dispute_survives_restart(self):
  old=self.source;self.grow();self.append(copies=[old,self.source])
  self.check(self.open().inspect(),"RETAINED_NO_MIRROR_DISPUTE_HOLD")
 def test_23_dispute_survives_later_mirror(self):
  old=self.source;self.grow();self.append(copies=[old,self.source])
  self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_NO_MIRROR_DISPUTE_HOLD")
 def test_24_historical_growth(self):
  self.append();self.grow()
  self.check(self.append(epoch=2),"MIRRORED_BYTES_NO_INDEPENDENT_CUSTODY_HOLD")
 def test_25_old_source_rollback(self):
  old=self.source;self.grow();self.append()
  copies=[old,old]
  self.check(self.append(self.pair(2,copies),copies),"ORIGINAL_ACQUISITION_ROLLBACK_HOLD")
 def test_26_history_prefix_substitution(self):
  self.append();self.f.path.write_bytes(b"")
  self.f.record(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"ORIGINAL_ACQUISITION_PREFIX_FORK_HOLD")
 def test_27_missing_copy(self):
  self.check(self.ledger.challenge(self.pair(),[self.source],expected_tip=ZERO),
   "TWO_SOURCE_COPIES_REQUIRED_HOLD")
 def test_28_truncated_source(self):
  self.check(self.append(self.pair(),[self.source,self.source[:-1]]),
   "INVALID_SIGNED_OPERATOR_INVENTORY_HOLD")
 def test_29_corrupted_source(self):
  self.check(self.append(self.pair(),[self.source,b"bad\n"]),
   "INVALID_SIGNED_OPERATOR_INVENTORY_HOLD")
 def test_30_truncated_local_log(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_NO_MIRROR_JOURNAL_HOLD")
 def test_31_malformed_local_log(self):
  self.path.write_bytes(b"not-json\n")
  self.check(self.open().inspect(),"CORRUPTED_NO_MIRROR_JOURNAL_HOLD")
 def test_32_mutated_digest(self):
  self.append();row=json.loads(self.path.read_text());row["digest"]=h("tampered")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"NO_MIRROR_DIGEST_FORK_HOLD")
 def test_33_nonrepair_after_corruption(self):
  self.path.write_bytes(b"bad\n");original=self.path.read_bytes()
  self.check(self.ledger.challenge(self.pair(),[self.source]*2,expected_tip=ZERO),
   "CORRUPTED_NO_MIRROR_JOURNAL_HOLD")
  self.assertEqual(original,self.path.read_bytes())
 def test_34_missing_storage(self):
  d=NoMirrorLedger(self.path.parent/"missing"/"journal",self.f.ops,self.f.f.f.f.keep,
   original_sha256=self.ledger.original,frozen_sha256=self.ledger.frozen)
  self.check(d.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_35_cloned_operator_enrollment(self):
  o=dataclasses.replace(self.f.ops[1],public_key=self.f.ops[0].public_key,enrollment_sha256="")
  o=dataclasses.replace(o,enrollment_sha256=o.enrollment())
  with self.assertRaises(ValueError):
   NoMirrorLedger(self.path,[self.f.ops[0],o],self.f.f.f.f.keep,
    original_sha256=self.ledger.original,frozen_sha256=self.ledger.frozen)
 def test_36_deterministic_replay(self):
  self.append();self.assertEqual(self.open().inspect(),self.ledger.inspect())
if __name__=="__main__":unittest.main()
