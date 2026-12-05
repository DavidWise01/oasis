import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"537"))
import test_custody537 as predecessor
from origin538 import OriginChallenge,OriginLedger,source_state,prefix_at,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,inputs,head,q):
 q.put(reg.consume(claims,*inputs,expected_head=head)["classification"])
class Origin538Tests(unittest.TestCase):
 def setUp(self):
  f=predecessor.Custody537Tests("test_01_empty")
  f.setUp();self.addCleanup(f.doCleanups);self.f=f
  f.append();self.source=f.path.read_bytes()
  self.receipt=b"LOCALLY INJECTED WITNESS ORIGIN RECEIPT"
  self.archive=b"LOCALLY INJECTED ARCHIVE; NOT AETHER-444 ZIP"
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"origin538.jsonl";self.reg=self.open()
 def open(self):
  return OriginLedger(self.path,self.f.reg.witnesses,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,receipts=None,archives=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.receipt,self.receipt] if receipts is None else receipts,
   [self.archive,self.archive] if archives is None else archives)
 def claim(self,i=0,epoch=1,source=None,receipt=None,archive=None,count=None,**changes):
  if source is None:source=self.source
  if receipt is None:receipt=self.receipt
  if archive is None:archive=self.archive
  sha,n,tip,disputes=source_state(source,self.reg.witnesses,self.reg.pin,self.reg.original,self.reg.frozen)
  if count is None:count=n
  r=OriginChallenge(self.reg.witnesses[i].identity,
   "https://claimed-witness-"+str(i)+".example/receipt",
   "https://claimed-archive-"+str(i)+".example/archive",
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
   self.reg.inspect()["head"],self.reg.pin,sha,n,tip,disputes,
   count,prefix_at(source,count),h(receipt),len(receipt),
   h(archive),len(archive),self.reg.original,self.reg.frozen,b"")
  r=dataclasses.replace(r,**changes)
  return dataclasses.replace(r,signature=self.f.f.keys[i].sign(canonical(r.payload())))
 def pair(self,epoch=1,inputs=None,count=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,inputs[0][i],inputs[1][i],inputs[2][i],count) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1,count=None):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs,count)
  return self.reg.consume(claims,*inputs,expected_head=self.reg.inspect()["head"])
 def check(self,result,code):
  self.assertEqual(result["classification"],code)
  self.assertEqual(result["authority"],"HOLD")
  self.assertEqual(result["independently_authenticated_receipt_origins"],0)
  self.assertEqual(result["real_external_archive_readbacks"],0)
  self.assertFalse(result["cross_domain_finality_verified"])
  self.assertFalse(result["original_444_zip_observed"])
  self.assertEqual(result["accepted_witnesses"],0)
  self.assertFalse(result["recovery_authorized"])
  self.assertFalse(result["historical_repair_authorized"])
  self.assertEqual(len(result["unresolved_evidence_gaps"]),5)
  return result
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_538_REPLAY_HOLD")
 def test_02_local_mirror(self):self.check(self.append(),"LOCAL_ORIGIN_ARCHIVE_CUSTODY_UNPROVEN_HOLD")
 def test_03_highwater(self):self.assertEqual(self.append()["retained_highwater"],1)
 def test_04_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_538_REPLAY_HOLD")
 def test_05_fresh_epoch(self):
  self.append();self.check(self.append(epoch=2),"LOCAL_ORIGIN_ARCHIVE_CUSTODY_UNPROVEN_HOLD")
 def test_06_duplicate_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_538_CHALLENGE_HOLD")
 def test_07_reversed_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_538_CHALLENGE_HOLD")
 def test_08_duplicate_nonce(self):
  self.append();p=self.pair(2);p[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(claims=p),"REPLAYED_OR_ALIASED_538_CHALLENGE_HOLD")
 def test_09_duplicate_witness(self):
  self.check(self.append(claims=[self.claim(),self.claim()]),"TWO_538_WITNESSES_REQUIRED_HOLD")
 def test_10_duplicate_receipt_origin(self):
  p=self.pair();p[1]=self.claim(1,claimed_receipt_origin=p[0].claimed_receipt_origin)
  self.check(self.append(claims=p),"REPLAYED_OR_ALIASED_538_CHALLENGE_HOLD")
 def test_11_duplicate_archive_origin(self):
  p=self.pair();p[1]=self.claim(1,claimed_archive_origin=p[0].claimed_archive_origin)
  self.check(self.append(claims=p),"REPLAYED_OR_ALIASED_538_CHALLENGE_HOLD")
 def test_12_same_archive_and_receipt_uri(self):
  p=self.pair();p[0]=self.claim(0,claimed_archive_origin=p[0].claimed_receipt_origin)
  self.check(self.append(claims=p),"TWO_SIGNED_538_ORIGIN_CLAIMS_REQUIRED_HOLD")
 def test_13_forged_signature(self):
  p=self.pair();p[0]=dataclasses.replace(p[0],signature=b"forged")
  self.check(self.append(claims=p),"TWO_SIGNED_538_ORIGIN_CLAIMS_REQUIRED_HOLD")
 def test_14_wrong_witness_set(self):
  p=self.pair();p[0]=self.claim(0,witness_pin=h(b"bad"))
  self.check(self.append(claims=p),"TWO_SIGNED_538_ORIGIN_CLAIMS_REQUIRED_HOLD")
 def test_15_wrong_original_archive_pin(self):
  p=self.pair();p[0]=self.claim(0,original_zip_pin=h(b"bad"))
  self.check(self.append(claims=p),"TWO_SIGNED_538_ORIGIN_CLAIMS_REQUIRED_HOLD")
 def test_16_signed_parent_fork(self):
  p=self.pair();p[0]=self.claim(0,prior_head=h(b"bad"))
  self.check(self.append(claims=p),"SIGNED_538_PARENT_FORK_HOLD")
 def test_17_expected_head_required(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_head=None),"538_EXPECTED_HEAD_REQUIRED_HOLD")
 def test_18_stale_head(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_head=ZERO),"STALE_538_EXPECTED_HEAD_HOLD")
 def test_19_wrong_source_sha(self):
  p=self.pair();p[0]=self.claim(0,source_sha256=h(b"bad"))
  self.check(self.append(claims=p),"SIGNED_538_EVIDENCE_FORK_HOLD")
 def test_20_wrong_source_count(self):
  p=self.pair();p[0]=self.claim(0,source_count=3)
  self.check(self.append(claims=p),"SIGNED_538_EVIDENCE_FORK_HOLD")
 def test_21_wrong_prefix_digest(self):
  p=self.pair();p[0]=self.claim(0,checkpoint_digest=h(b"bad"))
  self.check(self.append(claims=p),"SIGNED_538_PREFIX_FORK_HOLD")
 def test_22_wrong_receipt_sha(self):
  p=self.pair();p[0]=self.claim(0,origin_receipt_sha256=h(b"bad"))
  self.check(self.append(claims=p),"SIGNED_538_EVIDENCE_FORK_HOLD")
 def test_23_wrong_archive_sha(self):
  p=self.pair();p[0]=self.claim(0,archive_readback_sha256=h(b"bad"))
  self.check(self.append(claims=p),"SIGNED_538_EVIDENCE_FORK_HOLD")
 def test_24_wrong_archive_length(self):
  p=self.pair();p[0]=self.claim(0,archive_readback_length=1)
  self.check(self.append(claims=p),"SIGNED_538_EVIDENCE_FORK_HOLD")
 def test_25_receipt_dispute(self):
  i=self.inputs(receipts=[self.receipt,b"DIFFERENT INJECTED RECEIPT"])
  self.check(self.append(inputs=i),"RETAINED_538_DISPUTE_HOLD")
 def test_26_archive_dispute(self):
  i=self.inputs(archives=[self.archive,b"DIFFERENT INJECTED ARCHIVE"])
  self.check(self.append(inputs=i),"RETAINED_538_DISPUTE_HOLD")
 def test_27_dispute_persists_restart(self):
  self.append(inputs=self.inputs(archives=[self.archive,b"OTHER INJECTED ARCHIVE"]))
  self.check(self.open().inspect(),"RETAINED_538_DISPUTE_HOLD")
 def test_28_dispute_survives_later_mirror(self):
  self.append(inputs=self.inputs(receipts=[self.receipt,b"OTHER INJECTED RECEIPT"]))
  self.append(epoch=2);self.check(self.reg.inspect(),"RETAINED_538_DISPUTE_HOLD")
 def test_29_source_growth_prefix(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"LOCAL_ORIGIN_ARCHIVE_CUSTODY_UNPROVEN_HOLD")
 def test_30_old_source_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append();i=self.inputs(sources=[old,old])
  self.check(self.append(claims=self.pair(2,i),inputs=i),"538_HISTORICAL_SOURCE_ROLLBACK_HOLD")
 def test_31_corrupt_537_source(self):
  i=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=i),"INVALID_537_SIGNED_ANCESTRY_HOLD")
 def test_32_missing_archive_copy(self):
  i=list(self.inputs());i[2]=[self.archive]
  self.check(self.reg.consume(self.pair(),*i,expected_head=ZERO),"TWO_EXACT_538_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_33_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_538_JOURNAL_HOLD")
 def test_34_corrupted_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_538_JOURNAL_HOLD")
 def test_35_modified_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"bad")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"538_DIGEST_FORK_HOLD")
 def test_36_no_history_repair(self):
  p=self.pair();i=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(p,*i,expected_head=ZERO),"CORRUPTED_538_JOURNAL_HOLD")
  self.assertEqual(old,self.path.read_bytes())
 def test_37_missing_storage(self):
  r=OriginLedger(self.path.parent/"missing"/"ledger",self.reg.witnesses,
   original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"538_STORAGE_OR_INPUT_HOLD")
 def test_38_concurrent_single_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  p=self.pair();i=self.inputs();head=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,p,i,head,q))
  b=ctx.Process(target=race,args=(self.reg,p,i,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_ORIGIN_ARCHIVE_CUSTODY_UNPROVEN_HOLD","STALE_538_EXPECTED_HEAD_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
