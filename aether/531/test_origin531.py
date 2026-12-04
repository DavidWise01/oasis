import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"530"))
import test_bootstrap530 as predecessor
from origin531 import OriginReceipt,OriginLedger,source_state,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,inputs,head,q):
 q.put(reg.consume(claims,*inputs,expected_head=head)["classification"])
class OriginTests(unittest.TestCase):
 def setUp(self):
  f=predecessor.BootstrapTests("test_01_empty")
  f.setUp();self.addCleanup(f.doCleanups);self.f=f
  f.append();self.source=f.path.read_bytes()
  self.archive=b"SIMULATED 531 ORIGINAL ARCHIVE CANDIDATE"
  self.bootstrap=b"INJECTED LOCAL TRUST BOOTSTRAP"
  self.highwater=b"INJECTED REMOTE HIGH WATER"
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"origin.jsonl";self.reg=self.open()
 def open(self):
  return OriginLedger(self.path,self.f.reg.ops,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,archives=None,bootstraps=None,highwaters=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.archive,self.archive] if archives is None else archives,
   [self.bootstrap,self.bootstrap] if bootstraps is None else bootstraps,
   [self.highwater,self.highwater] if highwaters is None else highwaters)
 def claim(self,i=0,epoch=1,source=None,archive=None,bootstrap=None,highwater=None,**changes):
  if source is None:source=self.source
  if archive is None:archive=self.archive
  if bootstrap is None:bootstrap=self.bootstrap
  if highwater is None:highwater=self.highwater
  sha,n,tip,disputes=source_state(source,self.reg.ops,self.reg.pin,self.reg.original,self.reg.frozen)
  r=OriginReceipt(self.reg.ops[i].identity,"https://claimed-"+str(i)+".example/original",
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
   self.reg.inspect()["head"],sha,n,tip,disputes,h(archive),len(archive),
   h(bootstrap),len(bootstrap),h(highwater),len(highwater),
   self.reg.pin,self.reg.original,self.reg.frozen,b"")
  r=dataclasses.replace(r,**changes)
  return dataclasses.replace(r,signature=self.f.f.p.p.p.f.f.keys[i].sign(canonical(r.payload())))
 def pair(self,epoch=1,inputs=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,*[v[i] for v in inputs]) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs)
  return self.reg.consume(claims,*inputs,expected_head=self.reg.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["independent_remote_origin_attestations"],0)
  self.assertFalse(r["independent_trust_bootstrap"])
  self.assertFalse(r["cross_domain_finality_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_531_REPLAY_HOLD")
 def test_02_signed_mirror_no_authority(self):
  self.assertEqual(self.check(self.append(),"LOCAL_ORIGIN_MIRROR_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_531_REPLAY_HOLD")
 def test_04_fresh_epoch(self):
  self.append();self.check(self.append(epoch=2),"LOCAL_ORIGIN_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_05_repeated_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_531_CHALLENGE_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_531_CHALLENGE_HOLD")
 def test_07_reused_nonce(self):
  self.append();p=self.pair(2);p[0]=self.claim(0,2,nonce=self.claim().nonce)
  self.check(self.append(p),"REPLAYED_OR_ALIASED_531_CHALLENGE_HOLD")
 def test_08_replayed_after_restart(self):
  self.append();self.reg=self.open()
  self.check(self.append(),"REPLAYED_OR_ALIASED_531_CHALLENGE_HOLD")
 def test_09_alias_identity(self):
  self.check(self.append([self.claim(),self.claim()]),"531_OPERATOR_ALIAS_HOLD")
 def test_10_alias_domain(self):
  p=self.pair();p[1]=self.claim(1,domain_claim=p[0].domain_claim)
  self.check(self.append(p),"REPLAYED_OR_ALIASED_531_CHALLENGE_HOLD")
 def test_11_bad_signature(self):
  p=self.pair();p[0]=dataclasses.replace(p[0],signature=b"bad")
  self.check(self.append(p),"TWO_SIGNED_531_RECEIPTS_REQUIRED_HOLD")
 def test_12_wrong_operator_pin(self):
  p=self.pair();p[0]=self.claim(0,operator_pin=h(b"bad"))
  self.check(self.append(p),"TWO_SIGNED_531_RECEIPTS_REQUIRED_HOLD")
 def test_13_wrong_original_pin(self):
  p=self.pair();p[0]=self.claim(0,original_pin=h(b"bad"))
  self.check(self.append(p),"TWO_SIGNED_531_RECEIPTS_REQUIRED_HOLD")
 def test_14_wrong_parent(self):
  p=self.pair();p[0]=self.claim(0,parent=h(b"bad"))
  self.check(self.append(p),"SIGNED_531_PARENT_FORK_HOLD")
 def test_15_missing_expected_head(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_head=None),"531_EXPECTED_HEAD_REQUIRED_HOLD")
 def test_16_stale_head(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_head=ZERO),"STALE_531_HEAD_HOLD")
 def test_17_wrong_source_sha(self):
  p=self.pair();p[0]=self.claim(0,source_sha256=h(b"bad"))
  self.check(self.append(p),"SIGNED_531_BYTE_FORK_HOLD")
 def test_18_wrong_source_count(self):
  p=self.pair();p[0]=self.claim(0,source_count=3)
  self.check(self.append(p),"SIGNED_531_BYTE_FORK_HOLD")
 def test_19_wrong_archive_sha(self):
  p=self.pair();p[0]=self.claim(0,archive_sha256=h(b"bad"))
  self.check(self.append(p),"SIGNED_531_BYTE_FORK_HOLD")
 def test_20_wrong_bootstrap_sha(self):
  p=self.pair();p[0]=self.claim(0,bootstrap_proof_sha256=h(b"bad"))
  self.check(self.append(p),"SIGNED_531_BYTE_FORK_HOLD")
 def test_21_wrong_highwater_sha(self):
  p=self.pair();p[0]=self.claim(0,highwater_sha256=h(b"bad"))
  self.check(self.append(p),"SIGNED_531_BYTE_FORK_HOLD")
 def test_22_conflicting_archive(self):
  inp=self.inputs(archives=[self.archive,b"OTHER ARCHIVE FIXTURE"])
  self.check(self.append(inputs=inp),"RETAINED_531_DISPUTE_HOLD")
 def test_23_conflicting_bootstrap(self):
  inp=self.inputs(bootstraps=[self.bootstrap,b"OTHER LOCAL CA BOOTSTRAP"])
  self.check(self.append(inputs=inp),"RETAINED_531_DISPUTE_HOLD")
 def test_24_conflicting_highwater(self):
  inp=self.inputs(highwaters=[self.highwater,b"OTHER EXTERNAL CLAIM"])
  self.check(self.append(inputs=inp),"RETAINED_531_DISPUTE_HOLD")
 def test_25_dispute_survives_restart(self):
  inp=self.inputs(highwaters=[self.highwater,b"OTHER CLAIM"])
  self.append(inputs=inp);self.check(self.open().inspect(),"RETAINED_531_DISPUTE_HOLD")
 def test_26_dispute_survives_parity(self):
  inp=self.inputs(highwaters=[self.highwater,b"OTHER CLAIM"])
  self.append(inputs=inp);self.append(epoch=2)
  self.check(self.reg.inspect(),"RETAINED_531_DISPUTE_HOLD")
 def test_27_invalid_history(self):
  inp=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=inp),"INVALID_SIGNED_530_ANCESTRY_HOLD")
 def test_28_missing_evidence(self):
  inp=list(self.inputs());inp[3]=[self.highwater]
  self.check(self.reg.consume(self.pair(),*inp,expected_head=ZERO),"TWO_EXACT_531_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_29_torn_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_531_JOURNAL_HOLD")
 def test_30_corrupt_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_531_JOURNAL_HOLD")
 def test_31_tampered_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"bad")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"531_DIGEST_FORK_HOLD")
 def test_32_no_historical_repair(self):
  p=self.pair();inp=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(p,*inp,expected_head=ZERO),"CORRUPTED_531_JOURNAL_HOLD")
  self.assertEqual(old,self.path.read_bytes())
 def test_33_missing_directory(self):
  other=OriginLedger(self.path.parent/"missing"/"journal",self.reg.ops,
   original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(other.inspect(),"531_STORAGE_OR_INPUT_HOLD")
 def test_34_deterministic_restart(self):
  self.append();self.assertEqual(self.reg.inspect(),self.open().inspect())
 def test_35_cross_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  p=self.pair();inp=self.inputs();tip=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,p,inp,tip,q))
  b=ctx.Process(target=race,args=(self.reg,p,inp,tip,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_ORIGIN_MIRROR_CUSTODY_UNPROVEN_HOLD","STALE_531_HEAD_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
