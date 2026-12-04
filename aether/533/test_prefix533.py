import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"532"))
import test_checkpoint532 as predecessor
from prefix533 import Custodian,PrefixProof,PrefixLedger,source_state,prefix_tip,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,proofs,sources,receipts,head,q):
 q.put(reg.consume(proofs,sources,receipts,expected_head=head)["classification"])
class Prefix533Tests(unittest.TestCase):
 def setUp(self):
  f=predecessor.CheckpointTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.receipt=b"SIMULATED OFFHOST PREFIX; NOT A REMOTE ACQUISITION"
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"prefix533.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.custodians=[]
  for i,key in enumerate(self.keys):
   c=Custodian("custodian-533-"+str(i),"claimed-independent-domain-"+str(i),
    key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.custodians.append(dataclasses.replace(c,enrollment_sha256=c.enrollment()))
  self.reg=self.open()
 def open(self):
  return PrefixLedger(self.path,self.custodians,self.f.admins,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,receipts=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.receipt,self.receipt] if receipts is None else receipts)
 def proof(self,i=0,epoch=1,source=None,receipt=None,prefix_count=None,**changes):
  if source is None:source=self.source
  if receipt is None:receipt=self.receipt
  sha,n,tip,disputes=source_state(source,self.f.admins,self.reg.original,self.reg.frozen)
  if prefix_count is None:prefix_count=n
  p=PrefixProof(self.custodians[i].identity,"https://claimed-"+str(i)+".example/prefix",
   epoch,"nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
   self.reg.inspect()["head"],sha,n,tip,disputes,prefix_count,prefix_tip(source,prefix_count),
   h(receipt),len(receipt),self.reg.pin,self.reg.original,self.reg.frozen,b"")
  p=dataclasses.replace(p,**changes)
  return dataclasses.replace(p,signature=self.keys[i].sign(canonical(p.payload())))
 def pair(self,epoch=1,inputs=None,prefix_count=None):
  if inputs is None:inputs=self.inputs()
  return [self.proof(i,epoch,inputs[0][i],inputs[1][i],prefix_count) for i in range(2)]
 def append(self,proofs=None,inputs=None,epoch=1,prefix_count=None):
  if inputs is None:inputs=self.inputs()
  if proofs is None:proofs=self.pair(epoch,inputs,prefix_count)
  return self.reg.consume(proofs,*inputs,expected_head=self.reg.inspect()["head"])
 def check(self,r,reason):
  self.assertEqual(r["classification"],reason)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["independent_custodian_enrollments_verified"],0)
  self.assertEqual(r["independently_acquired_prefix_proofs"],0)
  self.assertFalse(r["cross_domain_atomic_finality"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_533_REPLAY_HOLD")
 def test_02_matching_local_signatures(self):
  self.assertEqual(self.check(self.append(),"LOCAL_DUAL_CUSTODIAN_PREFIX_HOLD")["records"],1)
 def test_03_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_533_REPLAY_HOLD")
 def test_04_prefix_highwater(self):
  self.assertEqual(self.append()["retained_prefix_highwater"],1)
 def test_05_new_epoch(self):
  self.append();self.check(self.append(epoch=2),"LOCAL_DUAL_CUSTODIAN_PREFIX_HOLD")
 def test_06_reused_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_533_CHALLENGE_HOLD")
 def test_07_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_533_CHALLENGE_HOLD")
 def test_08_reused_nonce(self):
  self.append();p=self.pair(2);p[0]=self.proof(0,2,nonce=self.proof(0).nonce)
  self.check(self.append(proofs=p),"REPLAYED_OR_ALIASED_533_CHALLENGE_HOLD")
 def test_09_duplicate_custodian(self):
  self.check(self.append(proofs=[self.proof(),self.proof()]),"TWO_533_CUSTODIANS_REQUIRED_HOLD")
 def test_10_duplicate_endpoint(self):
  p=self.pair();p[1]=self.proof(1,origin_claim=p[0].origin_claim)
  self.check(self.append(proofs=p),"REPLAYED_OR_ALIASED_533_CHALLENGE_HOLD")
 def test_11_bad_signature(self):
  p=self.pair();p[0]=dataclasses.replace(p[0],signature=b"bad")
  self.check(self.append(proofs=p),"TWO_SIGNED_533_PROOFS_REQUIRED_HOLD")
 def test_12_wrong_original_pin(self):
  p=self.pair();p[0]=self.proof(0,original_zip_pin=h(b"wrong"))
  self.check(self.append(proofs=p),"TWO_SIGNED_533_PROOFS_REQUIRED_HOLD")
 def test_13_wrong_enrollment_pin(self):
  p=self.pair();p[0]=self.proof(0,enrollment_pin=h(b"wrong"))
  self.check(self.append(proofs=p),"TWO_SIGNED_533_PROOFS_REQUIRED_HOLD")
 def test_14_signed_parent_fork(self):
  p=self.pair();p[0]=self.proof(0,parent=h(b"wrong"))
  self.check(self.append(proofs=p),"SIGNED_533_PARENT_FORK_HOLD")
 def test_15_stale_head(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_head=ZERO),"STALE_533_EXPECTED_HEAD_HOLD")
 def test_16_missing_expected_head(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_head=None),"EXPECTED_533_HEAD_REQUIRED_HOLD")
 def test_17_source_sha_mismatch(self):
  p=self.pair();p[0]=self.proof(0,source_sha256=h(b"wrong"))
  self.check(self.append(proofs=p),"SIGNED_533_EVIDENCE_FORK_HOLD")
 def test_18_prefix_sha_mismatch(self):
  p=self.pair();p[0]=self.proof(0,prefix_sha256=h(b"wrong"))
  self.check(self.append(proofs=p),"SIGNED_533_PREFIX_FORK_HOLD")
 def test_19_receipt_sha_mismatch(self):
  p=self.pair();p[0]=self.proof(0,receipt_sha256=h(b"wrong"))
  self.check(self.append(proofs=p),"SIGNED_533_EVIDENCE_FORK_HOLD")
 def test_20_divergent_receipt_claim(self):
  inp=self.inputs(receipts=[self.receipt,b"SECOND LOCAL RETENTION CLAIM"])
  self.check(self.append(inputs=inp),"RETAINED_533_DISPUTE_HOLD")
 def test_21_dispute_restart(self):
  self.append(inputs=self.inputs(receipts=[self.receipt,b"SECOND LOCAL CLAIM"]))
  self.check(self.open().inspect(),"RETAINED_533_DISPUTE_HOLD")
 def test_22_dispute_later_mirror(self):
  self.append(inputs=self.inputs(receipts=[self.receipt,b"SECOND LOCAL CLAIM"]))
  self.append(epoch=2)
  self.check(self.reg.inspect(),"RETAINED_533_DISPUTE_HOLD")
 def test_23_source_growth_prefix(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"LOCAL_DUAL_CUSTODIAN_PREFIX_HOLD")
 def test_24_old_source_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append();inp=self.inputs(sources=[old,old])
  self.check(self.append(proofs=self.pair(2,inp),inputs=inp),"533_HISTORICAL_PREFIX_ROLLBACK_HOLD")
 def test_25_corrupt_532_source(self):
  inp=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(proofs=self.pair(),inputs=inp),"INVALID_SIGNED_532_ANCESTRY_HOLD")
 def test_26_missing_evidence(self):
  inp=list(self.inputs());inp[1]=[self.receipt]
  self.check(self.reg.consume(self.pair(),*inp,expected_head=ZERO),"TWO_EXACT_533_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_27_torn_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_533_LEDGER_HOLD")
 def test_28_corrupt_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_533_LEDGER_HOLD")
 def test_29_tamper_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"tamper")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"533_DIGEST_FORK_HOLD")
 def test_30_no_historical_repair(self):
  p=self.pair();inp=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(p,*inp,expected_head=ZERO),"CORRUPTED_533_LEDGER_HOLD")
  self.assertEqual(old,self.path.read_bytes())
 def test_31_missing_storage(self):
  r=PrefixLedger(self.path.parent/"missing"/"ledger",self.custodians,self.f.admins,
   original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"533_STORAGE_OR_INPUT_HOLD")
 def test_32_cloned_custodian_key(self):
  c=dataclasses.replace(self.custodians[1],public_key=self.custodians[0].public_key,enrollment_sha256="")
  c=dataclasses.replace(c,enrollment_sha256=c.enrollment())
  with self.assertRaises(ValueError):
   PrefixLedger(self.path,[self.custodians[0],c],self.f.admins,
    original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_33_restart_determinism(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_34_two_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  p=self.pair();inp=self.inputs();head=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,p,*inp,head,q))
  b=ctx.Process(target=race,args=(self.reg,p,*inp,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_DUAL_CUSTODIAN_PREFIX_HOLD","STALE_533_EXPECTED_HEAD_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
