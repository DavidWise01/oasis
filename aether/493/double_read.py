"""AETHER-493 — two independent read attempts per challenged ZIP session.

The transport is injected. Fixture parity does not prove independent archive
custody, original AETHER-444 acquisition, or remotely controlled signatures.
No archive is extracted; all outcomes retain HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
import json, re, io, zipfile
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX=re.compile(r"^[0-9a-f]{64}$")
MAX_BYTES=2*1024*1024
MAX_CHUNKS=1024
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Keeper:
    custodian:str
    domain:str
    key_id:str
    public_key:bytes
    enrollment_sha256:str
    def digest(self):
        return sha256(canonical({"protocol":"AETHER-493-ENROLL-v1",
            "custodian":self.custodian,"domain":self.domain,"key_id":self.key_id,
            "public_key":self.public_key.hex()})).hexdigest()

@dataclass(frozen=True)
class Receipt:
    custodian:str
    domain:str
    key_id:str
    artifact_id:int
    original_zip_sha256:str
    archive_length:int
    frozen_head_sha256:str
    session_id:str
    session_nonce:str
    attempt:int
    attempt_nonce:str
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-493-v1","custodian":self.custodian,
            "domain":self.domain,"key_id":self.key_id,"artifact_id":self.artifact_id,
            "original_zip_sha256":self.original_zip_sha256,
            "archive_length":self.archive_length,"frozen_head_sha256":self.frozen_head_sha256,
            "session_id":self.session_id,"session_nonce":self.session_nonce,
            "attempt":self.attempt,"attempt_nonce":self.attempt_nonce}

def verdict(code,verified=0,disputes=None):
    return {"phase":"AETHER-493","classification":code,
       "verified_attempts":verified,"disputes":disputes or [],
       "exact_zip_parity_verified":False,"remote_transport_operated":False,
       "independently_retained_archive_verified":False,
       "independent_custodians_verified":False,
       "historical_repair_authorized":False,"recovery_authorized":False,
       "accepted_witnesses":0,"authority":"HOLD"}

def acquire_chunks(iterable):
    if not hasattr(iterable,"__iter__") or isinstance(iterable,(bytes,str)):
        raise ValueError("invalid stream")
    parts=[];length=0
    for number,chunk in enumerate(iterable,1):
        if number>MAX_CHUNKS or not isinstance(chunk,bytes) or not chunk:
            raise ValueError("invalid or excessive chunks")
        length+=len(chunk)
        if length>MAX_BYTES: raise ValueError("oversized stream")
        parts.append(chunk)
    if not parts:raise ValueError("empty stream")
    return b"".join(parts)

def valid_zip(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data),"r") as z:
            entries=z.infolist()
            if not entries or len(entries)>256:return False
            if any(e.file_size>MAX_BYTES or e.flag_bits&1 for e in entries):
                return False
            return z.testzip() is None
    except (zipfile.BadZipFile,RuntimeError,ValueError,OSError,OverflowError,NotImplementedError):
        return False

def qualify(keepers,challenges,transport,*,artifact_id,original_zip_sha256,
            frozen_head_sha256):
    if type(artifact_id) is not int or artifact_id<1 or not all(
        isinstance(s,str) and HEX.fullmatch(s) for s in (original_zip_sha256,frozen_head_sha256)):
        raise ValueError("bad original challenge")
    if not isinstance(keepers,(list,tuple)) or len(keepers)!=3 or not all(isinstance(k,Keeper) for k in keepers):
        return verdict("THREE_KEEPERS_REQUIRED_HOLD")
    for k in keepers:
        if not all(isinstance(x,str) and x for x in (k.custodian,k.domain,k.key_id)) or (
            k.domain=="github.com" or not isinstance(k.public_key,bytes) or len(k.public_key)!=32
            or k.enrollment_sha256!=k.digest()):
            return verdict("UNTRUSTED_KEEPER_ENROLLMENT_HOLD")
    if any(len(set(getattr(k,attr) for k in keepers))!=3 for attr in
           ("custodian","domain","key_id","public_key")):
        return verdict("CLONED_CUSTODIAN_OR_KEY_HOLD")
    if not isinstance(challenges,dict) or set(challenges)!={k.custodian for k in keepers}:
        return verdict("CHALLENGES_MISSING_HOLD")
    seen_nonces=set()
    for value in challenges.values():
        if not isinstance(value,dict) or len(value)!=2:
            return verdict("TWO_SESSIONS_REQUIRED_HOLD")
        for session,entry in value.items():
            if (not isinstance(session,str) or len(session)<8 or
                not isinstance(entry,tuple) or len(entry)!=3 or
                not all(isinstance(v,str) and len(v)>=24 for v in entry)):
                return verdict("INVALID_CHALLENGE_HOLD")
            if len(set(entry))!=3 or any(v in seen_nonces for v in entry):
                return verdict("NONCE_REUSE_HOLD")
            seen_nonces.update(entry)
    if not callable(transport):return verdict("EXTERNAL_TRANSPORT_UNCONFIGURED_HOLD")
    count=0
    for keeper in keepers:
        for session,entry in challenges[keeper.custodian].items():
            session_nonce=entry[0]; snapshots=[]
            for attempt in (1,2):
                nonce=entry[attempt]
                try:
                    stream,receipt=transport(keeper,session,session_nonce,attempt,nonce)
                except Exception:
                    return verdict("INTERRUPTED_TRANSFER_QUARANTINE_HOLD",count)
                try:
                    data=acquire_chunks(stream)
                except (ValueError,TypeError,RuntimeError,OSError):
                    return verdict("INCOMPLETE_OR_OVERSIZED_TRANSFER_HOLD",count)
                if not valid_zip(data):
                    return verdict("INVALID_ZIP_TRANSFER_HOLD",count)
                hashval=sha256(data).hexdigest()
                if hashval!=original_zip_sha256:
                    return verdict("ORIGINAL_ZIP_BYTES_FORK_HOLD",count)
                if not isinstance(receipt,Receipt):
                    return verdict("SIGNED_RECEIPT_MISSING_HOLD",count)
                if (receipt.custodian,receipt.domain,receipt.key_id)!=(
                    keeper.custodian,keeper.domain,keeper.key_id):
                    return verdict("CUSTODIAN_IDENTITY_SUBSTITUTION_HOLD",count)
                if (receipt.artifact_id!=artifact_id or
                    receipt.original_zip_sha256!=original_zip_sha256 or
                    type(receipt.archive_length) is not int or receipt.archive_length!=len(data)
                    or receipt.frozen_head_sha256!=frozen_head_sha256):
                    return verdict("SIGNED_ARCHIVE_ANCESTRY_FORK_HOLD",count)
                if (receipt.session_id,receipt.session_nonce,receipt.attempt,receipt.attempt_nonce)!=(
                    session,session_nonce,attempt,nonce):
                    return verdict("STALE_ATTEMPT_OR_NONCE_REPLAY_HOLD",count)
                try:
                    Ed25519PublicKey.from_public_bytes(keeper.public_key).verify(
                        receipt.signature,canonical(receipt.payload()))
                except (InvalidSignature,ValueError,TypeError,AttributeError):
                    return verdict("SIGNATURE_INVALID_HOLD",count)
                count+=1
                snapshots.append(hashval)
            if len(set(snapshots))!=1:
                return verdict("DOUBLE_READ_PARITY_FORK_HOLD",count)
    final=verdict("DOUBLE_READ_ZIP_PARITY_CUSTODY_UNPROVEN_HOLD",count)
    final["exact_zip_parity_verified"]=True
    return final
