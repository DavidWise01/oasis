import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"511"))
import test_revocation as prior
# Explicitly bind AETHER-506's old generic test_readback fixture to AETHER-505.
import test_inventory as _inventory_fixture
import importlib.util as _ilu
_old_spec=_ilu.spec_from_file_location("aether505_source_fixture",Path(__file__).resolve().parents[1]/"505"/"test_readback.py")
_old_fixture=_ilu.module_from_spec(_old_spec)
sys.modules[_old_spec.name]=_old_fixture
_old_spec.loader.exec_module(_old_fixture)
_inventory_fixture.source_fixtures=_old_fixture
from revocation import scan as scan511
import importlib.util
_spec=importlib.util.spec_from_file_location("aether512_frozen_readback",Path(__file__).with_name("readback.py"))
_mod=importlib.util.module_from_spec(_spec)
sys.modules[_spec.name]=_mod
_spec.loader.exec_module(_mod)
Keeper,Claim,CustodyReadback=_mod.Keeper,_mod.Claim,_mod.CustodyReadback
canonical,digest,ZERO,revocation_digest=_mod.canonical,_mod.digest,_mod.ZERO,_mod.revocation_digest

def h(s):return hashlib.sha256(s.encode()).hexdigest()
class ReadbackTests(unittest.TestCase):
 def setUp(self):
  f=prior.RevocationTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.submit()
  self.source=f.path.read_bytes()
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.path=Path(self.temp.name)/"keeper-claims.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.keepers=[]
  for i,key in enumerate(self.keys):
   k=Keeper("keeper-"+str(i),"claimed-domain-"+str(i),
     key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.keepers.append(dataclasses.replace(k,enrollment_sha256=k.enrollment()))
  self.r=self.open()
 def open(self):
  return CustodyReadback(self.path,self.keepers,self.f.f.f.operators,self.f.anchor,
    original_sha256=self.f.registry.original,frozen_sha256=self.f.registry.frozen)
 def claim(self,i=0,n=1,source=None,**changes):
  if source is None:source=self.source
  count,head,revoked,*_=scan511(source,self.f.f.f.operators,self.f.anchor,
    self.f.registry.original,self.f.registry.frozen)
  k=self.keepers[i]
  c=Claim(k.identity,"epoch-"+str(i)+"-"+str(n)+"-abcdefgh",
    "nonce-"+str(i)+"-"+str(n)+"-abcdefghijklmnopqrst",
    hashlib.sha256(source).hexdigest(),len(source),count,head,
    revocation_digest(revoked),tuple(sorted(revoked)),self.r.original,self.r.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.keys[i].sign(canonical(c.payload())))
 def pair(self,n=1,copies=None):
  if copies is None:copies=[self.source,self.source]
  return [self.claim(i,n,copies[i]) for i in range(2)]
 def append(self,claims=None,copies=None,n=1):
  if copies is None:copies=[self.source,self.source]
  if claims is None:claims=self.pair(n,copies)
  return self.r.record(claims,copies,expected_head=self.r.inspect()["retained_head"])
 def check(self,x,expected):
  self.assertEqual(x["classification"],expected)
  self.assertEqual(x["authority"],"HOLD")
  self.assertEqual(x["independently_acquired_readbacks"],0)
  self.assertFalse(x["external_custody_verified"])
  self.assertFalse(x["original_444_zip_observed"])
  self.assertEqual(x["accepted_witnesses"],0)
  self.assertFalse(x["recovery_authorized"])
  self.assertFalse(x["historical_repair_authorized"])
  self.assertEqual(len(x["unresolved_evidence_gaps"]),5)
  return x
 def add_source_receipt(self,operator=1,epoch=2,event="CHECKPOINT"):
  self.f.submit(self.f.receipt(operator,epoch,event))
  self.source=self.f.path.read_bytes()
 def test_01_empty(self):self.check(self.r.inspect(),"LOCAL_READBACK_REPLAY_HOLD")
 def test_02_matching_signed_exact_bytes(self):
  x=self.check(self.append(),"SYNTHETIC_KEEPER_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(x["retained_records"],1)
 def test_03_restart(self):
  x=self.append()
  self.check(self.open().inspect(expected_head=x["retained_head"]),"LOCAL_READBACK_REPLAY_HOLD")
 def test_04_new_nonce_same_bytes(self):
  self.append()
  self.assertEqual(self.check(self.append(n=2),"SYNTHETIC_KEEPER_PARITY_CUSTODY_UNPROVEN_HOLD")["retained_records"],2)
 def test_05_replay_same_epoch(self):
  self.append();self.check(self.append(),"CONSUMED_READBACK_CHALLENGE_HOLD")
 def test_06_reused_nonce_different_epoch(self):
  self.append()
  c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim().nonce)
  self.check(self.append(c),"CONSUMED_READBACK_CHALLENGE_HOLD")
 def test_07_replay_after_restart(self):
  self.append();self.r=self.open()
  self.check(self.append(),"CONSUMED_READBACK_CHALLENGE_HOLD")
 def test_08_growing_source_lineage(self):
  self.append();self.add_source_receipt()
  x=self.check(self.append(n=2),"SYNTHETIC_KEEPER_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(x["retained_records"],2)
 def test_09_revocation_inherited(self):
  self.append();self.add_source_receipt(event="REVOKE")
  r=self.check(self.append(n=2),"SYNTHETIC_KEEPER_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["inherited_revocations"],1)
  self.assertEqual(self.open().inspect()["inherited_revocations"],1)
 def test_10_both_operator_keys_revoked(self):
  self.f.submit(self.f.receipt(0,2,"REVOKE"))
  self.f.submit(self.f.receipt(1,3,"REVOKE"))
  self.source=self.f.path.read_bytes()
  r=self.check(self.append(),"SYNTHETIC_KEEPER_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["inherited_revocations"],2)
 def test_11_old_source_after_revocation_refused(self):
  original=self.source
  self.f.submit(self.f.receipt(1,2,"REVOKE"))
  self.source=self.f.path.read_bytes()
  self.append()
  self.check(self.append(self.pair(2,[original,original]),[original,original]),
    "SOURCE_ROLLBACK_OR_REVOKED_IDENTITY_RESURRECTION_HOLD")
 def test_12_old_source_prefix_replaced(self):
  self.append()
  self.f.path.write_bytes(b"")
  self.f.submit(self.f.receipt(1,2))
  self.source=self.f.path.read_bytes()
  self.check(self.append(n=2),"HISTORICAL_SIGNED_SOURCE_PREFIX_FORK_HOLD")
 def test_13_two_valid_but_divergent_signed_sources(self):
  old=self.source
  self.add_source_receipt()
  copies=[old,self.source]
  x=self.check(self.append(copies=copies),"PRESERVED_SIGNED_READBACK_FORK_HOLD")
  self.assertEqual(x["retained_forks"],1)
 def test_14_fork_survives_restart(self):
  old=self.source;self.add_source_receipt()
  self.append(copies=[old,self.source])
  self.check(self.open().inspect(),"PRESERVED_SIGNED_READBACK_FORK_HOLD")
 def test_15_fork_survives_matching_followup(self):
  old=self.source;self.add_source_receipt()
  self.append(copies=[old,self.source])
  self.append(n=2)
  self.check(self.open().inspect(),"PRESERVED_SIGNED_READBACK_FORK_HOLD")
 def test_16_wrong_source_digest_signed(self):
  c=self.pair();c[0]=self.claim(source_sha256=h("wrong"))
  self.check(self.append(c),"SIGNED_SOURCE_BYTE_OR_REVOCATION_FORK_HOLD")
 def test_17_wrong_source_length_signed(self):
  c=self.pair();c[0]=self.claim(source_length=3)
  self.check(self.append(c),"SIGNED_SOURCE_BYTE_OR_REVOCATION_FORK_HOLD")
 def test_18_wrong_source_tip_signed(self):
  c=self.pair();c[0]=self.claim(source_head=h("fake"))
  self.check(self.append(c),"SIGNED_SOURCE_BYTE_OR_REVOCATION_FORK_HOLD")
 def test_19_wrong_revocation_fingerprint(self):
  c=self.pair();c[0]=self.claim(revocation_fingerprint=h("wrong"))
  self.check(self.append(c),"TWO_VALID_SIGNED_KEEPER_RECEIPTS_REQUIRED_HOLD")
 def test_20_invented_revocation_identity(self):
  c=self.pair();c[0]=self.claim(revocation_identities=("nonexistent",),
    revocation_fingerprint=revocation_digest(("nonexistent",)))
  self.check(self.append(c),"SIGNED_SOURCE_BYTE_OR_REVOCATION_FORK_HOLD")
 def test_21_bad_keeper_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"forged")
  self.check(self.append(c),"TWO_VALID_SIGNED_KEEPER_RECEIPTS_REQUIRED_HOLD")
 def test_22_original_archive_substitution(self):
  c=self.pair();c[0]=self.claim(original_sha256=h("other"))
  self.check(self.append(c),"TWO_VALID_SIGNED_KEEPER_RECEIPTS_REQUIRED_HOLD")
 def test_23_missing_second_keeper(self):
  self.check(self.append([self.claim(),self.claim()]),"TWO_SEPARATE_KEEPER_IDENTITIES_REQUIRED_HOLD")
 def test_24_reenrolled_original_operator_denied(self):
  k=dataclasses.replace(self.keepers[0],identity=self.f.f.f.operators[0].identity,enrollment_sha256="")
  k=dataclasses.replace(k,enrollment_sha256=k.enrollment())
  with self.assertRaises(ValueError):
   CustodyReadback(self.path,[k,self.keepers[1]],self.f.f.f.operators,self.f.anchor,
    original_sha256=self.r.original,frozen_sha256=self.r.frozen)
 def test_25_cloned_keeper_key_denied(self):
  k=dataclasses.replace(self.keepers[1],public_key=self.keepers[0].public_key,enrollment_sha256="")
  k=dataclasses.replace(k,enrollment_sha256=k.enrollment())
  with self.assertRaises(ValueError):
   CustodyReadback(self.path,[self.keepers[0],k],self.f.f.f.operators,self.f.anchor,
    original_sha256=self.r.original,frozen_sha256=self.r.frozen)
 def test_26_corrupted_source(self):
  self.check(self.append(claims=self.pair(),copies=[self.source,b"corrupt\n"]),"CORRUPTED_SIGNED_SOURCE_HISTORY_HOLD")
 def test_27_truncated_source(self):
  self.check(self.append(claims=self.pair(),copies=[self.source,self.source[:-1]]),"CORRUPTED_SIGNED_SOURCE_HISTORY_HOLD")
 def test_28_stale_expected_tip(self):
  self.append()
  self.check(self.r.record(self.pair(2),[self.source,self.source],expected_head=ZERO),
   "EXPECTED_READBACK_HEAD_FORK_HOLD")
 def test_29_missing_expected_tip(self):
  self.check(self.r.record(self.pair(),[self.source,self.source],expected_head=None),
   "EXPECTED_READBACK_HEAD_REQUIRED_HOLD")
 def test_30_truncated_local_record(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_READBACK_LEDGER_HOLD")
 def test_31_corrupted_local_record(self):
  self.path.write_bytes(b"not-json\n")
  self.check(self.open().inspect(),"CORRUPTED_READBACK_LEDGER_HOLD")
 def test_32_altered_event_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h("fake")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"READBACK_DIGEST_FORK_HOLD")
 def test_33_no_historical_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.r.record(self.pair(),[self.source,self.source],expected_head=ZERO),
   "CORRUPTED_READBACK_LEDGER_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_34_unavailable_storage(self):
  d=CustodyReadback(self.path.parent/"missing"/"ledger",self.keepers,self.f.f.f.operators,
   self.f.anchor,original_sha256=self.r.original,frozen_sha256=self.r.frozen)
  self.check(d.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_35_deterministic_reopen(self):
  self.append();self.assertEqual(self.open().inspect(),self.r.inspect())
if __name__=="__main__":unittest.main()
