import dataclasses,hashlib,json,tempfile,unittest
from pathlib import Path
from journal import Journal,Ticket,canonical,digest,ZERO,CAPACITY,scan,Quarantine
def h(x):return hashlib.sha256(x.encode()).hexdigest()
class Cases(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/"journal.jsonl";self.j=Journal(self.path)
  self.ticket=Ticket("challenge-000000001",h("zip"),h("frozen"),h("signed receipt"))
 def ticket2(self):return dataclasses.replace(self.ticket,challenge_id="challenge-000000002")
 def check(self,result,code):
  self.assertEqual(result["classification"],code)
  self.assertEqual(result["authority"],"HOLD")
  self.assertEqual(result["accepted_witnesses"],0)
  self.assertFalse(result["independent_tip_readback"])
  self.assertFalse(result["external_custody_verified"])
  self.assertFalse(result["recovery_authorized"])
  self.assertFalse(result["historical_repair_authorized"])
  return result
 def append(self,ticket=None,**kwargs):
  state=self.j.observe()
  return self.j.append_transaction(ticket or self.ticket,expected_tip=state["tip"],
    expected_commits=state["commits"],**kwargs)
 def test_01_empty(self):self.check(self.j.observe(),"LOCAL_PREPARE_COMMIT_PARITY_CUSTODY_UNPROVEN_HOLD")
 def test_02_append_two_events(self):
  r=self.check(self.append(),"PREPARE_COMMIT_APPENDED_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["events"],2);self.assertEqual(r["commits"],1)
 def test_03_reopen_durable(self):
  r=self.append()
  out=self.check(Journal(self.path).observe(expected_tip=r["tip"],expected_commits=1),
    "LOCAL_PREPARE_COMMIT_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(out["tip"],r["tip"])
 def test_04_two_transactions(self):
  self.append()
  r=self.check(self.append(self.ticket2()),"PREPARE_COMMIT_APPENDED_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual((r["events"],r["commits"]),(4,2))
 def test_05_repeated_challenge(self):
  self.append()
  self.check(self.append(),"CONSUMED_CHALLENGE_REPLAY_HOLD")
 def test_06_stale_head(self):
  self.append()
  self.check(self.j.append_transaction(self.ticket2(),expected_tip=ZERO,expected_commits=0),
     "STALE_TRANSACTION_SNAPSHOT_HOLD")
 def test_07_stale_commit_count(self):
  state=self.append()
  self.check(self.j.append_transaction(self.ticket2(),expected_tip=state["tip"],expected_commits=0),
    "STALE_TRANSACTION_SNAPSHOT_HOLD")
 def test_08_interrupted_prepare(self):
  self.check(self.append(interrupt_after_prepare=True),
      "ORPHANED_PREPARE_RECOVERY_QUARANTINE_HOLD")
  self.check(self.j.observe(),"ORPHANED_PREPARE_RECOVERY_QUARANTINE_HOLD")
 def test_09_orphan_no_auto_repair(self):
  self.append(interrupt_after_prepare=True);before=self.path.read_bytes()
  self.check(self.j.append_transaction(self.ticket2(),expected_tip=ZERO,expected_commits=0),
    "ORPHANED_PREPARE_RECOVERY_QUARANTINE_HOLD")
  self.assertEqual(before,self.path.read_bytes())
 def test_10_original_tip_required(self):
  self.check(self.j.append_transaction(self.ticket,expected_tip="bad",expected_commits=0),
    "EXPECTED_TIP_REQUIRED_HOLD")
 def test_11_bad_ticket(self):
  self.check(self.append(dataclasses.replace(self.ticket,original_zip_sha256="bad")),
    "INVALID_SIGNED_RECEIPT_TICKET_HOLD")
 def test_12_partial_line(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.j.observe(),"INTERRUPTED_LINE_QUARANTINE_HOLD")
 def test_13_empty_line(self):
  self.append();self.path.write_bytes(self.path.read_bytes()+b"\n")
  self.check(self.j.observe(),"MALFORMED_RECORD_QUARANTINE_HOLD")
 def test_14_bad_json(self):
  self.path.write_bytes(b"{bad}\n")
  self.check(self.j.observe(),"MALFORMED_RECORD_QUARANTINE_HOLD")
 def test_15_reordered_indices(self):
  self.append();r=[json.loads(x) for x in self.path.read_text().splitlines()]
  r[1]["index"]=0;self.path.write_bytes(b"".join(canonical(x)+b"\n" for x in r))
  self.check(self.j.observe(),"HISTORICAL_INDEX_FORK_HOLD")
 def test_16_wrong_parent(self):
  self.append();r=[json.loads(x) for x in self.path.read_text().splitlines()]
  r[1]["previous"]=h("wrong")
  self.path.write_bytes(b"".join(canonical(x)+b"\n" for x in r))
  self.check(self.j.observe(),"HISTORICAL_HASH_FORK_HOLD")
 def test_17_mutated_payload_digest(self):
  self.append();r=[json.loads(x) for x in self.path.read_text().splitlines()]
  r[0]["ticket"]["signed_receipt_sha256"]=h("forged")
  self.path.write_bytes(b"".join(canonical(x)+b"\n" for x in r))
  self.check(self.j.observe(),"RECORD_DIGEST_FORK_HOLD")
 def test_18_commit_without_prepare(self):
  self.append();rows=[json.loads(x) for x in self.path.read_text().splitlines()]
  rows[0]["kind"]="COMMIT"
  body={k:rows[0][k] for k in ("index","previous","kind","ticket")}
  rows[0]["digest"]=digest(body)
  self.path.write_bytes(canonical(rows[0])+b"\n")
  self.check(self.j.observe(),"COMMIT_WITHOUT_PREPARE_HOLD")
 def test_19_expected_external_tip_fork(self):
  self.append()
  self.check(self.j.observe(expected_tip=h("not retained")),
    "EXPECTED_FROZEN_TIP_FORK_HOLD")
 def test_20_expected_count_fork(self):
  self.append()
  self.check(self.j.observe(expected_commits=0),
    "EXPECTED_COMMIT_COUNT_FORK_HOLD")
 def test_21_rollback_visible_with_held_tip(self):
  original=self.append()
  self.path.write_bytes(b"")
  self.check(Journal(self.path).observe(expected_tip=original["tip"]),
    "EXPECTED_FROZEN_TIP_FORK_HOLD")
 def test_22_rollback_invisible_without_anchor(self):
  self.append();self.path.write_bytes(b"")
  self.check(Journal(self.path).observe(),"LOCAL_PREPARE_COMMIT_PARITY_CUSTODY_UNPROVEN_HOLD")
 def test_23_unavailable_storage(self):
  broken=Journal(self.path.parent/"missing"/"journal.jsonl")
  self.check(broken.observe(),"STORAGE_FAILURE_QUARANTINE_HOLD")
 def test_24_deterministic(self):
  self.append();self.assertEqual(self.j.observe(),Journal(self.path).observe())
 def test_25_nested_prepare_quarantine(self):
  t=self.ticket;first=dict(index=0,previous=ZERO,kind="PREPARE",ticket=t.payload())
  a=dict(first,digest=digest(first))
  second=dict(index=1,previous=a["digest"],kind="PREPARE",ticket=self.ticket2().payload())
  b=dict(second,digest=digest(second))
  self.path.write_bytes(canonical(a)+b"\n"+canonical(b)+b"\n")
  self.check(self.j.observe(),"NESTED_PREPARE_QUARANTINE_HOLD")
if __name__=="__main__":unittest.main()
