import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"536"))
import test_witness536 as predecessor
from custody537 import WitnessCustody,CustodyLedger,source_state,prefix_at,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,inputs,tip,q):
 q.put(reg.consume(claims,*inputs,expected_head=tip)["classification"])
class Custody537Tests(unittest.TestCase):
 def setUp(self):
  f=predecessor.Witness536Tests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.enrollment=b"SIMULATED WITNESS ENROLLMENT, NO EXTERNAL ADMIN"
  self.checkpoint=b"SIMULATED REMOTE CHECKPOINT, NOT OFFHOST"
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"custody.jsonl";self.reg=self.open()
 def open(self):
  return CustodyLedger(self.path,self.f.witnesses,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,enrollments=None,checkpoints=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.enrollment,self.enrollment] if enrollments is None else enrollments,
   [self.checkpoint,self.checkpoint] if checkpoints is None else checkpoints)
 def claim(self,i=0,epoch=1,source=None,enrollment=None,checkpoint=None,count=None,**changes):
  if source is None:source=self.source
  if enrollment is None:enrollment=self.enrollment
  if checkpoint is None:checkpoint=self.checkpoint
  sha,n,tip,disputes=source_state(source,self.reg.witnesses,self.reg.pin,self.reg.original,self.reg.frozen)
  if count is None:count=n
  c=WitnessCustody(self.reg.witnesses[i].identity,
   "https://claimed-"+str(i)+".example/custody",
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
   self.reg.inspect()["head"],self.reg.pin,sha,n,tip,disputes,
   count,prefix_at(source,count),h(enrollment),len(enrollment),
   h(checkpoint),len(checkpoint),self.reg.original,self.reg.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.f.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,inputs=None,count=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,inputs[0][i],inputs[1][i],inputs[2][i],count) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1,count=None):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs,count)
  return self.reg.consume(claims,*inputs,expected_head=self.reg.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["externally_authenticated_witness_enrollments"],0)
  self.assertEqual(r["independently_acquired_remote_checkpoints"],0)
  self.assertFalse(r["cross_domain_immutable_finality"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_537_REPLAY_HOLD")
 def test_02_synthetic_mirror(self):
  self.check(self.append(),"LOCAL_WITNESS_CUSTODY_CLAIM_UNPROVEN_HOLD")
 def test_03_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_537_REPLAY_HOLD")
 def test_04_highwater(self):self.assertEqual(self.append()["retained_highwater"],1)
 def test_05_fresh_epoch(self):
  self.append();self.check(self.append(epoch=2),"LOCAL_WITNESS_CUSTODY_CLAIM_UNPROVEN_HOLD")
 def test_06_epoch_replay(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_537_CHALLENGE_HOLD")
 def test_07_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_537_CHALLENGE_HOLD")
 def test_08_nonce_replay(self):
  self.append();c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(claims=c),"REPLAYED_OR_ALIASED_537_CHALLENGE_HOLD")
 def test_09_operator_alias(self):
  self.check(self.append(claims=[self.claim(),self.claim()]),"TWO_537_WITNESSES_REQUIRED_HOLD")
 def test_10_origin_alias(self):
  c=self.pair();c[1]=self.claim(1,claimed_external_domain=c[0].claimed_external_domain)
  self.check(self.append(claims=c),"REPLAYED_OR_ALIASED_537_CHALLENGE_HOLD")
 def test_11_forged_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"forged")
  self.check(self.append(claims=c),"TWO_SIGNED_537_CUSTODY_CLAIMS_REQUIRED_HOLD")
 def test_12_bad_witness_pin(self):
  c=self.pair();c[0]=self.claim(0,witness_set_pin=h(b"bad"))
  self.check(self.append(claims=c),"TWO_SIGNED_537_CUSTODY_CLAIMS_REQUIRED_HOLD")
 def test_13_bad_original_pin(self):
  c=self.pair();c[0]=self.claim(0,original_zip_pin=h(b"bad"))
  self.check(self.append(claims=c),"TWO_SIGNED_537_CUSTODY_CLAIMS_REQUIRED_HOLD")
 def test_14_parent_fork(self):
  c=self.pair();c[0]=self.claim(0,prior_head=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_537_PARENT_FORK_HOLD")
 def test_15_missing_expected_head(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_head=None),"537_EXPECTED_HEAD_REQUIRED_HOLD")
 def test_16_stale_head(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_head=ZERO),"STALE_537_EXPECTED_HEAD_HOLD")
 def test_17_wrong_source_hash(self):
  c=self.pair();c[0]=self.claim(0,source_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_537_EVIDENCE_FORK_HOLD")
 def test_18_wrong_source_count(self):
  c=self.pair();c[0]=self.claim(0,source_count=3)
  self.check(self.append(claims=c),"SIGNED_537_EVIDENCE_FORK_HOLD")
 def test_19_wrong_prefix_digest(self):
  c=self.pair();c[0]=self.claim(0,checkpoint_digest=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_537_PREFIX_FORK_HOLD")
 def test_20_wrong_enrollment_digest(self):
  c=self.pair();c[0]=self.claim(0,enrollment_receipt_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_537_EVIDENCE_FORK_HOLD")
 def test_21_wrong_checkpoint_digest(self):
  c=self.pair();c[0]=self.claim(0,remote_checkpoint_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_537_EVIDENCE_FORK_HOLD")
 def test_22_enrollment_dispute(self):
  inp=self.inputs(enrollments=[self.enrollment,b"OTHER LOCAL ENROLLMENT"])
  self.check(self.append(inputs=inp),"RETAINED_537_DISPUTE_HOLD")
 def test_23_checkpoint_dispute(self):
  inp=self.inputs(checkpoints=[self.checkpoint,b"OTHER LOCAL CHECKPOINT"])
  self.check(self.append(inputs=inp),"RETAINED_537_DISPUTE_HOLD")
 def test_24_dispute_restart(self):
  self.append(inputs=self.inputs(checkpoints=[self.checkpoint,b"OTHER LOCAL CHECKPOINT"]))
  self.check(self.open().inspect(),"RETAINED_537_DISPUTE_HOLD")
 def test_25_dispute_later_mirror(self):
  self.append(inputs=self.inputs(checkpoints=[self.checkpoint,b"OTHER LOCAL CHECKPOINT"]))
  self.append(epoch=2)
  self.check(self.reg.inspect(),"RETAINED_537_DISPUTE_HOLD")
 def test_26_source_growth(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"LOCAL_WITNESS_CUSTODY_CLAIM_UNPROVEN_HOLD")
 def test_27_old_source_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append();inp=self.inputs(sources=[old,old])
  self.check(self.append(claims=self.pair(2,inp),inputs=inp),"537_HISTORICAL_SOURCE_ROLLBACK_HOLD")
 def test_28_invalid_536_history(self):
  inp=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=inp),"INVALID_SIGNED_536_SOURCE_HOLD")
 def test_29_missing_copy(self):
  inp=list(self.inputs());inp[2]=[self.checkpoint]
  self.check(self.reg.consume(self.pair(),*inp,expected_head=ZERO),"TWO_EXACT_537_COPIES_REQUIRED_HOLD")
 def test_30_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_537_JOURNAL_HOLD")
 def test_31_corrupt_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_537_JOURNAL_HOLD")
 def test_32_digest_tamper(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"bad")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"537_DIGEST_FORK_HOLD")
 def test_33_no_historical_repair(self):
  c=self.pair();inp=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(c,*inp,expected_head=ZERO),"CORRUPTED_537_JOURNAL_HOLD")
  self.assertEqual(old,self.path.read_bytes())
 def test_34_missing_storage(self):
  r=CustodyLedger(self.path.parent/"missing"/"ledger",self.reg.witnesses,
   original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"537_STORAGE_OR_INPUT_HOLD")
 def test_35_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_36_two_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  c=self.pair();inp=self.inputs();head=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,c,inp,head,q))
  b=ctx.Process(target=race,args=(self.reg,c,inp,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_WITNESS_CUSTODY_CLAIM_UNPROVEN_HOLD","STALE_537_EXPECTED_HEAD_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
