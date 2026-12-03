import dataclasses,hashlib,json,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from gaps import GapRegister,GAPS,canonical,hashobj,ZERO
from disclosure import Pin,Claim
def h(v):return hashlib.sha256(v.encode()).hexdigest()
ORIGINAL=h("original zip");FROZEN=h("historical head")
class GapTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/"evidence-gaps.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.pins=[]
  for i,k in enumerate(self.keys):
   p=Pin("custodian-"+str(i),"domain-"+str(i),"key-"+str(i),
     k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.pins.append(dataclasses.replace(p,enrollment_sha256=p.enrollment()))
  self.registry=self.open()
  self.entries=[]
  self.add_claim(0,1);self.add_claim(1,1)
 def open(self):
  return GapRegister(self.path,self.pins,artifact_id=15633242795,
      original_sha256=ORIGINAL,frozen_sha256=FROZEN)
 def add_claim(self,i,index,*,fork=False):
  p=self.pins[i]
  claim=Claim(p.custodian,p.domain,p.key_id,
    "session-"+str(i)+"-"+str(index)+"-12345",
    "nonce-"+str(i)+"-"+str(index)+"-abcdefghijklmnopqrst",
    15633242795,ORIGINAL,FROZEN,h("fork") if fork else ZERO,0,0,b"")
  claim=dataclasses.replace(claim,signature=self.keys[i].sign(canonical(claim.payload())))
  prev=self.entries[-1]["digest"] if self.entries else ZERO
  body={"index":len(self.entries),"previous":prev,"kind":"FORK" if fork else "MATCH",
      "claim":claim.payload(),"signature_hex":claim.signature.hex()}
  self.entries.append({**body,"digest":hashobj(body)})
 def raw(self):return b"".join(canonical(row)+b"\n" for row in self.entries)
 def record(self,raw=None):
  return self.registry.record(self.raw() if raw is None else raw,
    expected_head=self.registry.inspect()["head"])
 def check(self,value,classification):
  self.assertEqual(value["classification"],classification)
  self.assertEqual(value["authority"],"HOLD")
  self.assertEqual(value["accepted_witnesses"],0)
  self.assertFalse(value["external_source_observed"])
  self.assertFalse(value["independent_finality_verified"])
  self.assertFalse(value["recovery_authorized"])
  self.assertFalse(value["historical_repair_authorized"])
  self.assertEqual(value["unresolved_evidence_gaps"],list(GAPS))
  return value
 def test_01_empty(self):self.check(self.registry.inspect(),"LOCAL_EVIDENCE_GAPS_RETAINED_HOLD")
 def test_02_two_signed_custodians(self):
  self.assertEqual(self.check(self.record(),"GAP_SNAPSHOT_RETAINED_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart(self):
  r=self.record()
  self.check(self.open().inspect(expected_head=r["head"]),"LOCAL_EVIDENCE_GAPS_RETAINED_HOLD")
 def test_04_identical_source_replay(self):
  self.record()
  self.check(self.record(),"CONSUMED_SOURCE_REPLAY_OR_ROLLBACK_HOLD")
 def test_05_new_challenge_succession(self):
  self.record();self.add_claim(0,2)
  self.assertEqual(self.check(self.record(),"GAP_SNAPSHOT_RETAINED_CUSTODY_UNPROVEN_HOLD")["records"],2)
 def test_06_fork_persistent(self):
  self.record();self.add_claim(1,2,fork=True)
  r=self.check(self.record(),"RETAINED_SIGNED_FORK_AND_GAPS_HOLD")
  self.assertEqual(r["fork_disclosures"],1)
  self.check(self.open().inspect(),"RETAINED_SIGNED_FORK_AND_GAPS_HOLD")
 def test_07_matching_after_fork_still_hold(self):
  self.record();self.add_claim(1,2,fork=True);self.record()
  self.add_claim(0,3)
  self.check(self.record(),"RETAINED_SIGNED_FORK_AND_GAPS_HOLD")
 def test_08_missing_second_identity(self):
  self.check(self.record(raw=canonical(self.entries[0])+b"\n"),"TWO_SIGNED_CUSTODIAN_DISCLOSURES_REQUIRED_HOLD")
 def test_09_unsigned_fake_claim(self):
  self.entries[1]["signature_hex"]="00"*64
  self.entries[1]["digest"]=hashobj({k:self.entries[1][k] for k in ("index","previous","kind","claim","signature_hex")})
  self.check(self.record(),"INVALID_SIGNED_SOURCE_DISCLOSURE_HOLD")
 def test_10_truncated_source(self):
  self.check(self.record(raw=self.raw()[:-1]),"INVALID_SIGNED_SOURCE_DISCLOSURE_HOLD")
 def test_11_bad_source_hash(self):
  self.entries[1]["digest"]=h("bad")
  self.check(self.record(),"INVALID_SIGNED_SOURCE_DISCLOSURE_HOLD")
 def test_12_stale_gap_anchor(self):
  self.record()
  self.check(self.registry.record(self.raw(),expected_head=ZERO),"EXPECTED_GAP_ANCHOR_FORK_HOLD")
 def test_13_deleted_local_history_with_held_anchor(self):
  original=self.record();self.path.write_bytes(b"")
  self.check(self.open().inspect(expected_head=original["head"]),"EXPECTED_GAP_ANCHOR_FORK_HOLD")
 def test_14_deleted_local_history_without_anchor(self):
  self.record();self.path.write_bytes(b"")
  self.check(self.open().inspect(),"LOCAL_EVIDENCE_GAPS_RETAINED_HOLD")
 def test_15_gap_ledger_truncation(self):
  self.record();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_GAP_RECORD_HOLD")
 def test_16_gap_ledger_bad_json(self):
  self.path.write_bytes(b"{not json}\n")
  self.check(self.open().inspect(),"CORRUPTED_GAP_LEDGER_HOLD")
 def test_17_gap_ledger_hash_fork(self):
  self.record();r=json.loads(self.path.read_text());r["digest"]=h("changed")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"GAP_RECORD_DIGEST_FORK_HOLD")
 def test_18_gap_erasure_denied(self):
  self.record();r=json.loads(self.path.read_text());r["evidence_gaps"]=[]
  r["digest"]=hashobj({k:r[k] for k in r if k!="digest"})
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"EVIDENCE_GAP_OR_SOURCE_ROLLBACK_HOLD")
 def test_19_local_record_index_reorder(self):
  self.record();r=json.loads(self.path.read_text());r["index"]=1
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"GAP_HISTORY_INDEX_FORK_HOLD")
 def test_20_source_replaced_ancestry(self):
  self.record()
  # Replace first signed source entry with freshly signed challenge, then
  # append a valid suffix. The replacement cannot inherit the original tip.
  self.entries=[];self.add_claim(0,5);self.add_claim(1,5);self.add_claim(0,6)
  self.check(self.record(),"SIGNED_DISCLOSURE_ANCESTRY_FORK_HOLD")
 def test_21_not_enough_records(self):
  self.record()
  self.check(self.record(raw=b""),"CONSUMED_SOURCE_REPLAY_OR_ROLLBACK_HOLD")
 def test_22_storage_path_failure(self):
  r=GapRegister(self.path.parent/"missing"/"ledger",self.pins,
     artifact_id=15633242795,original_sha256=ORIGINAL,frozen_sha256=FROZEN)
  self.check(r.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_23_bad_pins(self):
  pins=[dataclasses.replace(self.pins[0],enrollment_sha256=h("other")),self.pins[1]]
  with self.assertRaises(ValueError):
   GapRegister(self.path,pins,artifact_id=15633242795,original_sha256=ORIGINAL,frozen_sha256=FROZEN)
 def test_24_no_repair_after_corruption(self):
  self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.registry.record(self.raw(),expected_head=ZERO),"CORRUPTED_GAP_LEDGER_HOLD")
  self.assertEqual(self.path.read_bytes(),old)
 def test_25_deterministic(self):
  self.record();self.assertEqual(self.registry.inspect(),self.open().inspect())
if __name__=="__main__":unittest.main()
