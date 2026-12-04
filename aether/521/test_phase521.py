import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"520"))
import test_acquisition as upstream
# Resolve 521's local readback separately from historical modules of same name.
import importlib.util
_spec=importlib.util.spec_from_file_location("aether521_readback_impl",Path(__file__).with_name("readback.py"))
_impl=importlib.util.module_from_spec(_spec)
sys.modules[_spec.name]=_impl;_spec.loader.exec_module(_impl)
Keeper,Readback,ReadbackLedger=_impl.Keeper,_impl.Readback,_impl.ReadbackLedger
canonical,ZERO,scan520=_impl.canonical,_impl.ZERO,_impl.scan520
def h(x):return hashlib.sha256(x).hexdigest()
def concurrent_record(reg,claims,sources,archives,expected,queue):
 queue.put(reg.record(claims,sources,archives,expected_head=expected)["classification"])
class Phase521Tests(unittest.TestCase):
 def setUp(self):
  f=upstream.AcquisitionTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append()
  self.source=f.path.read_bytes();self.zip=f.zip
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  self.path=Path(t.name)/"readback.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.keepers=[]
  for i,key in enumerate(self.keys):
   k=Keeper("simulated-external-keeper-"+str(i),"domain-"+str(i)+".example",
      key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.keepers.append(dataclasses.replace(k,enrollment_sha256=k.enrollment()))
  self.reg=self.open()
 def open(self):
  return ReadbackLedger(self.path,self.keepers,self.f.f.f.respondents,
   frozen_sha256=self.f.registry.frozen,claimed_original_zip_sha256=h(self.zip))
 def claim(self,i=0,epoch=1,source=None,archive=None,**changes):
  if source is None:source=self.source
  if archive is None:archive=self.zip
  n,tip,*_=scan520(source,self.f.f.f.respondents,self.reg.frozen)
  c=Readback(self.keepers[i].identity,"https://unverified-"+str(i)+".example/archive",
   epoch,"challenge-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
   self.reg.inspect()["head"],h(source),n,tip,h(archive),len(archive),
   self.reg.original_pin,h(b"caller-held-external-highwater"),self.reg.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,sources=None,archives=None):
  if sources is None:sources=[self.source,self.source]
  if archives is None:archives=[self.zip,self.zip]
  return [self.claim(i,epoch,sources[i],archives[i]) for i in range(2)]
 def append(self,claims=None,sources=None,archives=None,epoch=1):
  if sources is None:sources=[self.source,self.source]
  if archives is None:archives=[self.zip,self.zip]
  if claims is None:claims=self.pair(epoch,sources,archives)
  return self.reg.record(claims,sources,archives,expected_head=self.reg.inspect()["head"])
 def verify(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["independent_remote_readbacks"],0)
  self.assertFalse(r["authenticated_external_control"])
  self.assertFalse(r["historical_444_zip_observed"])
  self.assertFalse(r["independent_anchor_verified"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.verify(self.reg.inspect(),"LOCAL_READBACK_REPLAY_HOLD")
 def test_02_locally_signed_zip_mirror(self):
  x=self.verify(self.append(),"LOCAL_ARCHIVE_MIRROR_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(x["consumed_challenges"],1)
 def test_03_restart(self):
  x=self.append()
  self.verify(self.open().inspect(expected_head=x["head"]),"LOCAL_READBACK_REPLAY_HOLD")
 def test_04_fresh_challenge(self):
  self.append()
  self.assertEqual(self.verify(self.append(epoch=2),"LOCAL_ARCHIVE_MIRROR_CUSTODY_UNPROVEN_HOLD")["consumed_challenges"],2)
 def test_05_replayed_epoch(self):
  self.append()
  self.verify(self.append(),"ALIASED_OR_CONSUMED_READBACK_HOLD")
 def test_06_decreasing_epoch(self):
  self.append(epoch=2)
  self.verify(self.append(epoch=1),"ALIASED_OR_CONSUMED_READBACK_HOLD")
 def test_07_reused_nonce(self):
  self.append();c=self.pair(2)
  c[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.verify(self.append(claims=c),"ALIASED_OR_CONSUMED_READBACK_HOLD")
 def test_08_replayed_after_restart(self):
  self.append();self.reg=self.open()
  self.verify(self.append(),"ALIASED_OR_CONSUMED_READBACK_HOLD")
 def test_09_duplicate_identity(self):
  self.verify(self.append([self.claim(),self.claim()]),"TWO_KEEPER_IDENTITIES_REQUIRED_HOLD")
 def test_10_duplicate_endpoint(self):
  c=self.pair();c[1]=self.claim(1,endpoint_claim=c[0].endpoint_claim)
  self.verify(self.append(c),"ALIASED_OR_CONSUMED_READBACK_HOLD")
 def test_11_corrupted_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"bad")
  self.verify(self.append(c),"TWO_SIGNED_READBACK_CLAIMS_REQUIRED_HOLD")
 def test_12_frozen_pin_substitution(self):
  c=self.pair();c[0]=self.claim(0,frozen_sha256=h(b"wrong"))
  self.verify(self.append(c),"TWO_SIGNED_READBACK_CLAIMS_REQUIRED_HOLD")
 def test_13_original_archive_pin_substitution(self):
  c=self.pair();c[0]=self.claim(0,claimed_historical_original_zip_sha256=h(b"wrong"))
  self.verify(self.append(c),"TWO_SIGNED_READBACK_CLAIMS_REQUIRED_HOLD")
 def test_14_signed_parent_substitution(self):
  c=self.pair();c[0]=self.claim(0,parent=h(b"wrong"))
  self.verify(self.append(c),"SIGNED_PREVIOUS_READBACK_HEAD_FORK_HOLD")
 def test_15_stale_expected_tip(self):
  self.append()
  self.verify(self.reg.record(self.pair(2),[self.source]*2,[self.zip]*2,expected_head=ZERO),
    "EXPECTED_READBACK_HEAD_FORK_HOLD")
 def test_16_missing_expected_tip(self):
  self.verify(self.reg.record(self.pair(),[self.source]*2,[self.zip]*2,expected_head=None),
    "EXPECTED_READBACK_HEAD_REQUIRED_HOLD")
 def test_17_signed_source_hash_substitution(self):
  c=self.pair();c[0]=self.claim(0,acquired_source_sha256=h(b"wrong"))
  self.verify(self.append(c),"SIGNED_READBACK_BYTE_FORK_HOLD")
 def test_18_signed_source_count_substitution(self):
  c=self.pair();c[0]=self.claim(0,source_records=3)
  self.verify(self.append(c),"SIGNED_READBACK_BYTE_FORK_HOLD")
 def test_19_signed_source_tip_substitution(self):
  c=self.pair();c[0]=self.claim(0,source_head=h(b"wrong"))
  self.verify(self.append(c),"SIGNED_READBACK_BYTE_FORK_HOLD")
 def test_20_signed_zip_sha_substitution(self):
  c=self.pair();c[0]=self.claim(0,archive_sha256=h(b"wrong"))
  self.verify(self.append(c),"SIGNED_READBACK_BYTE_FORK_HOLD")
 def test_21_signed_zip_length_substitution(self):
  c=self.pair();c[0]=self.claim(0,archive_length=1)
  self.verify(self.append(c),"SIGNED_READBACK_BYTE_FORK_HOLD")
 def test_22_conflicting_highwater_claims(self):
  c=self.pair();c[0]=self.claim(0,claimed_external_highwater=h(b"different"))
  r=self.verify(self.append(c),"RETAINED_READBACK_CONFLICT_HOLD")
  self.assertEqual(r["retained_conflicts"],1)
 def test_23_conflict_persists_restart(self):
  c=self.pair();c[0]=self.claim(0,claimed_external_highwater=h(b"different"))
  self.append(c);self.verify(self.open().inspect(),"RETAINED_READBACK_CONFLICT_HOLD")
 def test_24_conflict_remains_after_mirror(self):
  c=self.pair();c[0]=self.claim(0,claimed_external_highwater=h(b"different"))
  self.append(c);self.append(epoch=2)
  self.verify(self.open().inspect(),"RETAINED_READBACK_CONFLICT_HOLD")
 def test_25_diverging_archive_copies(self):
  other=upstream.prev.fixture_zip(b"DIFFERENT SYNTHETIC ZIP")
  r=self.verify(self.append(archives=[self.zip,other]),"RETAINED_READBACK_CONFLICT_HOLD")
  self.assertEqual(r["retained_conflicts"],1)
 def test_26_missing_source_copy(self):
  self.verify(self.reg.record(self.pair(),[self.source],[self.zip]*2,expected_head=ZERO),
   "TWO_SOURCE_AND_ARCHIVE_COPIES_REQUIRED_HOLD")
 def test_27_missing_archive_copy(self):
  self.verify(self.reg.record(self.pair(),[self.source]*2,[self.zip],expected_head=ZERO),
   "TWO_SOURCE_AND_ARCHIVE_COPIES_REQUIRED_HOLD")
 def test_28_malformed_zip(self):
  self.verify(self.append(archives=[self.zip,b"garbage"]),"INVALID_BOUNDED_ARCHIVE_HOLD")
 def test_29_corrupted_signed_source(self):
  self.verify(self.append(claims=self.pair(),sources=[self.source,b"bad\n"]),"INVALID_SIGNED_520_ANCESTRY_HOLD")
 def test_30_truncated_signed_source(self):
  self.verify(self.append(claims=self.pair(),sources=[self.source,self.source[:-1]]),"INVALID_SIGNED_520_ANCESTRY_HOLD")
 def test_31_truncated_local_log(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.verify(self.open().inspect(),"TRUNCATED_READBACK_LEDGER_HOLD")
 def test_32_corrupted_local_log(self):
  self.path.write_bytes(b"bad\n")
  self.verify(self.open().inspect(),"CORRUPTED_READBACK_LEDGER_HOLD")
 def test_33_rewritten_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"altered")
  self.path.write_bytes(canonical(r)+b"\n")
  self.verify(self.open().inspect(),"READBACK_DIGEST_FORK_HOLD")
 def test_34_no_historical_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.verify(self.reg.record(self.pair(),[self.source]*2,[self.zip]*2,expected_head=ZERO),
   "CORRUPTED_READBACK_LEDGER_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_35_unavailable_directory(self):
  r=ReadbackLedger(self.path.parent/"missing"/"log",self.keepers,self.f.f.f.respondents,
    frozen_sha256=self.reg.frozen,claimed_original_zip_sha256=self.reg.original_pin)
  self.verify(r.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_36_duplicate_keeper_key(self):
  k=dataclasses.replace(self.keepers[1],public_key=self.keepers[0].public_key,enrollment_sha256="")
  k=dataclasses.replace(k,enrollment_sha256=k.enrollment())
  with self.assertRaises(ValueError):
   ReadbackLedger(self.path,[self.keepers[0],k],self.f.f.f.respondents,
     frozen_sha256=self.reg.frozen,claimed_original_zip_sha256=self.reg.original_pin)
 def test_37_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_38_cross_process_single_challenge_consumption(self):
  # Fork two workers against the same previous head and exact signed evidence.
  # Advisory locking must make only one append succeed.
  ctx=multiprocessing.get_context("fork")
  q=ctx.Queue();claims=self.pair();sources=[self.source]*2;archives=[self.zip]*2
  expected=self.reg.inspect()["head"]
  a=ctx.Process(target=concurrent_record,args=(self.reg,claims,sources,archives,expected,q))
  b=ctx.Process(target=concurrent_record,args=(self.reg,claims,sources,archives,expected,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  outcomes={q.get(timeout=3),q.get(timeout=3)}
  self.assertEqual(outcomes,{"LOCAL_ARCHIVE_MIRROR_CUSTODY_UNPROVEN_HOLD","EXPECTED_READBACK_HEAD_FORK_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
