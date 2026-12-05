import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"534"))
import test_enrollment534 as predecessor
from reciprocal535 import ReciprocalReceipt,ReciprocalLedger,source_state,prefix_at,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,sources,own,peer,head,q):
 q.put(reg.consume(claims,sources,own,peer,expected_tip=head)["classification"])
class Reciprocal535Tests(unittest.TestCase):
 def setUp(self):
  f=predecessor.EnrollmentTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.receipts=[b"LOCAL RETENTION A - NOT OFF HOST",b"LOCAL RETENTION B - NOT OFF HOST"]
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"reciprocal.jsonl"
  self.reg=self.open()
 def open(self):
  return ReciprocalLedger(self.path,self.f.reg.custodians,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,own=None,peer=None):
  own=self.receipts if own is None else own
  peer=[own[1],own[0]] if peer is None and len(own)==2 else peer
  return ([self.source,self.source] if sources is None else sources,own,peer)
 def claim(self,i=0,epoch=1,source=None,own=None,peer=None,count=None,**changes):
  if source is None:source=self.source
  if own is None:own=self.receipts[i]
  if peer is None:peer=self.receipts[1-i]
  sha,n,tip,disputes=source_state(source,self.reg.custodians,self.reg.pin,self.reg.original,self.reg.frozen)
  if count is None:count=n
  c=ReciprocalReceipt(self.reg.custodians[i].identity,
   "https://claimed-"+str(i)+".example/history",
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
   self.reg.inspect()["tip"],self.reg.pin,sha,n,tip,disputes,
   count,prefix_at(source,count),h(own),len(own),h(peer),len(peer),
   self.reg.original,self.reg.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.f.f.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,inputs=None,count=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,inputs[0][i],inputs[1][i],inputs[2][i],count) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1,count=None):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs,count)
  return self.reg.consume(claims,*inputs,expected_tip=self.reg.inspect()["tip"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["authenticated_external_custodians"],0)
  self.assertEqual(r["verified_remote_acquisitions"],0)
  self.assertFalse(r["cross_domain_finality"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_535_REPLAY_HOLD")
 def test_02_reciprocal_local_mirror(self):
  self.check(self.append(),"LOCAL_RECIPROCAL_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_03_same_source_distinct_receipts(self):
  self.check(self.append(),"LOCAL_RECIPROCAL_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_04_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_535_REPLAY_HOLD")
 def test_05_highwater(self):
  self.assertEqual(self.append()["retained_highwater"],1)
 def test_06_new_epoch(self):
  self.append();self.check(self.append(epoch=2),"LOCAL_RECIPROCAL_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_07_reused_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_535_CHALLENGE_HOLD")
 def test_08_reversed_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_535_CHALLENGE_HOLD")
 def test_09_reused_nonce(self):
  self.append();c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(claims=c),"REPLAYED_535_CHALLENGE_HOLD")
 def test_10_duplicate_custodian(self):
  self.check(self.append(claims=[self.claim(),self.claim()]),"535_CUSTODIAN_ALIAS_HOLD")
 def test_11_duplicate_endpoint(self):
  c=self.pair();c[1]=self.claim(1,origin_claim=c[0].origin_claim)
  self.check(self.append(claims=c),"REPLAYED_535_CHALLENGE_HOLD")
 def test_12_bad_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"bad")
  self.check(self.append(claims=c),"TWO_SIGNED_535_RECIPROCAL_RECEIPTS_REQUIRED_HOLD")
 def test_13_wrong_original_pin(self):
  c=self.pair();c[0]=self.claim(0,original_zip_pin=h(b"bad"))
  self.check(self.append(claims=c),"TWO_SIGNED_535_RECIPROCAL_RECEIPTS_REQUIRED_HOLD")
 def test_14_wrong_enrollment_pin(self):
  c=self.pair();c[0]=self.claim(0,enrollment_pin=h(b"bad"))
  self.check(self.append(claims=c),"TWO_SIGNED_535_RECIPROCAL_RECEIPTS_REQUIRED_HOLD")
 def test_15_wrong_parent(self):
  c=self.pair();c[0]=self.claim(0,parent=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_535_PARENT_FORK_HOLD")
 def test_16_missing_expected_tip(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_tip=None),"535_EXPECTED_TIP_REQUIRED_HOLD")
 def test_17_stale_tip(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_tip=ZERO),"STALE_535_EXPECTED_TIP_HOLD")
 def test_18_bad_source_digest(self):
  c=self.pair();c[0]=self.claim(0,source_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_535_EVIDENCE_FORK_HOLD")
 def test_19_bad_source_count(self):
  c=self.pair();c[0]=self.claim(0,source_count=3)
  self.check(self.append(claims=c),"SIGNED_535_EVIDENCE_FORK_HOLD")
 def test_20_bad_prefix_digest(self):
  c=self.pair();c[0]=self.claim(0,checkpoint_tip=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_535_PREFIX_FORK_HOLD")
 def test_21_bad_own_receipt_hash(self):
  c=self.pair();c[0]=self.claim(0,own_receipt_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_535_EVIDENCE_FORK_HOLD")
 def test_22_bad_peer_receipt_hash(self):
  c=self.pair();c[0]=self.claim(0,peer_receipt_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_535_EVIDENCE_FORK_HOLD")
 def test_23_reciprocal_mismatch(self):
  c=self.pair();c[0]=self.claim(0,peer=b"WRONG PEER RECEIPT")
  inp=self.inputs(peer=[b"WRONG PEER RECEIPT",self.receipts[0]])
  self.check(self.append(claims=c,inputs=inp),"535_RECIPROCAL_READBACK_FORK_HOLD")
 def test_24_source_dispute(self):
  old=self.source;self.f.append(epoch=2);new=self.f.path.read_bytes()
  inp=self.inputs(sources=[old,new])
  self.check(self.append(inputs=inp),"RETAINED_535_DISPUTE_HOLD")
 def test_25_dispute_survives_restart(self):
  old=self.source;self.f.append(epoch=2);new=self.f.path.read_bytes()
  self.append(inputs=self.inputs(sources=[old,new]))
  self.check(self.open().inspect(),"RETAINED_535_DISPUTE_HOLD")
 def test_26_dispute_survives_mirror(self):
  old=self.source;self.f.append(epoch=2);new=self.f.path.read_bytes()
  self.append(inputs=self.inputs(sources=[old,new]));self.source=new
  self.append(epoch=2);self.check(self.reg.inspect(),"RETAINED_535_DISPUTE_HOLD")
 def test_27_source_growth(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"LOCAL_RECIPROCAL_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_28_source_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append();inp=self.inputs(sources=[old,old])
  self.check(self.append(claims=self.pair(2,inp),inputs=inp),"535_HISTORICAL_HIGHWATER_ROLLBACK_HOLD")
 def test_29_corrupt_predecessor(self):
  inp=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=inp),"INVALID_SIGNED_534_HISTORY_HOLD")
 def test_30_missing_receipt(self):
  inp=list(self.inputs());inp[2]=[self.receipts[1]]
  self.check(self.reg.consume(self.pair(),*inp,expected_tip=ZERO),"TWO_EXACT_535_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_31_torn_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_535_LEDGER_HOLD")
 def test_32_corrupt_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_535_LEDGER_HOLD")
 def test_33_tampered_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"bad")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"535_DIGEST_FORK_HOLD")
 def test_34_no_repair(self):
  c=self.pair();inp=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(c,*inp,expected_tip=ZERO),"CORRUPTED_535_LEDGER_HOLD")
  self.assertEqual(old,self.path.read_bytes())
 def test_35_missing_storage(self):
  r=ReciprocalLedger(self.path.parent/"missing"/"ledger",self.reg.custodians,
   original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"535_STORAGE_OR_INPUT_HOLD")
 def test_36_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_37_two_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  c=self.pair();inp=self.inputs();head=self.reg.inspect()["tip"]
  a=ctx.Process(target=race,args=(self.reg,c,*inp,head,q))
  b=ctx.Process(target=race,args=(self.reg,c,*inp,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_RECIPROCAL_MIRROR_CUSTODY_UNPROVEN_HOLD","STALE_535_EXPECTED_TIP_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
