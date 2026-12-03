import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"505"))
import test_readback as source_fixtures
from inventory import Inventory,Attestor,Checkpoint,canonical,hashobj,ZERO

def h(x):return hashlib.sha256(x.encode()).hexdigest()
class InventoryCases(unittest.TestCase):
 def setUp(self):
  fixture=source_fixtures.Checks("test_01_empty");fixture.setUp();self.addCleanup(fixture.doCleanups)
  self.fixture=fixture;fixture.commit()
  self.source_bytes=fixture.path.read_bytes()
  self.original=fixture.registry.original;self.frozen=fixture.registry.frozen
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.path=Path(self.temp.name)/"inventory.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.attestors=[]
  for i,key in enumerate(self.keys):
   a=Attestor("attestor-"+str(i),"retainer-"+str(i)+".example","key-"+str(i),
    key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.attestors.append(dataclasses.replace(a,enrollment_sha256=a.digest()))
  self.inventory=self.open()
 def open(self):return Inventory(self.path,self.fixture.sources,self.attestors,
   artifact_id=15633242795,original_sha256=self.original,frozen_sha256=self.frozen)
 def claims(self,round_no=1,*,source=None):
  if source is None:source=self.source_bytes
  rows=source.splitlines();tip=json.loads(rows[-1])["digest"]
  from readback import replay
  count,_,forks,_,_=replay(source,self.fixture.sources,self.original,self.frozen)
  claims=[]
  for i,key in enumerate(self.keys):
   a=self.attestors[i]
   c=Checkpoint(a.identity,a.domain,a.key_id,
     "epoch-"+str(i)+"-"+str(round_no)+"-abcdefghijkl",
     "nonce-"+str(i)+"-"+str(round_no)+"-abcdefghijklmnopqrst",15633242795,
     self.original,self.frozen,tip,count,forks,hashlib.sha256(source).hexdigest(),b"")
   claims.append(dataclasses.replace(c,signature=key.sign(canonical(c.payload()))))
  return claims
 def append(self,claims=None,source=None):
  if source is None:source=self.source_bytes
  return self.inventory.append(self.claims(source=source) if claims is None else claims,
   source,expected_tip=self.inventory.inspect()["inventory_tip"])
 def check(self,r,expected):
  self.assertEqual(r["classification"],expected)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["independent_historical_anchor_verified"])
  self.assertEqual(r["independently_operated_custodians"],0)
  self.assertFalse(r["original_444_zip_observed"])
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.inventory.inspect(),"LOCAL_INVENTORY_PARITY_HOLD")
 def test_02_first_signed_inventory(self):
  self.assertEqual(self.check(self.append(),"LOCAL_ANCHOR_PARITY_CUSTODY_UNPROVEN_HOLD")["inventory_records"],1)
 def test_03_reopen_exact_tip(self):
  r=self.append()
  self.check(self.open().inspect(expected_tip=r["inventory_tip"]),"LOCAL_INVENTORY_PARITY_HOLD")
 def test_04_second_run_new_source(self):
  self.append()
  self.fixture.commit(self.fixture.pair(2))
  self.source_bytes=self.fixture.path.read_bytes()
  r=self.check(self.append(self.claims(2)),"LOCAL_ANCHOR_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["source_records"],2)
 def test_05_replayed_snapshot(self):
  self.append()
  self.check(self.append(self.claims(2)),"SOURCE_ROLLBACK_OR_REPLAY_HOLD")
 def test_06_consumed_epoch_with_fresh_source(self):
  self.append();self.fixture.commit(self.fixture.pair(2))
  self.source_bytes=self.fixture.path.read_bytes()
  self.check(self.append(self.claims()),"CONSUMED_ANCHOR_CHALLENGE_HOLD")
 def test_07_consumed_nonce_with_fresh_epoch(self):
  self.append();self.fixture.commit(self.fixture.pair(2))
  self.source_bytes=self.fixture.path.read_bytes()
  c=self.claims(2)
  c[0]=dataclasses.replace(c[0],challenge=self.claims()[0].challenge)
  c[0]=dataclasses.replace(c[0],signature=self.keys[0].sign(canonical(c[0].payload())))
  self.check(self.append(c),"CONSUMED_ANCHOR_CHALLENGE_HOLD")
 def test_08_signed_claim_byte_hash_fork(self):
  claims=self.claims();claims[0]=dataclasses.replace(claims[0],source_bytes_sha256=h("wrong"))
  claims[0]=dataclasses.replace(claims[0],signature=self.keys[0].sign(canonical(claims[0].payload())))
  r=self.check(self.append(claims),"RETAINED_SIGNED_INVENTORY_FORK_HOLD")
  self.assertEqual(r["source_forks"],1)
 def test_09_fork_retained_across_restart(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],source_tip=h("other"))
  c[0]=dataclasses.replace(c[0],signature=self.keys[0].sign(canonical(c[0].payload())))
  self.append(c);self.check(self.open().inspect(),"RETAINED_SIGNED_INVENTORY_FORK_HOLD")
 def test_10_fork_remains_after_matching_successor(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],source_tip=h("other"))
  c[0]=dataclasses.replace(c[0],signature=self.keys[0].sign(canonical(c[0].payload())))
  self.append(c)
  self.fixture.commit(self.fixture.pair(2));self.source_bytes=self.fixture.path.read_bytes()
  self.append(self.claims(2))
  self.check(self.open().inspect(),"RETAINED_SIGNED_INVENTORY_FORK_HOLD")
 def test_11_forged_signature(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],signature=b"forged")
  self.check(self.append(c),"TWO_SIGNED_CHECKPOINTS_REQUIRED_HOLD")
 def test_12_wrong_original(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],original_sha256=h("substituted"))
  c[0]=dataclasses.replace(c[0],signature=self.keys[0].sign(canonical(c[0].payload())))
  self.check(self.append(c),"TWO_SIGNED_CHECKPOINTS_REQUIRED_HOLD")
 def test_13_duplicate_attestor(self):
  self.check(self.append([self.claims()[0],self.claims()[0]]),"TWO_ATTESTORS_REQUIRED_HOLD")
 def test_14_missing_signed_source(self):
  self.check(self.inventory.append(self.claims(),b"invalid\n",expected_tip=ZERO),
    "INVALID_SIGNED_SOURCE_HISTORY_HOLD")
 def test_15_truncated_source(self):
  self.check(self.inventory.append(self.claims(),self.source_bytes[:-1],expected_tip=ZERO),
    "INVALID_SIGNED_SOURCE_HISTORY_HOLD")
 def test_16_untrusted_attestor_enrollment(self):
  a=dataclasses.replace(self.attestors[0],enrollment_sha256=h("wrong"))
  with self.assertRaises(ValueError):
   Inventory(self.path,self.fixture.sources,[a,self.attestors[1]],artifact_id=15633242795,
      original_sha256=self.original,frozen_sha256=self.frozen)
 def test_17_expected_anchor_fork(self):
  self.append()
  self.check(self.inventory.append(self.claims(2),self.source_bytes,expected_tip=ZERO),
    "EXPECTED_INVENTORY_ANCHOR_FORK_HOLD")
 def test_18_missing_expected_anchor(self):
  self.check(self.inventory.append(self.claims(),self.source_bytes,expected_tip=None),
    "EXPECTED_INVENTORY_ANCHOR_REQUIRED_HOLD")
 def test_19_truncated_inventory(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_INVENTORY_LINE_HOLD")
 def test_20_corrupt_inventory(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPT_INVENTORY_HOLD")
 def test_21_changed_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h("altered")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"INVENTORY_DIGEST_FORK_HOLD")
 def test_22_no_historical_repair(self):
  self.path.write_bytes(b"broken\n");before=self.path.read_bytes()
  self.check(self.inventory.append(self.claims(),self.source_bytes,expected_tip=ZERO),
    "CORRUPT_INVENTORY_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_23_missing_storage(self):
  other=Inventory(self.path.parent/"missing"/"inventory",self.fixture.sources,
    self.attestors,artifact_id=15633242795,original_sha256=self.original,frozen_sha256=self.frozen)
  self.check(other.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_24_deterministic_replay(self):
  self.append()
  self.assertEqual(self.inventory.inspect(),self.open().inspect())
if __name__=="__main__":unittest.main()
