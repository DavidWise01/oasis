import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"529"))
import test_channel529 as predecessor
from bootstrap530 import Witness,BootstrapLedger,source_state,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,inputs,head,q):q.put(reg.consume(claims,*inputs,expected_head=head)["classification"])
class BootstrapTests(unittest.TestCase):
 def setUp(self):
  f=predecessor.ChannelTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.archive=b"SYNTHETIC 530 ARCHIVE; NOT THE ORIGINAL"
  self.anchor=b"SYNTHETIC EXTERNAL RETENTION CLAIM"
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"bootstrap.jsonl";self.reg=self.open()
 def open(self):
  return BootstrapLedger(self.path,self.f.reg.ops,
   pinned_root_hashes=self.f.reg.pins,original_zip_pin=self.f.reg.original,
   frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,archives=None,anchors=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.archive,self.archive] if archives is None else archives,
   [self.anchor,self.anchor] if anchors is None else anchors)
 def claim(self,i=0,epoch=1,source=None,archive=None,anchor=None,**changes):
  if source is None:source=self.source
  if archive is None:archive=self.archive
  if anchor is None:anchor=self.anchor
  sha,n,tip,disputes=source_state(source,self.reg.ops,self.reg.pins,self.reg.original,self.reg.frozen)
  w=Witness(self.reg.ops[i].identity,"https://claimed-"+str(i)+".example/retention",
   epoch,"challenge-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
   self.reg.inspect()["head"],sha,n,tip,disputes,h(archive),len(archive),
   h(anchor),len(anchor),self.reg.pin,self.reg.original,self.reg.frozen,b"")
  w=dataclasses.replace(w,**changes)
  return dataclasses.replace(w,signature=self.f.p.p.p.f.f.keys[i].sign(canonical(w.payload())))
 def pair(self,epoch=1,inputs=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,*[x[i] for x in inputs]) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs)
  return self.reg.consume(claims,*inputs,expected_head=self.reg.inspect()["head"])
 def check(self,r,reason):
  self.assertEqual(r["classification"],reason)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["real_network_acquisitions"],0)
  self.assertFalse(r["independent_trust_bootstrap_verified"])
  self.assertFalse(r["remote_highwater_authenticated"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_530_REPLAY_HOLD")
 def test_02_synthetic_source_mirror(self):
  self.check(self.append(),"CALLER_ROOT_BOOTSTRAP_CUSTODY_UNPROVEN_HOLD")
 def test_03_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_530_REPLAY_HOLD")
 def test_04_fresh_epoch(self):
  self.append();self.check(self.append(epoch=2),"CALLER_ROOT_BOOTSTRAP_CUSTODY_UNPROVEN_HOLD")
 def test_05_replay_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_530_CHALLENGE_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_530_CHALLENGE_HOLD")
 def test_07_reused_nonce(self):
  self.append();p=self.pair(2);p[0]=self.claim(0,2,nonce=self.claim().nonce)
  self.check(self.append(p),"REPLAYED_OR_ALIASED_530_CHALLENGE_HOLD")
 def test_08_duplicate_operator(self):
  self.check(self.append([self.claim(),self.claim()]),"530_OPERATOR_ALIAS_HOLD")
 def test_09_duplicate_endpoint(self):
  p=self.pair();p[1]=self.claim(1,claimed_origin=p[0].claimed_origin)
  self.check(self.append(p),"REPLAYED_OR_ALIASED_530_CHALLENGE_HOLD")
 def test_10_forged_signature(self):
  p=self.pair();p[0]=dataclasses.replace(p[0],signature=b"forged")
  self.check(self.append(p),"TWO_SIGNED_530_WITNESSES_REQUIRED_HOLD")
 def test_11_wrong_original_pin(self):
  p=self.pair();p[0]=self.claim(0,original_zip_pin=h(b"wrong"))
  self.check(self.append(p),"TWO_SIGNED_530_WITNESSES_REQUIRED_HOLD")
 def test_12_wrong_enrollment_pin(self):
  p=self.pair();p[0]=self.claim(0,operator_enrollment_pin=h(b"wrong"))
  self.check(self.append(p),"TWO_SIGNED_530_WITNESSES_REQUIRED_HOLD")
 def test_13_wrong_signed_parent(self):
  p=self.pair();p[0]=self.claim(0,previous_head=h(b"wrong"))
  self.check(self.append(p),"SIGNED_530_PARENT_FORK_HOLD")
 def test_14_stale_expected_head(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_head=ZERO),"STALE_530_HEAD_HOLD")
 def test_15_missing_expected_head(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_head=None),"530_EXPECTED_HEAD_REQUIRED_HOLD")
 def test_16_source_sha_fork(self):
  p=self.pair();p[0]=self.claim(0,source_sha256=h(b"wrong"))
  self.check(self.append(p),"SIGNED_530_BYTE_FORK_HOLD")
 def test_17_source_count_fork(self):
  p=self.pair();p[0]=self.claim(0,source_count=3)
  self.check(self.append(p),"SIGNED_530_BYTE_FORK_HOLD")
 def test_18_archive_sha_fork(self):
  p=self.pair();p[0]=self.claim(0,archive_sha256=h(b"wrong"))
  self.check(self.append(p),"SIGNED_530_BYTE_FORK_HOLD")
 def test_19_anchor_sha_fork(self):
  p=self.pair();p[0]=self.claim(0,claimed_anchor_sha256=h(b"wrong"))
  self.check(self.append(p),"SIGNED_530_BYTE_FORK_HOLD")
 def test_20_archive_disagreement(self):
  inp=self.inputs(archives=[self.archive,b"OTHER SYNTHETIC ARCHIVE"])
  self.check(self.append(inputs=inp),"RETAINED_530_DISPUTE_HOLD")
 def test_21_anchor_disagreement(self):
  inp=self.inputs(anchors=[self.anchor,b"OTHER SYNTHETIC ANCHOR"])
  self.check(self.append(inputs=inp),"RETAINED_530_DISPUTE_HOLD")
 def test_22_dispute_survives_restart(self):
  inp=self.inputs(anchors=[self.anchor,b"OTHER SYNTHETIC ANCHOR"])
  self.append(inputs=inp);self.check(self.open().inspect(),"RETAINED_530_DISPUTE_HOLD")
 def test_23_dispute_survives_later_match(self):
  inp=self.inputs(anchors=[self.anchor,b"OTHER SYNTHETIC ANCHOR"])
  self.append(inputs=inp);self.append(epoch=2)
  self.check(self.reg.inspect(),"RETAINED_530_DISPUTE_HOLD")
 def test_24_corrupt_predecessor(self):
  inp=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=inp),"INVALID_SIGNED_529_SOURCE_HOLD")
 def test_25_missing_copy(self):
  inp=list(self.inputs());inp[2]=[self.anchor]
  self.check(self.reg.consume(self.pair(),*inp,expected_head=ZERO),"TWO_530_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_26_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_530_LEDGER_HOLD")
 def test_27_corrupted_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_530_LEDGER_HOLD")
 def test_28_digest_fork(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"bad")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"530_DIGEST_FORK_HOLD")
 def test_29_no_repair(self):
  p=self.pair();inp=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(p,*inp,expected_head=ZERO),"CORRUPTED_530_LEDGER_HOLD")
  self.assertEqual(old,self.path.read_bytes())
 def test_30_missing_storage(self):
  r=BootstrapLedger(self.path.parent/"missing"/"ledger",self.reg.ops,
   pinned_root_hashes=self.reg.pins,original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"530_STORAGE_OR_INPUT_HOLD")
 def test_31_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_32_cross_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  p=self.pair();inp=self.inputs();tip=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,p,inp,tip,q))
  b=ctx.Process(target=race,args=(self.reg,p,inp,tip,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"CALLER_ROOT_BOOTSTRAP_CUSTODY_UNPROVEN_HOLD","STALE_530_HEAD_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
