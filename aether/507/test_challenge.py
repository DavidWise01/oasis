import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"506"))
import test_inventory as fixtures
from challenge import CustodyChallenge,Witness,Claim,canonical,digest,ZERO

def h(x):return hashlib.sha256(x.encode()).hexdigest()
class WitnessTests(unittest.TestCase):
 def setUp(self):
  f=fixtures.InventoryCases("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.fixture=f;f.append()
  self.bytes=f.path.read_bytes()
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.path=Path(self.temp.name)/"witness.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.witnesses=[]
  for i,k in enumerate(self.keys):
   w=Witness("witness-"+str(i),"claimed-"+str(i)+".example","key-"+str(i),
      k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.witnesses.append(dataclasses.replace(w,enrollment_sha256=w.pin()))
  self.c=self.open()
 def open(self):
  return CustodyChallenge(self.path,self.witnesses,self.fixture.attestors,self.fixture.fixture.sources,
    artifact_id=15633242795,original_sha256=self.fixture.original,frozen_sha256=self.fixture.frozen)
 def claim(self,i,epoch=1,copy=None,**changed):
  if copy is None:copy=self.bytes
  rows=copy.splitlines();tip=json.loads(rows[-1])["digest"]
  from inventory import scan_inventory
  n,_,_,_,source_forks,*_=scan_inventory(copy,self.fixture.attestors,15633242795,
    self.fixture.original,self.fixture.frozen)
  w=self.witnesses[i]
  c=Claim(w.identity,w.domain,w.key_id,"epoch-"+str(i)+"-"+str(epoch)+"-abcdefgh",
     "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",15633242795,
     self.fixture.original,self.fixture.frozen,hashlib.sha256(copy).hexdigest(),
     len(copy),tip,n,source_forks,b"")
  c=dataclasses.replace(c,**changed)
  return dataclasses.replace(c,signature=self.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,copies=None):
  if copies is None:copies=[self.bytes,self.bytes]
  return [self.claim(i,epoch,copies[i]) for i in range(2)]
 def append(self,claims=None,copies=None):
  if copies is None:copies=[self.bytes,self.bytes]
  if claims is None:claims=self.pair(copies=copies)
  return self.c.challenge(claims,copies,expected_head=self.c.inspect()["head"])
 def check(self,x,code):
  self.assertEqual(x["classification"],code);self.assertEqual(x["authority"],"HOLD")
  self.assertEqual(x["actual_external_acquisitions"],0)
  self.assertEqual(x["independently_operated_witnesses"],0)
  self.assertEqual(x["accepted_witnesses"],0)
  self.assertFalse(x["independent_archive_custody_verified"])
  self.assertFalse(x["original_444_zip_observed"])
  self.assertFalse(x["recovery_authorized"]);self.assertFalse(x["historical_repair_authorized"])
  self.assertEqual(len(x["unresolved_evidence_gaps"]),5)
  return x
 def test_01_empty(self):self.check(self.c.inspect(),"LOCAL_WITNESS_REPLAY_HOLD")
 def test_02_signed_two_witnesses(self):
  self.assertEqual(self.check(self.append(),"SYNTHETIC_WITNESS_PARITY_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart(self):
  r=self.append()
  self.check(self.open().inspect(expected_head=r["head"]),"LOCAL_WITNESS_REPLAY_HOLD")
 def test_04_repeated_epoch(self):
  self.append();self.check(self.append(),"CONSUMED_WITNESS_CHALLENGE_HOLD")
 def test_05_repeated_nonce_with_fresh_epoch(self):
  self.append()
  new=self.pair(2);new[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(new),"CONSUMED_WITNESS_CHALLENGE_HOLD")
 def test_06_new_epoch(self):
  self.append()
  r=self.check(self.append(self.pair(2)),"SYNTHETIC_WITNESS_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["records"],2)
 def test_07_missing_second_witness(self):
  self.check(self.append([self.claim(0),self.claim(0)]),"TWO_WITNESS_IDENTITIES_REQUIRED_HOLD")
 def test_08_invalid_enrollment(self):
  modified=dataclasses.replace(self.witnesses[0],enrollment_sha256=h("forged"))
  with self.assertRaises(ValueError):
   CustodyChallenge(self.path,[modified,self.witnesses[1]],self.fixture.attestors,
    self.fixture.fixture.sources,artifact_id=15633242795,
    original_sha256=self.fixture.original,frozen_sha256=self.fixture.frozen)
 def test_09_cloned_key(self):
  modified=dataclasses.replace(self.witnesses[1],public_key=self.witnesses[0].public_key,enrollment_sha256="")
  modified=dataclasses.replace(modified,enrollment_sha256=modified.pin())
  with self.assertRaises(ValueError):
   CustodyChallenge(self.path,[self.witnesses[0],modified],self.fixture.attestors,
    self.fixture.fixture.sources,artifact_id=15633242795,
    original_sha256=self.fixture.original,frozen_sha256=self.fixture.frozen)
 def test_10_signature_forgery(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"invalid")
  self.check(self.append(c),"TWO_AUTHENTICATED_WITNESS_CLAIMS_REQUIRED_HOLD")
 def test_11_original_substitution(self):
  c=self.pair();c[0]=self.claim(0,original_sha256=h("substituted"))
  self.check(self.append(c),"TWO_AUTHENTICATED_WITNESS_CLAIMS_REQUIRED_HOLD")
 def test_12_byte_hash_mismatch(self):
  c=self.pair();c[0]=self.claim(0,inventory_sha256=h("different"))
  self.check(self.append(c),"SIGNED_INVENTORY_BYTE_MISMATCH_HOLD")
 def test_13_wrong_source_length(self):
  c=self.pair();c[0]=self.claim(0,inventory_length=7)
  self.check(self.append(c),"SIGNED_INVENTORY_BYTE_MISMATCH_HOLD")
 def test_14_wrong_source_tip(self):
  c=self.pair();c[0]=self.claim(0,inventory_tip=h("other"))
  self.check(self.append(c),"SIGNED_INVENTORY_BYTE_MISMATCH_HOLD")
 def test_15_wrong_inventory_count(self):
  c=self.pair();c[0]=self.claim(0,inventory_records=3)
  self.check(self.append(c),"SIGNED_INVENTORY_BYTE_MISMATCH_HOLD")
 def test_16_missing_source_copy(self):
  self.check(self.c.challenge(self.pair(),[self.bytes],expected_head=ZERO),
   "TWO_EXACT_INVENTORY_COPIES_REQUIRED_HOLD")
 def test_17_corrupted_source(self):
  self.check(self.c.challenge(self.pair(),[self.bytes,b"corrupt\n"],expected_head=ZERO),
   "CORRUPTED_INVENTORY_COPY_HOLD")
 def test_18_altered_source_bytes(self):
  self.check(self.c.challenge(self.pair(),[self.bytes,self.bytes+b"junk"],expected_head=ZERO),
   "CORRUPTED_INVENTORY_COPY_HOLD")
 def test_19_stale_local_head(self):
  self.append()
  self.check(self.c.challenge(self.pair(2),[self.bytes]*2,expected_head=ZERO),
   "EXPECTED_HISTORICAL_WITNESS_FORK_HOLD")
 def test_20_truncated_local_history(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_WITNESS_JOURNAL_HOLD")
 def test_21_corrupted_local_history(self):
  self.path.write_bytes(b"garbled\n")
  self.check(self.open().inspect(),"CORRUPTED_WITNESS_JOURNAL_HOLD")
 def test_22_mutated_history_digest(self):
  self.append();row=json.loads(self.path.read_text());row["digest"]=h("false")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"HISTORICAL_WITNESS_DIGEST_FORK_HOLD")
 def test_23_no_repair(self):
  self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.c.challenge(self.pair(),[self.bytes]*2,expected_head=ZERO),
   "CORRUPTED_WITNESS_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),old)
 def test_24_missing_folder(self):
  d=CustodyChallenge(self.path.parent/"missing"/"ledger",self.witnesses,
     self.fixture.attestors,self.fixture.fixture.sources,
     artifact_id=15633242795,original_sha256=self.fixture.original,
     frozen_sha256=self.fixture.frozen)
  self.check(d.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_25_deterministic(self):
  self.append();self.assertEqual(self.open().inspect(),self.c.inspect())
 def test_26_valid_competing_custody_copies(self):
  self.fixture.fixture.commit(self.fixture.fixture.pair(2))
  newer_source=self.fixture.fixture.path.read_bytes()
  self.fixture.source_bytes=newer_source
  self.fixture.append(self.fixture.claims(2))
  different=self.fixture.path.read_bytes()
  copies=[self.bytes,different]
  r=self.check(self.append(self.pair(copies=copies),copies),"RETAINED_SIGNED_WITNESS_FORK_HOLD")
  self.assertEqual(r["preserved_forks"],1)
 def test_27_fork_survives_restart_and_matching_continuation(self):
  self.fixture.fixture.commit(self.fixture.fixture.pair(2))
  self.fixture.source_bytes=self.fixture.fixture.path.read_bytes()
  self.fixture.append(self.fixture.claims(2))
  copies=[self.bytes,self.fixture.path.read_bytes()]
  self.append(self.pair(copies=copies),copies)
  self.append(self.pair(2))
  self.check(self.open().inspect(),"RETAINED_SIGNED_WITNESS_FORK_HOLD")
if __name__=="__main__":unittest.main()
