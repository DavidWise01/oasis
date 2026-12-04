import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"522"))
import test_522 as prior
from collection523 import Collector,Receipt,CollectionLedger,source_state,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,proofs,copies,tip,q):q.put(reg.consume(proofs,copies,expected_tip=tip)["classification"])
class CollectionTests(unittest.TestCase):
 def setUp(self):
  f=prior.HighWaterTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"collector.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.collectors=[]
  for i,k in enumerate(self.keys):
   c=Collector("collector-"+str(i),"claimed-domain-"+str(i),
     k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.collectors.append(dataclasses.replace(c,enrollment_sha256=c.enrollment()))
  self.reg=self.open()
 def open(self):
  return CollectionLedger(self.path,self.collectors,self.f.custodians,
   original_zip_claim=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def proof(self,i=0,epoch=1,source=None,**replace):
  if source is None:source=self.source
  state=source_state(source,self.f.custodians,self.reg.original,self.reg.frozen)
  r=Receipt(self.collectors[i].identity,"https://unverified-"+str(i)+".example/readback",
    epoch,"nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
    self.reg.inspect()["tip"],*state,h(b"claimed independent historic anchor"),
    self.reg.original,self.reg.frozen,b"")
  r=dataclasses.replace(r,**replace)
  return dataclasses.replace(r,signature=self.keys[i].sign(canonical(r.payload())))
 def pair(self,epoch=1,copies=None):
  if copies is None:copies=[self.source,self.source]
  return [self.proof(i,epoch,copies[i]) for i in range(2)]
 def append(self,receipts=None,copies=None,epoch=1):
  if copies is None:copies=[self.source,self.source]
  if receipts is None:receipts=self.pair(epoch,copies)
  return self.reg.consume(receipts,copies,expected_tip=self.reg.inspect()["tip"])
 def check(self,r,label):
  self.assertEqual(r["classification"],label)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["independently_collected_sources"],0)
  self.assertFalse(r["external_operator_control_verified"])
  self.assertFalse(r["offhost_finality_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_COLLECTION_REPLAY_HOLD")
 def test_02_signed_mirror_stays_hold(self):
  self.assertEqual(self.check(self.append(),"SIMULATED_COLLECTION_MIRROR_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart(self):
  r=self.append();self.check(self.open().inspect(expected_tip=r["tip"]),"LOCAL_COLLECTION_REPLAY_HOLD")
 def test_04_fresh_epoch(self):
  self.append();self.assertEqual(self.check(self.append(epoch=2),"SIMULATED_COLLECTION_MIRROR_CUSTODY_UNPROVEN_HOLD")["consumed_challenges"],2)
 def test_05_duplicate_epoch(self):
  self.append();self.check(self.append(),"ALIASED_OR_CONSUMED_COLLECTION_CHALLENGE_HOLD")
 def test_06_older_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"ALIASED_OR_CONSUMED_COLLECTION_CHALLENGE_HOLD")
 def test_07_replayed_nonce(self):
  self.append();p=self.pair(2);p[0]=self.proof(0,2,nonce=self.proof().nonce)
  self.check(self.append(p),"ALIASED_OR_CONSUMED_COLLECTION_CHALLENGE_HOLD")
 def test_08_replayed_after_restart(self):
  self.append();self.reg=self.open()
  self.check(self.append(),"ALIASED_OR_CONSUMED_COLLECTION_CHALLENGE_HOLD")
 def test_09_duplicate_collector(self):
  self.check(self.append([self.proof(),self.proof()]),"TWO_COLLECTOR_IDENTITIES_REQUIRED_HOLD")
 def test_10_endpoint_alias(self):
  p=self.pair();p[1]=self.proof(1,endpoint_claim=p[0].endpoint_claim)
  self.check(self.append(p),"ALIASED_OR_CONSUMED_COLLECTION_CHALLENGE_HOLD")
 def test_11_forged_signature(self):
  p=self.pair();p[0]=dataclasses.replace(p[0],signature=b"wrong")
  self.check(self.append(p),"TWO_SIGNED_COLLECTION_RECEIPTS_REQUIRED_HOLD")
 def test_12_wrong_archive_identity(self):
  p=self.pair();p[0]=self.proof(0,original_zip_claim=h(b"wrong"))
  self.check(self.append(p),"TWO_SIGNED_COLLECTION_RECEIPTS_REQUIRED_HOLD")
 def test_13_wrong_frozen_identity(self):
  p=self.pair();p[0]=self.proof(0,frozen_sha256=h(b"wrong"))
  self.check(self.append(p),"TWO_SIGNED_COLLECTION_RECEIPTS_REQUIRED_HOLD")
 def test_14_parent_fork(self):
  p=self.pair();p[0]=self.proof(0,previous_tip=h(b"wrong"))
  self.check(self.append(p),"SIGNED_COLLECTION_PARENT_FORK_HOLD")
 def test_15_stale_caller_head(self):
  self.append();self.check(self.reg.consume(self.pair(2),[self.source]*2,expected_tip=ZERO),
    "EXPECTED_COLLECTION_TIP_FORK_HOLD")
 def test_16_missing_expected_head(self):
  self.check(self.reg.consume(self.pair(),[self.source]*2,expected_tip=None),
    "EXPECTED_COLLECTION_TIP_REQUIRED_HOLD")
 def test_17_wrong_source_digest(self):
  p=self.pair();p[0]=self.proof(0,source_sha256=h(b"wrong"))
  self.check(self.append(p),"SIGNED_COLLECTION_SOURCE_FORK_HOLD")
 def test_18_wrong_source_length(self):
  p=self.pair();p[0]=self.proof(0,source_length=1)
  self.check(self.append(p),"SIGNED_COLLECTION_SOURCE_FORK_HOLD")
 def test_19_wrong_source_count(self):
  p=self.pair();p[0]=self.proof(0,source_count=3)
  self.check(self.append(p),"SIGNED_COLLECTION_SOURCE_FORK_HOLD")
 def test_20_wrong_source_head(self):
  p=self.pair();p[0]=self.proof(0,source_tip=h(b"wrong"))
  self.check(self.append(p),"SIGNED_COLLECTION_SOURCE_FORK_HOLD")
 def test_21_claimed_anchor_dispute(self):
  p=self.pair();p[0]=self.proof(0,historical_anchor_claim=h(b"other"))
  self.assertEqual(self.check(self.append(p),"RETAINED_COLLECTION_DISPUTE_HOLD")["retained_disputes"],1)
 def test_22_dispute_restart(self):
  p=self.pair();p[0]=self.proof(0,historical_anchor_claim=h(b"other"))
  self.append(p);self.check(self.open().inspect(),"RETAINED_COLLECTION_DISPUTE_HOLD")
 def test_23_dispute_survives_new_mirror(self):
  p=self.pair();p[0]=self.proof(0,historical_anchor_claim=h(b"other"))
  self.append(p);self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_COLLECTION_DISPUTE_HOLD")
 def test_24_source_growth(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"SIMULATED_COLLECTION_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_25_old_population_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append()
  self.check(self.append(self.pair(2,[old,old]),[old,old]),"COLLECTION_SOURCE_ROLLBACK_HOLD")
 def test_26_corrupt_source(self):
  self.check(self.append(self.pair(),[self.source,b"bad\n"]),"INVALID_522_SIGNED_SOURCE_HOLD")
 def test_27_truncated_source(self):
  self.check(self.append(self.pair(),[self.source,self.source[:-1]]),"INVALID_522_SIGNED_SOURCE_HOLD")
 def test_28_missing_copy(self):
  self.check(self.reg.consume(self.pair(),[self.source],expected_tip=ZERO),
    "TWO_EXACT_COLLECTION_SOURCES_REQUIRED_HOLD")
 def test_29_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_COLLECTION_JOURNAL_HOLD")
 def test_30_corrupt_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_COLLECTION_JOURNAL_HOLD")
 def test_31_changed_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"other")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"COLLECTION_DIGEST_FORK_HOLD")
 def test_32_nonrepair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.reg.consume(self.pair(),[self.source]*2,expected_tip=ZERO),"CORRUPTED_COLLECTION_JOURNAL_HOLD")
  self.assertEqual(before,self.path.read_bytes())
 def test_33_missing_directory(self):
  x=CollectionLedger(self.path.parent/"missing"/"journal",self.collectors,self.f.custodians,
    original_zip_claim=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(x.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_34_cloned_collector_key(self):
  c=dataclasses.replace(self.collectors[1],public_key=self.collectors[0].public_key,enrollment_sha256="")
  c=dataclasses.replace(c,enrollment_sha256=c.enrollment())
  with self.assertRaises(ValueError):
   CollectionLedger(self.path,[self.collectors[0],c],self.f.custodians,
    original_zip_claim=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_35_prior_custodian_identity_reenrolled(self):
  c=dataclasses.replace(self.collectors[0],identity=self.f.custodians[0].identity,enrollment_sha256="")
  c=dataclasses.replace(c,enrollment_sha256=c.enrollment())
  with self.assertRaises(ValueError):
   CollectionLedger(self.path,[c,self.collectors[1]],self.f.custodians,
    original_zip_claim=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_36_reopen_determinism(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_37_two_process_challenge_once(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  p=self.pair();copies=[self.source]*2;tip=self.reg.inspect()["tip"]
  a=ctx.Process(target=race,args=(self.reg,p,copies,tip,q))
  b=ctx.Process(target=race,args=(self.reg,p,copies,tip,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
    {"SIMULATED_COLLECTION_MIRROR_CUSTODY_UNPROVEN_HOLD","EXPECTED_COLLECTION_TIP_FORK_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
