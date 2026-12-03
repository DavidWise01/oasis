import dataclasses,hashlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from service import Admission,transact,readback,verify_rows,ZERO
def h(s):return hashlib.sha256(s.encode()).hexdigest()
class Tests(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"ledger.sqlite"
  self.key=Ed25519PrivateKey.generate()
  self.public=self.key.public_key().public_bytes_raw()
  self.a=Admission(15633242795,h("zip"),h("nonce"),"challenge-0123456789")
 def expect(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["accepted_witnesses"],0)
  for f in ("independent_external_custody_verified","external_atomic_admission_verified",
            "recovery_authorized","historical_repair_authorized"):
   self.assertFalse(r[f])
  return r
 def admit(self,a=None):return transact(self.path,self.a if a is None else a,self.key)
 def read(self,pin=None):return readback(self.path,self.public,pin)
 def test_01_first_admit(self):self.expect(self.admit(),"SIGNED_LOCAL_ADMIT_RETAINED_CUSTODY_UNPROVEN_HOLD")
 def test_02_duplicate_signed_denial(self):
  self.admit();self.expect(self.admit(),"SIGNED_LOCAL_DENY_RETAINED_CUSTODY_UNPROVEN_HOLD")
 def test_03_denial_retained_readback(self):
  self.admit();self.admit()
  r=self.expect(self.read(),"SIGNED_LOCAL_HISTORY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["denials"],1)
  self.assertEqual(r["checked"],2)
 def test_04_second_session(self):
  self.admit()
  self.expect(self.read(),"SIGNED_LOCAL_HISTORY_CUSTODY_UNPROVEN_HOLD")
 def test_05_distinct_nonce_admit(self):
  self.admit()
  self.expect(self.admit(dataclasses.replace(self.a,nonce_sha256=h("nonce2"))),"SIGNED_LOCAL_ADMIT_RETAINED_CUSTODY_UNPROVEN_HOLD")
 def test_06_missing_store(self):self.expect(self.read(),"LOCAL_HISTORY_UNAVAILABLE_HOLD")
 def test_07_retain_head(self):
  result=self.admit()
  self.expect(self.read(result["head"]),"SIGNED_LOCAL_HISTORY_CUSTODY_UNPROVEN_HOLD")
 def test_08_forged_held_head(self):
  self.admit();self.expect(self.read(h("other")),"INDEPENDENT_HEAD_CHALLENGE_FORK_HOLD")
 def test_09_rollback_restored_empty_file(self):
  first=self.admit()
  self.path.unlink()
  result=self.admit()
  self.assertEqual(result["classification"],"SIGNED_LOCAL_ADMIT_RETAINED_CUSTODY_UNPROVEN_HOLD")
  self.expect(self.read(first["head"]),"SIGNED_LOCAL_HISTORY_CUSTODY_UNPROVEN_HOLD")
 def test_10_rollback_after_second_entry(self):
  self.admit();head=self.admit()["head"]
  with sqlite3.connect(self.path) as db:
   db.execute("DELETE FROM events WHERE seq=2")
  self.expect(self.read(head),"INDEPENDENT_HEAD_CHALLENGE_FORK_HOLD")
 def test_11_history_signature_forgery(self):
  self.admit()
  with sqlite3.connect(self.path) as db: db.execute("UPDATE events SET signature='00' WHERE seq=1")
  self.expect(self.read(),"HISTORY_ANCESTRY_FORK_HOLD")
 def test_12_history_head_tamper(self):
  self.admit()
  with sqlite3.connect(self.path) as db:db.execute("UPDATE events SET head=? WHERE seq=1",(h("fork"),))
  self.expect(self.read(),"HISTORY_ANCESTRY_FORK_HOLD")
 def test_13_sequence_gap(self):
  self.admit()
  with sqlite3.connect(self.path) as db:db.execute("UPDATE events SET seq=3 WHERE seq=1")
  self.expect(self.read(),"HISTORY_SEQUENCE_FORK_HOLD")
 def test_14_second_pin_substitution(self):
  self.admit()
  k=Ed25519PrivateKey.generate()
  self.expect(readback(self.path,k.public_key().public_bytes_raw()),"HISTORY_SIGNATURE_OR_STRUCTURE_FORK_HOLD")
 def test_15_empty_journal(self):
  self.admit()
  with sqlite3.connect(self.path) as db:db.execute("DELETE FROM events")
  self.expect(self.read(),"SIGNED_LOCAL_HISTORY_CUSTODY_UNPROVEN_HOLD")
 def test_16_bad_admission(self):
  self.expect(self.admit(dataclasses.replace(self.a,artifact_id=0)),"INVALID_ADMISSION_HOLD")
 def test_17_bad_nonce(self):
  self.expect(self.admit(dataclasses.replace(self.a,nonce_sha256="bad")),"INVALID_ADMISSION_HOLD")
 def test_18_missing_signer(self):
  self.expect(transact(self.path,self.a,None),"SIGNER_UNAVAILABLE_HOLD")
 def test_19_missing_parent_directory(self):
  self.expect(transact(self.path/"missing"/"x",self.a,self.key),"LOCAL_DATABASE_UNAVAILABLE_HOLD")
 def test_20_preexisting_corrupted_history_blocks_append(self):
  self.admit()
  with sqlite3.connect(self.path) as db:db.execute("UPDATE events SET head=? WHERE seq=1",(h("other"),))
  self.expect(self.admit(),"HISTORY_ANCESTRY_FORK_HOLD")
 def test_21_duplicate_denial_twice(self):
  self.admit();self.admit();self.admit()
  self.assertEqual(self.read()["denials"],2)
 def test_22_signature_stable_readback(self):
  self.admit()
  self.assertEqual(self.read(),self.read())
 def test_23_synthetic_no_authority(self):
  self.admit();self.assertEqual(self.read()["accepted_witnesses"],0)
 def test_24_denial_without_admission(self):
  self.admit();self.admit()
  with sqlite3.connect(self.path) as db:db.execute("DELETE FROM events WHERE seq=1")
  self.expect(self.read(),"HISTORY_SEQUENCE_FORK_HOLD")
if __name__=="__main__":unittest.main()
