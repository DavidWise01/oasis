"""AETHER-482 — cross-process durable nonce consumption with caller-supplied external checkpoint verification.

SQLite serializes cooperating local processes, but deletion or rollback of the
database defeats local permanence. External records here are synthetic claims,
not evidence of remotely retained custody.
"""
from dataclasses import dataclass
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3, json, re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX=re.compile(r"^[0-9a-f]{64}$")
def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def nonce_digest(custodian,artifact_id,nonce):
    if (not isinstance(custodian,str) or not custodian.strip() or type(artifact_id) is not int
        or artifact_id<1 or not isinstance(nonce,str) or not 24<=len(nonce)<=128
        or not nonce.isascii() or not all(c.isalnum() or c in "-_" for c in nonce)):
        raise ValueError("invalid nonce")
    return sha256(canonical({"protocol":"AETHER-482-v1","custodian":custodian,
        "artifact_id":artifact_id,"nonce":nonce})).hexdigest()

def verdict(code,digest=None):
    return {"phase":"AETHER-482","classification":code,"nonce_commitment":digest,
        "local_consumption_verified":False,"external_consumption_verified":False,
        "independent_custody_verified":False,"accepted_witnesses":0,
        "authority":"HOLD","recovery_authorized":False,
        "historical_repair_authorized":False}

def _db(path):
    c=sqlite3.connect(str(path),timeout=5,isolation_level=None)
    c.execute("PRAGMA busy_timeout=5000")
    c.execute("PRAGMA synchronous=FULL")
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE IF NOT EXISTS spent (digest TEXT PRIMARY KEY NOT NULL, custodian TEXT NOT NULL, artifact INTEGER NOT NULL) WITHOUT ROWID")
    return c

def consume(path,custodian,artifact_id,nonce):
    try:digest=nonce_digest(custodian,artifact_id,nonce)
    except ValueError:return verdict("INVALID_NONCE_HOLD")
    if not isinstance(path,Path) or path.is_symlink() or not path.parent.is_dir():
        return verdict("LOCAL_STORE_UNAVAILABLE_HOLD",digest)
    try:
        with closing(_db(path)) as c:
            try:
                c.execute("BEGIN IMMEDIATE")
                c.execute("INSERT INTO spent VALUES (?,?,?)",(digest,custodian,artifact_id))
                c.execute("COMMIT")
            except sqlite3.IntegrityError:
                c.execute("ROLLBACK")
                return verdict("NONCE_DUPLICATE_REJECTED_HOLD",digest)
        return verdict("LOCAL_CONSUMPTION_COMMITTED_CUSTODY_UNPROVEN_HOLD",digest)
    except (sqlite3.Error,OSError):
        return verdict("LOCAL_CONSUMPTION_UNCERTAIN_HOLD",digest)

def readback(path,digest):
    if not isinstance(digest,str) or not HEX.fullmatch(digest):
        return verdict("INVALID_RECEIPT_HOLD")
    if not isinstance(path,Path) or path.is_symlink() or not path.is_file():
        return verdict("LOCAL_STORE_UNAVAILABLE_HOLD",digest)
    try:
        with closing(sqlite3.connect(f"file:{path}?mode=ro",uri=True,timeout=5)) as c:
            row=c.execute("SELECT digest FROM spent WHERE digest=?",(digest,)).fetchone()
    except (sqlite3.Error,OSError):
        return verdict("LOCAL_READBACK_FAILED_HOLD",digest)
    if not row:return verdict("LOCAL_CONSUMPTION_MISSING_HOLD",digest)
    result=verdict("LOCAL_CONSUMPTION_READBACK_CUSTODY_UNPROVEN_HOLD",digest)
    result["local_consumption_verified"]=True
    return result

@dataclass(frozen=True)
class ExternalClaim:
    custodian:str
    domain:str
    key_id:str
    receipt_sha256:str
    historical_head_sha256:str
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-482-EXTERNAL-v1","custodian":self.custodian,
            "domain":self.domain,"key_id":self.key_id,
            "receipt_sha256":self.receipt_sha256,
            "historical_head_sha256":self.historical_head_sha256}

@dataclass(frozen=True)
class ExternalPin:
    custodian:str
    domain:str
    key_id:str
    public_key:bytes

def reconcile(path,digest,claim,pin,expected_head):
    local=readback(path,digest)
    if not local["local_consumption_verified"]:return local
    if not isinstance(claim,ExternalClaim) or not isinstance(pin,ExternalPin):
        return verdict("EXTERNAL_EVIDENCE_UNAVAILABLE_HOLD",digest)
    if (not isinstance(expected_head,str) or not HEX.fullmatch(expected_head)
        or not isinstance(claim.receipt_sha256,str) or not HEX.fullmatch(claim.receipt_sha256)
        or not isinstance(claim.historical_head_sha256,str) or not HEX.fullmatch(claim.historical_head_sha256)
        or not isinstance(claim.signature,bytes) or not isinstance(pin.public_key,bytes)
        or len(pin.public_key)!=32):
        return verdict("EXTERNAL_CLAIM_INVALID_HOLD",digest)
    if (claim.custodian!=pin.custodian or claim.domain!=pin.domain
        or claim.key_id!=pin.key_id or claim.domain=="github.com"):
        return verdict("EXTERNAL_CUSTODIAN_PIN_FORK_HOLD",digest)
    if claim.receipt_sha256!=digest or claim.historical_head_sha256!=expected_head:
        return verdict("EXTERNAL_CONSUMPTION_OR_HEAD_FORK_HOLD",digest)
    try:
        Ed25519PublicKey.from_public_bytes(pin.public_key).verify(
            claim.signature,canonical(claim.payload()))
    except (InvalidSignature,ValueError,TypeError):
        return verdict("EXTERNAL_SIGNATURE_INVALID_HOLD",digest)
    result=verdict("SIGNED_EXTERNAL_CLAIM_CUSTODY_UNPROVEN_HOLD",digest)
    result["local_consumption_verified"]=True
    return result
