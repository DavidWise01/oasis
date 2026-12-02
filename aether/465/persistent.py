"""AETHER-465: SQLite transactional quarantine ledger, local authority only.

SQLite BEGIN IMMEDIATE serializes competing writers on one database file.
Neither its lock nor hash chain establishes independently retained custody.
"""
import argparse,hashlib,json,os,sqlite3,time
from pathlib import Path

GENESIS="fe76a2539ddb855113d5bbfd700ee818cc6d53db86c0426fc68c2548f207a40c"
MANIFEST="9dd0a3e264238cfba167685825229f817b71842cd6e3b73e820c6150069eae79"
REGISTRY="6b85ebb7de4eedc1b2cc14d44c244df06a40cf8845b3a13e89b2c7800ea282e1"
PREVIOUS="QUARANTINE_GENESIS_REPLAYED_NO_PROPOSALS_HOLD"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,"distinct_custody_domains":1}

def canon(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(value):return hashlib.sha256(value).hexdigest()
def hex64(value):return type(value) is str and len(value)==64 and all(c in "0123456789abcdef" for c in value)
def outcome(name,**kw):return {**HOLD,"classification":name,**kw}
def prior_valid(r):
    return (type(r) is dict and r.get("classification")==PREVIOUS and r.get("original_head_sha256")==GENESIS
            and r.get("source_manifest_sha256")==MANIFEST and r.get("accepted_registry_sha256")==REGISTRY
            and r.get("accepted_witness_count")==0 and r.get("independently_atomic_storage_verified") is False
            and all(type(r.get(k)) is type(v) and r[k]==v for k,v in HOLD.items()))

def connect(path):
    db=sqlite3.connect(str(path),isolation_level=None,timeout=5)
    db.execute("PRAGMA busy_timeout=5000")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA foreign_keys=ON")
    return db

def setup(db,previous):
    if not prior_valid(previous):return outcome("PINNED_AETHER464_REPLAY_INVALID_HOLD")
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute("CREATE TABLE IF NOT EXISTS anchor (singleton INTEGER PRIMARY KEY CHECK(singleton=1), genesis TEXT NOT NULL, manifest TEXT NOT NULL, registry TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS quarantined (sequence INTEGER PRIMARY KEY, operation_id TEXT NOT NULL UNIQUE, prior_head TEXT NOT NULL, proposal_sha256 TEXT NOT NULL, receipt_sha256 TEXT NOT NULL UNIQUE, decision TEXT NOT NULL CHECK(decision='QUARANTINED_UNVERIFIED_HOLD'))")
        db.execute("CREATE TABLE IF NOT EXISTS conflicts (conflict_id INTEGER PRIMARY KEY AUTOINCREMENT, operation_id TEXT NOT NULL, expected_head TEXT NOT NULL, actual_head TEXT NOT NULL, proposal_sha256 TEXT NOT NULL, classification TEXT NOT NULL CHECK(classification='STALE_QUARANTINE_HEAD_REJECTED_HOLD'))")
        db.execute("INSERT OR IGNORE INTO anchor VALUES(1,?,?,?)",(GENESIS,MANIFEST,REGISTRY))
        row=db.execute("SELECT genesis,manifest,registry FROM anchor WHERE singleton=1").fetchone()
        if row!=(GENESIS,MANIFEST,REGISTRY):raise ValueError("ANCHOR_FORK")
        check=validate(db)
        if check["classification"]!="LOCAL_TRANSACTION_HISTORY_VALID_HOLD":raise ValueError("HISTORY_FORK")
        db.execute("COMMIT")
    except (sqlite3.DatabaseError,ValueError):
        db.execute("ROLLBACK")
        return outcome("PERSISTENT_ANCHOR_OR_HISTORY_FORK_HOLD")
    return outcome("LOCAL_TRANSACTION_DB_INITIALIZED_HOLD",genesis_head=GENESIS)

def validate(db):
    a=db.execute("SELECT genesis,manifest,registry FROM anchor WHERE singleton=1").fetchone()
    if a!=(GENESIS,MANIFEST,REGISTRY):return outcome("PERSISTENT_ANCHOR_FORK_HOLD")
    prev=GENESIS
    rows=db.execute("SELECT sequence,operation_id,prior_head,proposal_sha256,receipt_sha256,decision FROM quarantined ORDER BY sequence").fetchall()
    for number,(seq,op,parent,proposal,receipt,decision) in enumerate(rows,1):
        if seq!=number or not op or len(op)>128 or not hex64(proposal) or parent!=prev or decision!="QUARANTINED_UNVERIFIED_HOLD":
            return outcome("PERSISTENT_CHAIN_INVALID_HOLD")
        expected=digest(canon({"sequence":seq,"operation_id":op,"prior_head":parent,"proposal_sha256":proposal,"decision":decision}))
        if receipt!=expected:return outcome("PERSISTENT_CHAIN_HASH_FORK_HOLD")
        prev=receipt
    conflicts=db.execute("SELECT COUNT(*) FROM conflicts").fetchone()[0]
    return outcome("LOCAL_TRANSACTION_HISTORY_VALID_HOLD",head_sha256=prev,quarantined_count=len(rows),conflict_count=conflicts,accepted_witness_count=0,atomic_single_sqlite_database=True)

def propose(db,operation_id,expected_head,proposal_sha256):
    if type(operation_id) is not str or not 1<=len(operation_id)<=128 or not hex64(expected_head) or not hex64(proposal_sha256):
        return outcome("PROPOSAL_INPUT_INVALID_HOLD")
    try:
        db.execute("BEGIN IMMEDIATE")
        state=validate(db)
        if state["classification"]!="LOCAL_TRANSACTION_HISTORY_VALID_HOLD":
            db.execute("ROLLBACK");return outcome("PERSISTENT_HISTORY_FORK_HOLD")
        existing=db.execute("SELECT proposal_sha256,receipt_sha256,prior_head FROM quarantined WHERE operation_id=?",(operation_id,)).fetchone()
        if existing:
            db.execute("COMMIT")
            if existing[0]==proposal_sha256 and existing[2]==expected_head:
                return outcome("EXACT_PROPOSAL_REPLAY_NO_WRITE_HOLD",head_sha256=state["head_sha256"],proposal_receipt_sha256=existing[1],accepted_witness_count=0)
            return outcome("OPERATION_ID_REUSE_REJECTED_HOLD",head_sha256=state["head_sha256"],accepted_witness_count=0)
        actual=state["head_sha256"]
        if expected_head!=actual:
            db.execute("INSERT INTO conflicts(operation_id,expected_head,actual_head,proposal_sha256,classification) VALUES(?,?,?,?,'STALE_QUARANTINE_HEAD_REJECTED_HOLD')",(operation_id,expected_head,actual,proposal_sha256))
            db.execute("COMMIT")
            return outcome("STALE_QUARANTINE_HEAD_REJECTED_HOLD",expected_head_sha256=expected_head,actual_head_sha256=actual,accepted_witness_count=0)
        sequence=state["quarantined_count"]+1
        receipt=digest(canon({"sequence":sequence,"operation_id":operation_id,"prior_head":actual,
                              "proposal_sha256":proposal_sha256,"decision":"QUARANTINED_UNVERIFIED_HOLD"}))
        db.execute("INSERT INTO quarantined VALUES(?,?,?,?,?,'QUARANTINED_UNVERIFIED_HOLD')",(sequence,operation_id,actual,proposal_sha256,receipt))
        db.execute("COMMIT")
        return outcome("PROPOSAL_PERSISTED_QUARANTINED_HOLD",head_sha256=receipt,sequence=sequence,accepted_witness_count=0)
    except sqlite3.DatabaseError:
        if db.in_transaction:db.execute("ROLLBACK")
        return outcome("SQLITE_TRANSACTION_FAILURE_HOLD")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True,type=Path)
    p.add_argument("--database",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    try:
        raw=a.source.read_bytes()
        if not 0<len(raw)<=65536:raise ValueError("SOURCE_BOUND")
        source=json.loads(raw)
        a.database.parent.mkdir(parents=True,exist_ok=True)
        with connect(a.database) as db:
            state=setup(db,source)
            if state["classification"]=="LOCAL_TRANSACTION_DB_INITIALIZED_HOLD":
                state=validate(db)
    except (OSError,ValueError,TypeError,sqlite3.DatabaseError):
        state=outcome("PERSISTENT_QUARANTINE_INITIALIZATION_FAILED_HOLD")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.out.exists() or a.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    payload=canon(state)+b"\n"
    with a.out.open("xb") as f:f.write(payload);f.flush();os.fsync(f.fileno())
    if a.out.read_bytes()!=payload:raise SystemExit("READBACK_FAILURE")
    print(state["classification"])
    return 0 if state["classification"]=="LOCAL_TRANSACTION_HISTORY_VALID_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
