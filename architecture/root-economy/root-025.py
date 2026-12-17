"""OaSIs ROOT-025. Run with python3 root-025.py. Only temporary synthetic ledgers."""
from collections import Counter
from contextlib import closing
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
import sqlite3
import sys
import tempfile

# A separate fixture issuer defines obligations before any worker is started.
# Each tuple names a synthetic participant, month, category and exact cents.
A = ("carbon-A", "2026-12", "foundation", 20000)
B = ("carbon-B", "2026-12", "foundation", 20000)
BONUS = ("carbon-A", "2026-12", "bonus", 2500)
PRIOR = ("carbon-A", "2026-11", "foundation", 20000)
GRANTS = (A, B, BONUS, PRIOR)
DDL = """
CREATE TABLE pool(id INTEGER PRIMARY KEY CHECK(id=1), cash INTEGER NOT NULL CHECK(cash>=0)) STRICT;
CREATE TABLE approvals(
 citizen TEXT, month TEXT, kind TEXT, cents INTEGER NOT NULL CHECK(cents>0),
 active INTEGER NOT NULL CHECK(active IN (0,1)),
 PRIMARY KEY(citizen,month,kind), UNIQUE(citizen,month,kind,cents)
) STRICT;
CREATE TABLE receipts(
 citizen TEXT, month TEXT, kind TEXT, cents INTEGER NOT NULL CHECK(cents>0),
 PRIMARY KEY(citizen,month,kind),
 FOREIGN KEY(citizen,month,kind,cents) REFERENCES approvals(citizen,month,kind,cents)
) STRICT;
"""
KEY = " WHERE citizen=? AND month=? AND kind=?"

def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=20)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=FULL")
    return db

def prepare(path, opening, revoked=False):
    with closing(connect(path)) as db:
        db.executescript(DDL)
        db.execute("INSERT INTO pool VALUES(1,?)", (opening,))
        db.executemany("INSERT INTO approvals VALUES(?,?,?,?,?)",
                       [(*g, int(not (revoked and g == A))) for g in GRANTS])

def propose(db, request):
    """Return only after commit. The caller cannot specify its own approval flag."""
    if (type(request) is not tuple or len(request) != 4
            or any(type(x) is not str or not x for x in request[:3])
            or type(request[3]) is not int or not 0 < request[3] < 2**63):
        return "INVALID"
    key, amount = request[:3], request[3]
    with db:
        db.execute("BEGIN IMMEDIATE")
        approval = db.execute("SELECT cents,active FROM approvals"+KEY, key).fetchone()
        if approval != (amount, 1):
            return "REFUSE"
        old = db.execute("SELECT cents FROM receipts"+KEY, key).fetchone()
        if old is not None:
            return "ACK" if old == (amount,) else "REFUSE"
        changed = db.execute("UPDATE pool SET cash=cash-? WHERE id=1 AND cash>=?",
                             (amount, amount)).rowcount
        if changed != 1:
            return "UNFUNDED"
        db.execute("INSERT INTO receipts VALUES(?,?,?,?)", request)
        return "COMMIT"

def state(path):
    with closing(connect(path)) as db:
        return (db.execute("SELECT cash FROM pool WHERE id=1").fetchone()[0],
                db.execute("SELECT * FROM receipts ORDER BY 1,2,3").fetchall(),
                db.execute("SELECT * FROM approvals ORDER BY 1,2,3").fetchall(),
                db.execute("PRAGMA integrity_check").fetchall(),
                db.execute("PRAGMA foreign_key_check").fetchall())

def start_workers(barrier):
    global gate
    gate = barrier

def race(path, request):
    with closing(connect(path)) as db:
        gate.wait(30)
        return propose(db, request)

checks = Counter()
def check(group, test):
    if not test:
        raise AssertionError(group)
    checks[group] += 1

def controls(folder):
    path = folder / "controls.db"
    prepare(path, 62500)
    def submit(req, expected):
        before = state(path)
        with closing(connect(path)) as db:
            check("control_decision", propose(db, req) == expected)
        after = state(path)
        if expected == "COMMIT":
            check("control_effect", after == (before[0]-req[3], sorted(before[1]+[req]), *before[2:]))
        else:
            check("control_unchanged", before == after)
    # Invalid amounts and mismatched keys arrive before any valid request.
    for amount in (0, -1, True, 20000.0, "20000", None, 2**63):
        submit((*A[:3], amount), "INVALID")
    for req in (("unknown", *A[1:]), (A[0],"2027-01",*A[2:]),
                (*A[:2],"other",A[3]), (*A[:3],20001), (*A[:3],19999)):
        submit(req, "REFUSE")
    # Force a failure between debit and receipt to exercise rollback.
    before = state(path)
    with closing(connect(path)) as db:
        db.execute("""CREATE TEMP TRIGGER stop BEFORE INSERT ON receipts
                      BEGIN SELECT RAISE(ABORT, 'injected'); END""")
        try:
            propose(db, A)
        except sqlite3.IntegrityError as e:
            check("injected_abort", str(e) == "injected" and not db.in_transaction)
        else:
            raise AssertionError("missing abort")
    check("rollback_after_debit", state(path) == before)
    for req in GRANTS:
        submit(req, "COMMIT")
    submit(A, "ACK")
    submit((*A[:3],20001), "REFUSE")
    with closing(connect(path)) as issuer:
        issuer.execute("UPDATE approvals SET active=0"+KEY, A[:3])
    submit(A, "REFUSE")
    check("revocation_retains_history", state(path)[:2] == (0, sorted(GRANTS)))

def qualify():
    ctx = mp.get_context("spawn")
    totals = {}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        controls(folder)
        tests = [
            ("mixed", 20000, [A, (*A[:3],20001)]*4, dict(COMMIT=1, ACK=3, REFUSE=4)),
            ("revoked", 20000, [A]*8, dict(REFUSE=8)),
            ("short_by_one_cent", 19999, [A]*8, dict(UNFUNDED=8)),
            ("shared_funds", 20000, [A,B]*4, dict(COMMIT=1, ACK=3, UNFUNDED=4)),
            ("both_funded", 40000, [A,B]*4, dict(COMMIT=2, ACK=6)),
        ]
        with ProcessPoolExecutor(8, mp_context=ctx, initializer=start_workers,
                                 initargs=(ctx.Barrier(8),)) as pool:
            for name, cash, proposals, expected in tests:
                outcomes = Counter()
                for i in range(8):
                    path = folder / f"{name}-{i}.db"
                    prepare(path, cash, name == "revoked")
                    initial = state(path)
                    reqs = proposals[i:] + proposals[:i]
                    replies = list(pool.map(race, [path]*8, reqs, chunksize=1))
                    counts = Counter(replies)
                    outcomes.update(counts)
                    committed = sorted(q for q,r in zip(reqs,replies) if r=="COMMIT")
                    final = state(path)
                    balance, rows, approvals, integrity, fk = final
                    check("decision_counts", counts == expected)
                    check("authorization_preserved", approvals == initial[2])
                    check("every_commit_authorized", all((*q, 1) in initial[2] for q in committed))
                    check("receipts_match_commits", rows == committed)
                    check("unique_per_obligation", len(rows) == len({x[:3] for x in rows}))
                    check("capital_conserved", balance >= 0 and balance+sum(r[3] for r in rows)==cash)
                    check("ack_matches_receipt", all(q in rows for q,r in zip(reqs,replies) if r=="ACK"))
                    check("refusal_matches_policy", all((r=="REFUSE") == ((*q,1) not in initial[2])
                                                       for q,r in zip(reqs,replies)))
                    check("unfunded_has_no_receipt", all(q not in rows and balance < q[3]
                                                        for q,r in zip(reqs,replies) if r=="UNFUNDED"))
                    check("integrity", integrity == [("ok",)] and not fk)
                    with closing(connect(path)) as db:
                        retry = [propose(db,q) for q in reqs]
                    check("reopened_decisions", retry == ["ACK" if r=="COMMIT" else r for r in replies])
                    check("reopened_unchanged", state(path) == final)
                totals[name] = dict(outcomes)
    return dict(bound="ROOT-025", source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                python=sys.version.split()[0], sqlite=sqlite3.sqlite_version, processes=8,
                concurrent_trials=len(tests)*8, race_requests=sum(map(lambda x:sum(x.values()),totals.values())),
                race_outcomes=totals, reopened_retries=len(tests)*64, checks=dict(checks),
                passed=sum(checks.values()), failures=0)

if __name__ == "__main__":
    print(json.dumps(qualify(), indent=2, sort_keys=True))
