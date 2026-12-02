import json,subprocess,sys,tempfile,unittest
from pathlib import Path
import recover as r
p=r.p

class Test466(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"ledger.sqlite"
        self.original={**p.HOLD,"classification":p.PREVIOUS,
           "original_head_sha256":p.GENESIS,"source_manifest_sha256":p.MANIFEST,
           "accepted_registry_sha256":p.REGISTRY,"accepted_witness_count":0,
           "independently_atomic_storage_verified":False}
        db=p.connect(self.path)
        self.assertEqual(p.setup(db,self.original)["classification"],"LOCAL_TRANSACTION_DB_INITIALIZED_HOLD")
        db.close()
    def tearDown(self):self.tmp.cleanup()
    def crash(self,phase,op):
        cmd=[sys.executable,str(Path(r.__file__).resolve()),"crash",
             "--database",str(self.path),"--phase",phase,"--operation-id",op,
             "--proposal","a"*64]
        return subprocess.run(cmd,capture_output=True,text=True,timeout=20).returncode
    def test_before_commit_does_not_survive(self):
        self.assertEqual(self.crash("before_commit","a"),77)
        q=r.recover(self.path,0)
        self.assertEqual(q["classification"],"CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD")
        self.assertEqual(q["head_sha256"],p.GENESIS)
    def test_after_commit_survives(self):
        self.assertEqual(self.crash("after_commit","a"),77)
        q=r.recover(self.path,1)
        self.assertEqual(q["classification"],"CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD")
        self.assertNotEqual(q["head_sha256"],p.GENESIS)
    def test_crash_then_success(self):
        self.crash("before_commit","a")
        db=p.connect(self.path)
        try:self.assertEqual(p.propose(db,"b",p.GENESIS,"b"*64)["classification"],"PROPOSAL_PERSISTED_QUARANTINED_HOLD")
        finally:db.close()
        self.assertEqual(r.recover(self.path,1)["classification"],"CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD")
    def test_restart_readback(self):
        self.assertEqual(r.spawned_readback(self.path)["classification"],"RECOVERED_LOCAL_SQLITE_HISTORY_VALID_HOLD")
    def test_recovered_count_fork(self):
        self.assertEqual(r.recover(self.path,1)["classification"],"RECOVERED_COUNT_FORK_HOLD")
    def test_rollback_storage_trigger_abort(self):
        db=p.connect(self.path)
        try:
            db.execute("CREATE TRIGGER fail_insertion BEFORE INSERT ON quarantined BEGIN SELECT RAISE(ABORT, 'injected failure'); END")
            result=p.propose(db,"failed",p.GENESIS,"a"*64)
            self.assertEqual(result["classification"],"SQLITE_TRANSACTION_FAILURE_HOLD")
            self.assertEqual(p.validate(db)["quarantined_count"],0)
            db.execute("DROP TRIGGER fail_insertion")
        finally:db.close()
        self.assertEqual(r.recover(self.path,0)["classification"],"CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD")
    def test_tampered_history_fail_closed(self):
        db=p.connect(self.path)
        try:
            p.propose(db,"a",p.GENESIS,"a"*64)
            db.execute("UPDATE quarantined SET receipt_sha256=? WHERE sequence=1",("f"*64,))
        finally:db.close()
        self.assertEqual(r.readback(self.path)["classification"],"PERSISTENT_HISTORY_FORK_HOLD")
    def test_pinned_anchor_fail_closed(self):
        db=p.connect(self.path)
        try:db.execute("UPDATE anchor SET genesis=? WHERE singleton=1",("f"*64,))
        finally:db.close()
        self.assertEqual(r.readback(self.path)["classification"],"PERSISTENT_HISTORY_FORK_HOLD")
    def test_missing_database(self):
        self.assertEqual(r.readback(self.path.with_name("absent.sqlite"))["classification"],"DATABASE_UNOBSERVED_HOLD")
    def test_conflict_persists_restart(self):
        db=p.connect(self.path)
        try:
            p.propose(db,"a",p.GENESIS,"a"*64)
            p.propose(db,"b",p.GENESIS,"b"*64)
        finally:db.close()
        self.assertEqual(r.recover(self.path,1)["conflict_count"],1)
    def test_no_accepted_witnesses(self):
        q=r.recover(self.path,0)
        self.assertEqual(q["accepted_witness_count"],0)
        self.assertFalse(q["independent_custody_verified"])
    def test_cannot_claim_cross_host_atomicity(self):
        q=r.recover(self.path,0)
        self.assertFalse(q["independent_storage_custody_verified"])
        self.assertEqual(q["operational_authority"],"HOLD")

if __name__=="__main__":unittest.main()
