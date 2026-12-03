"""AETHER-485: local stand-in for an external durable admission service.

SQLite serializes cooperating processes, retains ADMIT + DENY events and signs
each chained receipt. This does NOT implement remotely administered custody;
the signing key and database remain caller-owned fixtures. Historical finality
requires an independently retained head outside this store.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import sqlite3
from pathlib import Path
from contextlib import closing
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

ZERO="0"*64
def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(v):return sha256(canonical(v)).hexdigest()

@dataclass(frozen=True)
class Admission:
    artifact_id:int
    original_sha256:str
    nonce_sha256:str
    challenge_id:str
    def valid(self):
        return (type(self.artifact_id) is int and self.artifact_id>0 and
                isinstance(self.original_sha256,str) and len(self.original_sha256)==64 and
                isinstance(self.nonce_sha256,str) and len(self.nonce_sha256)==64 and
                all(c in "0123456789abcdef" for c in self.original_sha256+self.nonce_sha256) and
                isinstance(self.challenge_id,str) and len(self.challenge_id)>=16)

def state(code,**kwargs):
    return {"phase":"AETHER-485","classification":code,"authority":"HOLD",
            "accepted_witnesses":0,"independent_external_custody_verified":False,
            "external_atomic_admission_verified":False,"historical_repair_authorized":False,
            "recovery_authorized":False,**kwargs}

def db(path):
    c=sqlite3.connect(str(path),timeout=8,isolation_level=None)
    c.execute("PRAGMA busy_timeout=8000")
    c.execute("PRAGMA synchronous=FULL")
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, nonce TEXT NOT NULL, payload TEXT NOT NULL, signature TEXT NOT NULL, head TEXT NOT NULL)")
    return c

def read_events(c):
    rows=c.execute("SELECT seq,nonce,payload,signature,head FROM events ORDER BY seq").fetchall()
    return rows

def verify_rows(rows, public_key, pinned_head=None):
    head=ZERO;spent=set();denied=0
    for n,(seq,nonce,payload,sig,recorded_head) in enumerate(rows,1):
        if type(seq) is not int or seq!=n:return state("HISTORY_SEQUENCE_FORK_HOLD",checked=n-1)
        try:
            p=json.loads(payload)
            if not isinstance(p,dict) or set(p)!={"protocol","seq","nonce","artifact_id","original_sha256","challenge_id","decision","previous_head"}:
                raise ValueError("schema")
            signature=bytes.fromhex(sig)
            expected_head=sha256(bytes.fromhex(head)+canonical(p)+signature).hexdigest()
            if (p["protocol"]!="AETHER-485-v1" or p["seq"]!=n or p["nonce"]!=nonce or
                p["previous_head"]!=head or recorded_head!=expected_head or
                p["decision"] not in ("ADMIT","DENY") or
                type(p["artifact_id"]) is not int or p["artifact_id"]<1 or
                not isinstance(p["original_sha256"],str) or len(p["original_sha256"])!=64):
                return state("HISTORY_ANCESTRY_FORK_HOLD",checked=n-1)
            Ed25519PublicKey.from_public_bytes(public_key).verify(signature,canonical(p))
        except (ValueError,TypeError,KeyError,InvalidSignature):
            return state("HISTORY_SIGNATURE_OR_STRUCTURE_FORK_HOLD",checked=n-1)
        if p["decision"]=="ADMIT":
            if nonce in spent:return state("DUPLICATE_SIGNED_ADMISSION_HOLD",checked=n)
            spent.add(nonce)
        else:
            if nonce not in spent:return state("DENIAL_WITHOUT_ADMISSION_HOLD",checked=n)
            denied+=1
        head=expected_head
    if pinned_head is not None and pinned_head!=head:
        return state("INDEPENDENT_HEAD_CHALLENGE_FORK_HOLD",checked=len(rows),head=head)
    return state("SIGNED_LOCAL_HISTORY_CUSTODY_UNPROVEN_HOLD",checked=len(rows),head=head,denials=denied)

def transact(path,admission,key):
    if not isinstance(admission,Admission) or not admission.valid():
        return state("INVALID_ADMISSION_HOLD")
    if not isinstance(key,Ed25519PrivateKey):
        return state("SIGNER_UNAVAILABLE_HOLD")
    if not isinstance(path,Path) or path.is_symlink() or not path.parent.is_dir():
        return state("LOCAL_DATABASE_UNAVAILABLE_HOLD")
    public_key=key.public_key().public_bytes_raw()
    try:
        with closing(db(path)) as c:
            c.execute("BEGIN IMMEDIATE")
            rows=read_events(c)
            prior=verify_rows(rows,public_key)
            if prior["classification"]!="SIGNED_LOCAL_HISTORY_CUSTODY_UNPROVEN_HOLD":
                c.execute("ROLLBACK")
                return prior
            nonce=admission.nonce_sha256
            previous=prior["head"]
            duplicate=any(row[1]==nonce and json.loads(row[2])["decision"]=="ADMIT" for row in rows)
            decision="DENY" if duplicate else "ADMIT"
            p={"protocol":"AETHER-485-v1","seq":len(rows)+1,"nonce":nonce,
               "artifact_id":admission.artifact_id,"original_sha256":admission.original_sha256,
               "challenge_id":admission.challenge_id,"decision":decision,"previous_head":previous}
            signature=key.sign(canonical(p))
            head=sha256(bytes.fromhex(previous)+canonical(p)+signature).hexdigest()
            c.execute("INSERT INTO events VALUES (?,?,?,?,?)",
                      (len(rows)+1,nonce,canonical(p).decode(),signature.hex(),head))
            c.execute("COMMIT")
        return state("SIGNED_LOCAL_"+decision+"_RETAINED_CUSTODY_UNPROVEN_HOLD",
                     sequence=len(rows)+1,head=head,decision=decision)
    except (sqlite3.Error,OSError,ValueError):
        return state("LOCAL_ADMISSION_OUTCOME_UNCERTAIN_HOLD")

def readback(path,public_key,pinned_head=None):
    if not isinstance(path,Path) or path.is_symlink() or not path.is_file():
        return state("LOCAL_HISTORY_UNAVAILABLE_HOLD")
    try:
        with closing(sqlite3.connect(f"file:{path}?mode=ro",uri=True,timeout=8)) as c:
            return verify_rows(read_events(c),public_key,pinned_head)
    except (sqlite3.Error,OSError):
        return state("LOCAL_READBACK_FAILED_HOLD")
