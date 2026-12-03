import dataclasses,hashlib,json,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from ledger import Ledger,Pin,SignedReceipt,canonical,digest,ZERO,MAX_RECORDS

def h(x):return hashlib.sha256(x.encode()).hexdigest()
ZIP=h("original ZIP bytes");FROZEN=h("original frozen head")
class DurableReplay(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/"receipts.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.pins=[]
  for i,key in enumerate(self.keys):
   p=Pin("keeper-"+str(i),"key-"+str(i),
      key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.pins.append(dataclasses.replace(p,enrollment_hash=p.enrollment()))
  self.ledger=self.open()
 def open(self):
  return Ledger(self.path,self.pins,artifact_id=15633242795,
                original_zip_sha256=ZIP,frozen_head_sha256=FROZEN)
 def signed(self,i=0,session="session-0000001",nonce="nonce-abcdefghijklmnopqrst",**changes):
  r=SignedReceipt("keeper-"+str(i),"key-"+str(i),15633242795,
       ZIP,1024,FROZEN,session,nonce,b"")
  r=dataclasses.replace(r,**changes)
  return dataclasses.replace(r,signature=self.keys[i].sign(canonical(r.payload())))
 def assert_hold(self,result,code):
  self.assertEqual(result["classification"],code)
  self.assertEqual(result["authority"],"HOLD")
  self.assertEqual(result["accepted_witnesses"],0)
  self.assertFalse(result["independent_custody_verified"])
  self.assertFalse(result["external_anchor_verified"])
  self.assertFalse(result["recovery_authorized"])
  self.assertFalse(result["historical_repair_authorized"])
  return result
 def append(self,i=0,session="session-0000001",nonce="nonce-abcdefghijklmnopqrst",**changes):
  before=self.ledger.replay()
  return self.ledger.append(self.signed(i,session,nonce,**changes),
     expected_head=before["ledger_head"],expected_count=before["verified_records"])
 def test_01_new_empty_replay(self):
  self.assert_hold(self.ledger.replay(),"LOCAL_REPLAY_PARITY_CUSTODY_UNPROVEN_HOLD")
 def test_02_append_one(self):
  r=self.assert_hold(self.append(),"SIGNED_RECEIPT_APPEND_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["verified_records"],1)
 def test_03_restart_replays_same_head(self):
  prior=self.append()
  r=self.assert_hold(self.open().replay(expected_head=prior["ledger_head"],expected_count=1),
      "LOCAL_REPLAY_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["ledger_head"],prior["ledger_head"])
 def test_04_two_keep_restarts(self):
  first=self.append()
  second=self.append(1,"session-0000002","nonce-1234567890abcdefghijklmn")
  self.assertEqual(self.open().replay(expected_head=second["ledger_head"],expected_count=2)["verified_records"],2)
  self.assertNotEqual(first["ledger_head"],second["ledger_head"])
 def test_05_duplicate_nonce(self):
  self.append()
  self.assert_hold(self.append(1,"session-0000002"),
    "CONSUMED_CHALLENGE_REPLAY_HOLD")
 def test_06_duplicate_session(self):
  self.append()
  self.assert_hold(self.append(0,"session-0000001","nonce-second-abcdefghijklmnop"),
    "CONSUMED_CHALLENGE_REPLAY_HOLD")
 def test_07_wrong_external_held_head(self):
  self.append()
  self.assert_hold(self.ledger.replay(expected_head=h("different")),
    "EXPECTED_HISTORICAL_ANCHOR_FORK_HOLD")
 def test_08_wrong_expected_length(self):
  self.append()
  self.assert_hold(self.ledger.replay(expected_count=0),
    "EXPECTED_HISTORY_LENGTH_FORK_HOLD")
 def test_09_lost_local_history_detected_with_original_anchor(self):
  prior=self.append()
  self.path.write_bytes(b"")
  self.assert_hold(self.open().replay(expected_head=prior["ledger_head"]),
    "EXPECTED_HISTORICAL_ANCHOR_FORK_HOLD")
 def test_10_local_rollback_undetectable_without_held_anchor(self):
  self.append()
  self.path.write_bytes(b"")
  r=self.assert_hold(self.open().replay(),"LOCAL_REPLAY_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["verified_records"],0)
 def test_11_truncated_line(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-3])
  self.assert_hold(self.open().replay(),"INTERRUPTED_OR_TRUNCATED_LINE_HOLD")
 def test_12_extra_newline(self):
  self.append();self.path.write_bytes(self.path.read_bytes()+b"\n")
  self.assert_hold(self.open().replay(),"INVALID_RECORD_SIZE_HOLD")
 def test_13_corrupted_json(self):
  self.path.write_bytes(b"{bad}\n")
  self.assert_hold(self.open().replay(),"CORRUPTED_OR_NONCANONICAL_RECORD_HOLD")
 def test_14_altered_signed_payload(self):
  self.append()
  rows=[json.loads(x) for x in self.path.read_text().splitlines()]
  rows[0]["receipt"]["byte_count"]=15
  body={k:rows[0][k] for k in ("index","previous","receipt","signature_hex")}
  rows[0]["digest"]=digest(body)
  self.path.write_bytes(canonical(rows[0])+b"\n")
  self.assert_hold(self.open().replay(),"INVALID_HISTORICAL_SIGNATURE_HOLD")
 def test_15_corrupt_digest(self):
  self.append()
  row=json.loads(self.path.read_text())
  row["digest"]=h("wrong")
  self.path.write_bytes(canonical(row)+b"\n")
  self.assert_hold(self.open().replay(),"HISTORICAL_DIGEST_FORK_HOLD")
 def test_16_wrong_parent_on_second(self):
  self.append()
  self.append(1,"session-0000002","nonce-1234567890abcdefghijklmn")
  rows=[json.loads(s) for s in self.path.read_text().splitlines()]
  rows[1]["previous"]=h("foreign parent")
  self.path.write_bytes(b"".join(canonical(x)+b"\n" for x in rows))
  self.assert_hold(self.open().replay(),"HISTORICAL_PARENT_FORK_HOLD")
 def test_17_out_of_order_index(self):
  self.append()
  row=json.loads(self.path.read_text());row["index"]=9
  self.path.write_bytes(canonical(row)+b"\n")
  self.assert_hold(self.open().replay(),"REORDERED_OR_DELETED_RECORD_HOLD")
 def test_18_noncanonical_line(self):
  self.append();record=json.loads(self.path.read_text())
  self.path.write_text(json.dumps(record,indent=2)+"\n")
  self.assert_hold(self.open().replay(),"CORRUPTED_OR_NONCANONICAL_RECORD_HOLD")
 def test_19_missing_expected_anchor_append(self):
  self.assert_hold(self.ledger.append(self.signed(),expected_head=None,expected_count=0),
    "EXPECTED_ANCHOR_REQUIRED_HOLD")
 def test_20_stale_parallel_append(self):
  self.append()
  self.assert_hold(self.ledger.append(self.signed(1,"session-0000002","nonce-1234567890abcdefghijklmn"),
         expected_head=ZERO,expected_count=0),
      "EXPECTED_HISTORICAL_ANCHOR_FORK_HOLD")
 def test_21_invalid_signature_append(self):
  receipt=dataclasses.replace(self.signed(),signature=b"bad")
  self.assert_hold(self.ledger.append(receipt,expected_head=ZERO,expected_count=0),
      "INVALID_SIGNED_RECEIPT_HOLD")
 def test_22_substituted_original(self):
  self.assert_hold(self.append(original_zip_sha256=h("other")),
    "INVALID_SIGNED_RECEIPT_HOLD")
 def test_23_substituted_frozen_ancestry(self):
  self.assert_hold(self.append(frozen_head_sha256=h("other")),
    "INVALID_SIGNED_RECEIPT_HOLD")
 def test_24_invalid_enrollment(self):
  p=dataclasses.replace(self.pins[0],enrollment_hash=h("forged"))
  with self.assertRaises(ValueError):
   Ledger(self.path,[p,self.pins[1]],artifact_id=15633242795,original_zip_sha256=ZIP,frozen_head_sha256=FROZEN)
 def test_25_deterministic_replay(self):
  self.append()
  self.assertEqual(self.open().replay(),self.open().replay())
 def test_26_no_historical_repair_after_corruption(self):
  self.append();self.path.write_bytes(b"corruption\n")
  old=self.path.read_bytes()
  self.assert_hold(self.ledger.append(self.signed(1,"session-0000002","nonce-1234567890abcdefghijklmn"),expected_head=ZERO,expected_count=0),
      "CORRUPTED_OR_NONCANONICAL_RECORD_HOLD")
  self.assertEqual(self.path.read_bytes(),old)
 def test_27_missing_storage_folder(self):
  missing=Ledger(self.path.parent/"not-there"/"ledger.jsonl",self.pins,artifact_id=15633242795,
                 original_zip_sha256=ZIP,frozen_head_sha256=FROZEN)
  self.assert_hold(missing.replay(),"STORAGE_FAILURE_QUARANTINE_HOLD")
if __name__=="__main__":unittest.main()
