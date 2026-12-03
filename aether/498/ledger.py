"""AETHER-498 — persistent append-only signed acquisition receipt ledger.

The ledger is locally mutable by its filesystem owner. SHA-256 and Ed25519
provide tamper evidence relative to an externally held expected tip, NOT
independent custody, independent rollback prevention, or recovery authority.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl, json, os, re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

HEX=re.compile(r"^[0-9a-f]{64}$")
ZERO="0"*64
MAX_RECORDS=1024
MAX_LINE=16384
def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def digest(obj):
    return sha256(canonical(obj)).hexdigest()
def verdict(code, count=0, head=ZERO):
    return {"phase":"AETHER-498","classification":code,
            "verified_records":count,"ledger_head":head,"authority":"HOLD",
            "accepted_witnesses":0,"external_anchor_verified":False,
            "independent_custody_verified":False,"recovery_authorized":False,
            "historical_repair_authorized":False}
@dataclass(frozen=True)
class Pin:
    custodian:str
    key_id:str
    public_key:bytes
    enrollment_hash:str
    def enrollment(self):
        return digest({"protocol":"AETHER-498-ENROLL-v1","custodian":self.custodian,
                       "key_id":self.key_id,"public_key":self.public_key.hex()})
@dataclass(frozen=True)
class SignedReceipt:
    custodian:str
    key_id:str
    artifact_id:int
    original_zip_sha256:str
    byte_count:int
    frozen_head_sha256:str
    session_id:str
    nonce:str
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-498-RECEIPT-v1","custodian":self.custodian,
          "key_id":self.key_id,"artifact_id":self.artifact_id,
          "original_zip_sha256":self.original_zip_sha256,"byte_count":self.byte_count,
          "frozen_head_sha256":self.frozen_head_sha256,"session_id":self.session_id,
          "nonce":self.nonce}
def pins_valid(pins):
    return (isinstance(pins,(list,tuple)) and len(pins)==2 and
        all(isinstance(p,Pin) and isinstance(p.custodian,str) and bool(p.custodian)
            and isinstance(p.key_id,str) and bool(p.key_id)
            and isinstance(p.public_key,bytes) and len(p.public_key)==32
            and p.enrollment_hash==p.enrollment() for p in pins) and
        len({p.custodian for p in pins})==2 and
        len({p.key_id for p in pins})==2 and
        len({p.public_key for p in pins})==2)
def signed_valid(receipt,pins,artifact_id,original_zip_sha256,frozen_head_sha256):
    if not isinstance(receipt,SignedReceipt):return False
    p=next((p for p in pins if p.custodian==receipt.custodian),None)
    if p is None or receipt.key_id!=p.key_id:return False
    if (type(receipt.artifact_id) is not int or receipt.artifact_id!=artifact_id
        or receipt.original_zip_sha256!=original_zip_sha256
        or type(receipt.byte_count) is not int or not 1<=receipt.byte_count<=2097152
        or receipt.frozen_head_sha256!=frozen_head_sha256
        or not isinstance(receipt.session_id,str) or len(receipt.session_id)<8
        or not isinstance(receipt.nonce,str) or len(receipt.nonce)<24
        or not isinstance(receipt.signature,bytes)):return False
    try:
        Ed25519PublicKey.from_public_bytes(p.public_key).verify(
            receipt.signature,canonical(receipt.payload()))
        return True
    except (InvalidSignature,ValueError,TypeError,AttributeError):return False

class Quarantine(Exception):
    def __init__(self,classification):
        super().__init__(classification)
        self.classification=classification

def _scan(raw,pins,artifact_id,original_zip_sha256,frozen_head_sha256):
    if raw and not raw.endswith(b"\n"):
        raise Quarantine("INTERRUPTED_OR_TRUNCATED_LINE_HOLD")
    lines=raw[:-1].split(b"\n") if raw else []
    if len(lines)>MAX_RECORDS:raise Quarantine("LEDGER_CAPACITY_HOLD")
    parent=ZERO;nonces=set();sessions=set();custodians=set()
    for index,line in enumerate(lines):
        if not line or len(line)>MAX_LINE:raise Quarantine("INVALID_RECORD_SIZE_HOLD")
        try:
            record=json.loads(line)
            if canonical(record)!=line:raise ValueError("noncanonical")
            if set(record)!={"index","previous","receipt","signature_hex","digest"}:
                raise ValueError("fields")
            if type(record["index"]) is not int or record["index"]!=index:
                raise Quarantine("REORDERED_OR_DELETED_RECORD_HOLD")
            if record["previous"]!=parent:raise Quarantine("HISTORICAL_PARENT_FORK_HOLD")
            payload=record["receipt"]
            if not isinstance(payload,dict):raise ValueError("payload")
            if set(payload)!={"protocol","custodian","key_id","artifact_id",
                             "original_zip_sha256","byte_count","frozen_head_sha256",
                             "session_id","nonce"} or payload["protocol"]!="AETHER-498-RECEIPT-v1":
                raise ValueError("receipt protocol or fields")
            signed_fields={k:v for k,v in payload.items() if k!="protocol"}
            receipt=SignedReceipt(**signed_fields,signature=bytes.fromhex(record["signature_hex"]))
            if not signed_valid(receipt,pins,artifact_id,original_zip_sha256,frozen_head_sha256):
                raise Quarantine("INVALID_HISTORICAL_SIGNATURE_HOLD")
            identity=(receipt.custodian,receipt.session_id)
            if identity in sessions or receipt.nonce in nonces:
                raise Quarantine("CONSUMED_CHALLENGE_REPLAY_HOLD")
            sessions.add(identity);nonces.add(receipt.nonce);custodians.add(receipt.custodian)
            body={k:record[k] for k in ("index","previous","receipt","signature_hex")}
            if record["digest"]!=digest(body):
                raise Quarantine("HISTORICAL_DIGEST_FORK_HOLD")
            parent=record["digest"]
        except Quarantine:raise
        except (ValueError,TypeError,KeyError,UnicodeError,OverflowError) as exc:
            raise Quarantine("CORRUPTED_OR_NONCANONICAL_RECORD_HOLD") from exc
    return len(lines),parent,sessions,nonces,custodians

class Ledger:
    def __init__(self,path,pins,*,artifact_id,original_zip_sha256,frozen_head_sha256):
        if (not pins_valid(pins) or type(artifact_id) is not int or artifact_id<1
            or not all(isinstance(x,str) and HEX.fullmatch(x) for x in
                       (original_zip_sha256,frozen_head_sha256))):
            raise ValueError("invalid immutable enrollment or archive")
        self.path=Path(path)
        self.pins=tuple(pins)
        self.artifact_id=artifact_id
        self.original_zip_sha256=original_zip_sha256
        self.frozen_head_sha256=frozen_head_sha256
    def _read(self,fd):
        os.lseek(fd,0,os.SEEK_SET)
        size=os.fstat(fd).st_size
        if size>MAX_RECORDS*MAX_LINE:raise Quarantine("LEDGER_CAPACITY_HOLD")
        buf=bytearray()
        while len(buf)<size:
            block=os.read(fd,min(65536,size-len(buf)))
            if not block:raise Quarantine("INCOMPLETE_LEDGER_READ_HOLD")
            buf.extend(block)
        return bytes(buf)
    def _scan(self,raw):
        return _scan(raw,self.pins,self.artifact_id,
                     self.original_zip_sha256,self.frozen_head_sha256)
    def _operate(self,write,receipt=None,expected_head=None,expected_count=None):
        if expected_head is not None and (not isinstance(expected_head,str)
            or not HEX.fullmatch(expected_head)):
            return verdict("INVALID_EXPECTED_ANCHOR_HOLD")
        if expected_count is not None and (type(expected_count) is not int or expected_count<0):
            return verdict("INVALID_EXPECTED_ANCHOR_HOLD")
        fd=None
        try:
            # A local advisory flock prevents cooperating writers from interleaving.
            fd=os.open(self.path,os.O_RDWR|os.O_CREAT,0o600)
            fcntl.flock(fd,fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            count,head,sessions,nonces,custodians=self._scan(self._read(fd))
            if expected_head is not None and head!=expected_head:
                return verdict("EXPECTED_HISTORICAL_ANCHOR_FORK_HOLD",count,head)
            if expected_count is not None and count!=expected_count:
                return verdict("EXPECTED_HISTORY_LENGTH_FORK_HOLD",count,head)
            if not write:
                return verdict("LOCAL_REPLAY_PARITY_CUSTODY_UNPROVEN_HOLD",count,head)
            if count>=MAX_RECORDS:return verdict("LEDGER_CAPACITY_HOLD",count,head)
            if not signed_valid(receipt,self.pins,self.artifact_id,
                                self.original_zip_sha256,self.frozen_head_sha256):
                return verdict("INVALID_SIGNED_RECEIPT_HOLD",count,head)
            if (receipt.custodian,receipt.session_id) in sessions or receipt.nonce in nonces:
                return verdict("CONSUMED_CHALLENGE_REPLAY_HOLD",count,head)
            body={"index":count,"previous":head,"receipt":receipt.payload(),
                  "signature_hex":receipt.signature.hex()}
            record=dict(body,digest=digest(body))
            line=canonical(record)+b"\n"
            if len(line)>MAX_LINE:return verdict("INVALID_RECORD_SIZE_HOLD",count,head)
            os.lseek(fd,0,os.SEEK_END)
            written=os.write(fd,line)
            if written!=len(line):return verdict("INTERRUPTED_LEDGER_WRITE_HOLD",count,head)
            os.fsync(fd)
            return verdict("SIGNED_RECEIPT_APPEND_CUSTODY_UNPROVEN_HOLD",count+1,record["digest"])
        except Quarantine as err:
            return verdict(err.classification)
        except (OSError,ValueError,TypeError):
            return verdict("STORAGE_FAILURE_QUARANTINE_HOLD")
        finally:
            if fd is not None:
                try:fcntl.flock(fd,fcntl.LOCK_UN)
                finally:os.close(fd)
    def replay(self,*,expected_head=None,expected_count=None):
        return self._operate(False,expected_head=expected_head,expected_count=expected_count)
    def append(self,receipt,*,expected_head,expected_count):
        if expected_head is None or expected_count is None:
            return verdict("EXPECTED_ANCHOR_REQUIRED_HOLD")
        return self._operate(True,receipt,expected_head,expected_count)
