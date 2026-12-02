import concurrent.futures,tempfile,unittest
from pathlib import Path
import persistent as p
class Test465(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory()
    self.path=Path(self.tmp.name)/"q.db"
    self.original={**p.HOLD,"classification":p.PREVIOUS,"original_head_sha256":p.GENESIS,
                   "source_manifest_sha256":p.MANIFEST,"accepted_registry_sha256":p.REGISTRY,
                   "accepted_witness_count":0,"independently_atomic_storage_verified":False}
    with p.connect(self.path) as db:self.assertEqual(p.setup(db,self.original)["classification"],"LOCAL_TRANSACTION_DB_INITIALIZED_HOLD")
 def tearDown(self):self.tmp.cleanup()
 def test_baseline(self):
    with p.connect(self.path) as db:
        v=p.validate(db);self.assertEqual(v["head_sha256"],p.GENESIS);self.assertEqual(v["accepted_witness_count"],0)
 def test_one_write(self):
    with p.connect(self.path) as db:
        a=p.propose(db,"a",p.GENESIS,"a"*64);self.assertEqual(a["classification"],"PROPOSAL_PERSISTED_QUARANTINED_HOLD")
        self.assertEqual(p.validate(db)["quarantined_count"],1)
 def test_restart(self):
    with p.connect(self.path) as db:p.propose(db,"a",p.GENESIS,"a"*64)
    with p.connect(self.path) as db:
        self.assertEqual(p.setup(db,self.original)["classification"],"LOCAL_TRANSACTION_DB_INITIALIZED_HOLD")
        self.assertEqual(p.validate(db)["quarantined_count"],1)
 def test_competing_writers(self):
    def attempt(key):
        with p.connect(self.path) as db:return p.propose(db,key,p.GENESIS,key.encode().hex().ljust(64,"0"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(attempt,["a","b"]))
    self.assertEqual(sorted(x["classification"] for x in results),["PROPOSAL_PERSISTED_QUARANTINED_HOLD","STALE_QUARANTINE_HEAD_REJECTED_HOLD"])
    with p.connect(self.path) as db:
        state=p.validate(db);self.assertEqual(state["quarantined_count"],1);self.assertEqual(state["conflict_count"],1)
 def test_replay(self):
    with p.connect(self.path) as db:
        p.propose(db,"a",p.GENESIS,"a"*64)
        self.assertEqual(p.propose(db,"a",p.GENESIS,"a"*64)["classification"],"EXACT_PROPOSAL_REPLAY_NO_WRITE_HOLD")
        self.assertEqual(p.validate(db)["quarantined_count"],1)
 def test_id_fork(self):
    with p.connect(self.path) as db:
        p.propose(db,"a",p.GENESIS,"a"*64)
        self.assertEqual(p.propose(db,"a",p.GENESIS,"b"*64)["classification"],"OPERATION_ID_REUSE_REJECTED_HOLD")
 def test_stale_conflict_persisted(self):
    with p.connect(self.path) as db:
        p.propose(db,"a",p.GENESIS,"a"*64)
        p.propose(db,"b",p.GENESIS,"b"*64)
    with p.connect(self.path) as db:self.assertEqual(p.validate(db)["conflict_count"],1)
 def test_tamper(self):
    with p.connect(self.path) as db:
        p.propose(db,"a",p.GENESIS,"a"*64)
        db.execute("UPDATE quarantined SET proposal_sha256=? WHERE sequence=1",("b"*64,))
        self.assertEqual(p.validate(db)["classification"],"PERSISTENT_CHAIN_HASH_FORK_HOLD")
 def test_anchor_tamper(self):
    with p.connect(self.path) as db:
        db.execute("UPDATE anchor SET manifest=? WHERE singleton=1",("f"*64,))
        self.assertEqual(p.setup(db,self.original)["classification"],"PERSISTENT_ANCHOR_OR_HISTORY_FORK_HOLD")
 def test_no_accepted_witness(self):
    with p.connect(self.path) as db:
        s=p.propose(db,"a",p.GENESIS,"a"*64)
        self.assertEqual(s["operational_authority"],"HOLD");self.assertFalse(s["independent_custody_verified"])
 def test_bad_source(self):
    with p.connect(self.path) as db:self.assertEqual(p.setup(db,{})["classification"],"PINNED_AETHER464_REPLAY_INVALID_HOLD")
 def test_invalid_proposal(self):
    with p.connect(self.path) as db:self.assertEqual(p.propose(db,"",p.GENESIS,"a"*64)["classification"],"PROPOSAL_INPUT_INVALID_HOLD")
if __name__=="__main__":unittest.main()
