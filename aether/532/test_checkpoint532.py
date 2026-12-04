import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"531"))
import test_origin531 as predecessor
from checkpoint532 import Administrator,Checkpoint,CheckpointLedger,source_state,anchor_at,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,sources,receipts,head,q):
 q.put(reg.consume(claims,sources,receipts,expected_head=head)["classification"])
class CheckpointTests(unittest.TestCase):
 def setUp(self):
  f=predecessor.OriginTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.receipt=b"LOCAL OFFHOST CHECKPOINT CLAIM; NOT INDEPENDENT"
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"checkpoint.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.admins=[]
  for i,key in enumerate(self.keys):
   a=Administrator("claimed-admin-"+str(i),"simulated-admin-domain-"+str(i),
    key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.admins.append(dataclasses.replace(a,enrollment_sha256=a.enrollment()))
  self.reg=self.open()
 def open(self):
  return CheckpointLedger(self.path,self.admins,self.f.reg.ops,
   source_operator_pin=self.f.reg.pin,original_zip_pin=self.f.reg.original,
   frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,receipts=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.receipt,self.receipt] if receipts is None else receipts)
 def claim(self,i=0,epoch=1,source=None,receipt=None,anchored_count=None,**changes):
  if source is None:source=self.source
  if receipt is None:receipt=self.receipt
  sha,n,tip,disputes=source_state(source,self.reg.ops,self.reg.pin,self.reg.original,self.reg.frozen)
  if anchored_count is None:anchored_count=n
  c=Checkpoint(self.admins[i].identity,"https://claimed-"+str(i)+".example/retain",
   epoch,"nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
   self.reg.inspect()["head"],sha,n,tip,disputes,
   anchored_count,anchor_at(source,anchored_count),h(receipt),len(receipt),
   self.reg.original,self.reg.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,inputs=None,anchored_count=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,inputs[0][i],inputs[1][i],anchored_count) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1,anchored_count=None):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs,anchored_count)
  return self.reg.consume(claims,*inputs,expected_head=self.reg.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["authenticated_independent_administrators"],0)
  self.assertEqual(r["independent_offhost_checkpoints"],0)
  self.assertFalse(r["cross_machine_finality"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def grow(self):
  self.f.append(epoch=2);self.source=self.f.path.read_bytes()
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_532_REPLAY_HOLD")
 def test_02_matching_claims_stay_hold(self):
  self.assertEqual(self.check(self.append(),"LOCAL_CHECKPOINT_MIRROR_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_532_REPLAY_HOLD")
 def test_04_retained_highwater(self):
  self.assertEqual(self.append()["retained_checkpoint_highwater"],1)
 def test_05_fresh_epoch(self):
  self.append();self.check(self.append(epoch=2),"LOCAL_CHECKPOINT_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_06_replayed_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_532_CHALLENGE_HOLD")
 def test_07_reversed_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_532_CHALLENGE_HOLD")
 def test_08_reused_nonce(self):
  self.append();p=self.pair(2);p[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(claims=p),"REPLAYED_OR_ALIASED_532_CHALLENGE_HOLD")
 def test_09_duplicate_administrator(self):
  self.check(self.append(claims=[self.claim(),self.claim()]),"TWO_532_ADMINISTRATORS_REQUIRED_HOLD")
 def test_10_duplicate_origin(self):
  p=self.pair();p[1]=self.claim(1,claimed_origin=p[0].claimed_origin)
  self.check(self.append(claims=p),"REPLAYED_OR_ALIASED_532_CHALLENGE_HOLD")
 def test_11_invalid_signature(self):
  p=self.pair();p[0]=dataclasses.replace(p[0],signature=b"bad")
  self.check(self.append(claims=p),"TWO_SIGNED_532_CHECKPOINTS_REQUIRED_HOLD")
 def test_12_original_pin_substitution(self):
  p=self.pair();p[0]=self.claim(0,historical_original_zip_pin=h(b"bad"))
  self.check(self.append(claims=p),"TWO_SIGNED_532_CHECKPOINTS_REQUIRED_HOLD")
 def test_13_signed_parent_fork(self):
  p=self.pair();p[0]=self.claim(0,parent=h(b"bad"))
  self.check(self.append(claims=p),"SIGNED_532_PARENT_FORK_HOLD")
 def test_14_stale_expected_head(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_head=ZERO),"STALE_532_EXPECTED_HEAD_HOLD")
 def test_15_expected_head_required(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_head=None),"532_EXPECTED_HEAD_REQUIRED_HOLD")
 def test_16_source_digest_substitution(self):
  p=self.pair();p[0]=self.claim(0,source_sha256=h(b"bad"))
  self.check(self.append(claims=p),"532_SIGNED_EVIDENCE_FORK_HOLD")
 def test_17_checkpoint_tip_substitution(self):
  p=self.pair();p[0]=self.claim(0,anchored_tip=h(b"bad"))
  self.check(self.append(claims=p),"532_SIGNED_CHECKPOINT_PREFIX_FORK_HOLD")
 def test_18_purported_receipt_hash_substitution(self):
  p=self.pair();p[0]=self.claim(0,purported_offhost_receipt_sha256=h(b"bad"))
  self.check(self.append(claims=p),"532_SIGNED_EVIDENCE_FORK_HOLD")
 def test_19_differing_receipt_bytes(self):
  inputs=self.inputs(receipts=[self.receipt,b"OTHER LOCAL RETENTION CLAIM"])
  self.check(self.append(inputs=inputs),"RETAINED_532_DISPUTE_HOLD")
 def test_20_dispute_after_restart(self):
  self.append(inputs=self.inputs(receipts=[self.receipt,b"OTHER LOCAL CLAIM"]))
  self.check(self.open().inspect(),"RETAINED_532_DISPUTE_HOLD")
 def test_21_dispute_after_new_mirror(self):
  self.append(inputs=self.inputs(receipts=[self.receipt,b"OTHER LOCAL CLAIM"]))
  self.append(epoch=2)
  self.check(self.reg.inspect(),"RETAINED_532_DISPUTE_HOLD")
 def test_22_growth_and_anchor_prefix(self):
  self.append();self.grow()
  self.check(self.append(epoch=2),"LOCAL_CHECKPOINT_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_23_old_source_rollback(self):
  old=self.source;self.grow();self.append()
  p=self.pair(2,inputs=self.inputs(sources=[old,old]))
  self.check(self.append(claims=p,inputs=self.inputs(sources=[old,old])),
   "532_HISTORICAL_SOURCE_ROLLBACK_HOLD")
 def test_24_invalid_source_history(self):
  self.check(self.append(claims=self.pair(),inputs=self.inputs(sources=[self.source,b"bad\n"])),
   "INVALID_531_SIGNED_ANCESTRY_HOLD")
 def test_25_missing_evidence_copy(self):
  inputs=list(self.inputs());inputs[1]=[self.receipt]
  self.check(self.reg.consume(self.pair(),*inputs,expected_head=ZERO),
   "TWO_EXACT_532_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_26_torn_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_532_JOURNAL_HOLD")
 def test_27_corrupted_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_532_JOURNAL_HOLD")
 def test_28_digest_fork(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"bad")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"532_DIGEST_FORK_HOLD")
 def test_29_no_historical_repair(self):
  p=self.pair();inputs=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(p,*inputs,expected_head=ZERO),"CORRUPTED_532_JOURNAL_HOLD")
  self.assertEqual(old,self.path.read_bytes())
 def test_30_missing_storage(self):
  r=CheckpointLedger(self.path.parent/"missing"/"ledger",self.admins,self.f.reg.ops,
   source_operator_pin=self.reg.pin,original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"532_STORAGE_OR_INPUT_HOLD")
 def test_31_duplicate_administrator_key(self):
  c=dataclasses.replace(self.admins[1],public_key=self.admins[0].public_key,enrollment_sha256="")
  c=dataclasses.replace(c,enrollment_sha256=c.enrollment())
  with self.assertRaises(ValueError):
   CheckpointLedger(self.path,[self.admins[0],c],self.f.reg.ops,
    source_operator_pin=self.reg.pin,original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_32_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_33_two_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  claims=self.pair();inputs=self.inputs();head=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,claims,*inputs,head,q))
  b=ctx.Process(target=race,args=(self.reg,claims,*inputs,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_CHECKPOINT_MIRROR_CUSTODY_UNPROVEN_HOLD","STALE_532_EXPECTED_HEAD_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
