import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"533"))
import test_prefix533 as predecessor
from enrollment534 import EnrollmentReadback,EnrollmentLedger,source_state,prefix_at,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,inputs,head,q):
 q.put(reg.consume(claims,*inputs,expected_tip=head)["classification"])
class EnrollmentTests(unittest.TestCase):
 def setUp(self):
  f=predecessor.Prefix533Tests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.enrollment=b"SYNTHETIC OFFHOST CUSTODIAN ENROLLMENT"
  self.readback=b"SYNTHETIC CROSS DOMAIN HIGHWATER READBACK"
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"enrollment.jsonl";self.reg=self.open()
 def open(self):
  return EnrollmentLedger(self.path,self.f.custodians,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,enrollments=None,readbacks=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.enrollment,self.enrollment] if enrollments is None else enrollments,
   [self.readback,self.readback] if readbacks is None else readbacks)
 def claim(self,i=0,epoch=1,source=None,enrollment=None,readback=None,prefix_count=None,**changes):
  if source is None:source=self.source
  if enrollment is None:enrollment=self.enrollment
  if readback is None:readback=self.readback
  sha,n,tip,disputes=source_state(source,self.reg.custodians,self.reg.pin,self.reg.original,self.reg.frozen)
  if prefix_count is None:prefix_count=n
  r=EnrollmentReadback(self.reg.custodians[i].identity,
   self.reg.custodians[i].domain_claim,epoch,
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",self.reg.inspect()["tip"],self.reg.pin,
   sha,n,tip,disputes,prefix_count,prefix_at(source,prefix_count),
   h(enrollment),len(enrollment),h(readback),len(readback),
   self.reg.original,self.reg.frozen,b"")
  r=dataclasses.replace(r,**changes)
  return dataclasses.replace(r,signature=self.f.keys[i].sign(canonical(r.payload())))
 def pair(self,epoch=1,inputs=None,prefix_count=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,*[x[i] for x in inputs],prefix_count=prefix_count) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1,prefix_count=None):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs,prefix_count)
  return self.reg.consume(claims,*inputs,expected_tip=self.reg.inspect()["tip"])
 def check(self,r,reason):
  self.assertEqual(r["classification"],reason)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["independent_enrollment_receipts"],0)
  self.assertEqual(r["external_highwater_readbacks"],0)
  self.assertFalse(r["cross_domain_finality_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_534_REPLAY_HOLD")
 def test_02_local_mirror(self):
  self.check(self.append(),"LOCAL_ENROLLMENT_READBACK_CUSTODY_UNPROVEN_HOLD")
 def test_03_highwater(self):
  self.assertEqual(self.append()["retained_prefix_highwater"],1)
 def test_04_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_534_REPLAY_HOLD")
 def test_05_new_epoch(self):
  self.append();self.check(self.append(epoch=2),"LOCAL_ENROLLMENT_READBACK_CUSTODY_UNPROVEN_HOLD")
 def test_06_epoch_replay(self):
  self.append();self.check(self.append(),"REPLAYED_534_CHALLENGE_HOLD")
 def test_07_epoch_reversal(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_534_CHALLENGE_HOLD")
 def test_08_nonce_replay(self):
  self.append();p=self.pair(2);p[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(claims=p),"REPLAYED_534_CHALLENGE_HOLD")
 def test_09_wrong_custodian(self):
  self.check(self.append(claims=[self.claim(),self.claim()]),"534_CUSTODIAN_ALIAS_HOLD")
 def test_10_wrong_domain(self):
  p=self.pair();p[0]=self.claim(0,claimed_domain="other-domain")
  self.check(self.append(claims=p),"TWO_SIGNED_534_READBACKS_REQUIRED_HOLD")
 def test_11_invalid_signature(self):
  p=self.pair();p[0]=dataclasses.replace(p[0],signature=b"forged")
  self.check(self.append(claims=p),"TWO_SIGNED_534_READBACKS_REQUIRED_HOLD")
 def test_12_wrong_enrollment_pin(self):
  p=self.pair();p[0]=self.claim(0,enrollment_pin=h(b"wrong"))
  self.check(self.append(claims=p),"TWO_SIGNED_534_READBACKS_REQUIRED_HOLD")
 def test_13_wrong_archive_pin(self):
  p=self.pair();p[0]=self.claim(0,historical_zip_pin=h(b"wrong"))
  self.check(self.append(claims=p),"TWO_SIGNED_534_READBACKS_REQUIRED_HOLD")
 def test_14_wrong_parent(self):
  p=self.pair();p[0]=self.claim(0,parent=h(b"wrong"))
  self.check(self.append(claims=p),"SIGNED_534_PARENT_FORK_HOLD")
 def test_15_missing_expected_tip(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_tip=None),"534_EXPECTED_TIP_REQUIRED_HOLD")
 def test_16_stale_expected_tip(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_tip=ZERO),"STALE_534_EXPECTED_TIP_HOLD")
 def test_17_wrong_source_hash(self):
  p=self.pair();p[0]=self.claim(0,source_sha256=h(b"wrong"))
  self.check(self.append(claims=p),"SIGNED_534_EVIDENCE_MISMATCH_HOLD")
 def test_18_wrong_source_count(self):
  p=self.pair();p[0]=self.claim(0,source_count=3)
  self.check(self.append(claims=p),"SIGNED_534_EVIDENCE_MISMATCH_HOLD")
 def test_19_wrong_prefix(self):
  p=self.pair();p[0]=self.claim(0,prefix_tip=h(b"wrong"))
  self.check(self.append(claims=p),"SIGNED_534_PREFIX_FORK_HOLD")
 def test_20_wrong_enrollment_receipt_hash(self):
  p=self.pair();p[0]=self.claim(0,enrollment_receipt_sha256=h(b"wrong"))
  self.check(self.append(claims=p),"SIGNED_534_EVIDENCE_MISMATCH_HOLD")
 def test_21_wrong_readback_hash(self):
  p=self.pair();p[0]=self.claim(0,remote_readback_sha256=h(b"wrong"))
  self.check(self.append(claims=p),"SIGNED_534_EVIDENCE_MISMATCH_HOLD")
 def test_22_enrollment_dispute(self):
  inp=self.inputs(enrollments=[self.enrollment,b"OTHER LOCALLY GENERATED ENROLLMENT"])
  self.check(self.append(inputs=inp),"RETAINED_534_DISPUTE_HOLD")
 def test_23_readback_dispute(self):
  inp=self.inputs(readbacks=[self.readback,b"OTHER CLAIMED HIGHWATER"])
  self.check(self.append(inputs=inp),"RETAINED_534_DISPUTE_HOLD")
 def test_24_dispute_survives_restart(self):
  self.append(inputs=self.inputs(readbacks=[self.readback,b"OTHER HIGHWATER"]))
  self.check(self.open().inspect(),"RETAINED_534_DISPUTE_HOLD")
 def test_25_dispute_survives_mirror(self):
  self.append(inputs=self.inputs(readbacks=[self.readback,b"OTHER HIGHWATER"]))
  self.append(epoch=2);self.check(self.reg.inspect(),"RETAINED_534_DISPUTE_HOLD")
 def test_26_source_growth_prefix(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"LOCAL_ENROLLMENT_READBACK_CUSTODY_UNPROVEN_HOLD")
 def test_27_source_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append();inp=self.inputs(sources=[old,old])
  self.check(self.append(claims=self.pair(2,inp),inputs=inp),"534_HISTORICAL_PREFIX_ROLLBACK_HOLD")
 def test_28_corrupted_predecessor(self):
  inp=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=inp),"INVALID_SIGNED_533_ANCESTRY_HOLD")
 def test_29_missing_readback(self):
  inp=list(self.inputs());inp[2]=[self.readback]
  self.check(self.reg.consume(self.pair(),*inp,expected_tip=ZERO),"TWO_EXACT_534_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_30_torn_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_534_JOURNAL_HOLD")
 def test_31_corrupt_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_534_JOURNAL_HOLD")
 def test_32_digest_tamper(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"changed")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"534_DIGEST_FORK_HOLD")
 def test_33_no_repair(self):
  claims=self.pair();inp=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(claims,*inp,expected_tip=ZERO),"CORRUPTED_534_JOURNAL_HOLD")
  self.assertEqual(old,self.path.read_bytes())
 def test_34_missing_storage(self):
  other=EnrollmentLedger(self.path.parent/"missing"/"ledger",self.reg.custodians,
   original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(other.inspect(),"534_STORAGE_OR_INPUT_HOLD")
 def test_35_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_36_cross_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  claims=self.pair();inp=self.inputs();head=self.reg.inspect()["tip"]
  a=ctx.Process(target=race,args=(self.reg,claims,inp,head,q))
  b=ctx.Process(target=race,args=(self.reg,claims,inp,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_ENROLLMENT_READBACK_CUSTODY_UNPROVEN_HOLD","STALE_534_EXPECTED_TIP_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
