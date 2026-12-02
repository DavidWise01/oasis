"""AETHER-466 — SQLite crash-window and independent-process readback laboratory.

Local crash/restart qualification only; never independent external custody.
"""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "465"))
import persistent as p

HOLD = p.HOLD
def verdict(name, **kw):
    return {**HOLD,"classification":name,**kw}

def readback(path):
    if not Path(path).exists():
        return verdict("DATABASE_UNOBSERVED_HOLD")
    db=None
    try:
        db=p.connect(path)
        check=db.execute("PRAGMA quick_check").fetchone()
        if check != ("ok",):
            return verdict("SQLITE_INTEGRITY_FAILURE_HOLD")
        state=p.validate(db)
        if state.get("classification")!="LOCAL_TRANSACTION_HISTORY_VALID_HOLD":
            return verdict("PERSISTENT_HISTORY_FORK_HOLD",history_classification=state["classification"])
        return verdict("RECOVERED_LOCAL_SQLITE_HISTORY_VALID_HOLD",
                       head_sha256=state["head_sha256"],
                       quarantined_count=state["quarantined_count"],
                       conflict_count=state["conflict_count"],
                       accepted_witness_count=0,
                       independent_storage_custody_verified=False)
    except (sqlite3.DatabaseError,OSError,ValueError):
        return verdict("SQLITE_READBACK_UNAVAILABLE_HOLD")
    finally:
        if db is not None: db.close()

def interrupted_writer(path, phase, op, proposal):
    """Invoked only in a child process. Exits 77 deliberately to simulate crash."""
    db=p.connect(path)
    db.execute("BEGIN IMMEDIATE")
    state=p.validate(db)
    if state["classification"]!="LOCAL_TRANSACTION_HISTORY_VALID_HOLD":
        os._exit(78)
    seq=state["quarantined_count"]+1
    parent=state["head_sha256"]
    receipt=p.digest(p.canon({"sequence":seq,"operation_id":op,"prior_head":parent,
        "proposal_sha256":proposal,"decision":"QUARANTINED_UNVERIFIED_HOLD"}))
    db.execute("INSERT INTO quarantined VALUES(?,?,?,?,?,'QUARANTINED_UNVERIFIED_HOLD')",
               (seq,op,parent,proposal,receipt))
    if phase=="before_commit":
        os._exit(77)
    db.execute("COMMIT")
    if phase=="after_commit":
        os._exit(77)
    os._exit(79)

def spawned_readback(path):
    command=[sys.executable,str(Path(__file__).resolve()),"readback","--database",str(path)]
    proc=subprocess.run(command,capture_output=True,text=True,timeout=20)
    if proc.returncode not in (0,2):
        return verdict("SEPARATE_PROCESS_READBACK_FAILED_HOLD")
    try:
        return json.loads(proc.stdout.strip())
    except (ValueError,TypeError):
        return verdict("SEPARATE_PROCESS_READBACK_INVALID_HOLD")

def recover(path,expected_count):
    external=spawned_readback(path)
    if external["classification"]!="RECOVERED_LOCAL_SQLITE_HISTORY_VALID_HOLD":
        return verdict("CROSS_PROCESS_RECOVERY_FAILED_HOLD",detail=external["classification"])
    if external["quarantined_count"]!=expected_count:
        return verdict("RECOVERED_COUNT_FORK_HOLD",observed=external["quarantined_count"],expected=expected_count)
    return verdict("CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD",
                   head_sha256=external["head_sha256"],
                   quarantined_count=external["quarantined_count"],
                   conflict_count=external["conflict_count"],
                   accepted_witness_count=0,
                   independent_storage_custody_verified=False)

def main():
    a=argparse.ArgumentParser()
    subs=a.add_subparsers(dest="action",required=True)
    writer=subs.add_parser("crash");writer.add_argument("--database",required=True);writer.add_argument("--phase",choices=["before_commit","after_commit"],required=True)
    writer.add_argument("--operation-id",default="crash-test");writer.add_argument("--proposal",default="a"*64)
    reader=subs.add_parser("readback");reader.add_argument("--database",required=True)
    recovery=subs.add_parser("recover");recovery.add_argument("--database",required=True);recovery.add_argument("--expected-count",type=int,required=True);recovery.add_argument("--out",type=Path,required=True)
    args=a.parse_args()
    if args.action=="crash":
        if not p.hex64(args.proposal):raise SystemExit(2)
        interrupted_writer(args.database,args.phase,args.operation_id,args.proposal)
    result=readback(args.database) if args.action=="readback" else recover(args.database,args.expected_count)
    rendered=p.canon(result)+b"\n"
    if args.action=="recover":
        args.out.parent.mkdir(parents=True,exist_ok=True)
        if args.out.exists() or args.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
        with args.out.open("xb") as output:
            output.write(rendered);output.flush();os.fsync(output.fileno())
        if args.out.read_bytes()!=rendered:raise SystemExit("READBACK_FAILURE")
    sys.stdout.write(rendered.decode("ascii"))
    return 0 if result["classification"] in ("RECOVERED_LOCAL_SQLITE_HISTORY_VALID_HOLD","CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD") else 2

if __name__=="__main__":raise SystemExit(main())
