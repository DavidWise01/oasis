"""AETHER-492 — exact ZIP byte acquisition and signed custody receipt parity.

The transport callback is injected, not an independently operated service.
Valid Ed25519 signatures and byte hashes do not prove external custody.
No archive contents are executed or extracted. All verdicts retain HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
import io,json,re,zipfile
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX=re.compile(r"^[0-9a-f]{64}$")
MAX_ZIP=2*1024*1024
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
@dataclass(frozen=True)
class Pin:
    custodian:str
    domain:str
    key_id:str
    public_key:bytes
    enrollment_sha256:str
    def digest(self):
        return sha256(canonical({"protocol":"AETHER-492-ENROLL-v1",
            "custodian":self.custodian,"domain":self.domain,
            "key_id":self.key_id,"public_key":self.public_key.hex()})).hexdigest()
@dataclass(frozen=True)
class Receipt:
    custodian:str
    domain:str
    key_id:str
    artifact_id:int
    original_zip_sha256:str
    original_zip_length:int
    frozen_prefix_sha256:str
    revocation_sha256:str
    ballot_sha256:str
    session_id:str
    nonce:str
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-492-v1","custodian":self.custodian,
         "domain":self.domain,"key_id":self.key_id,"artifact_id":self.artifact_id,
         "original_zip_sha256":self.original_zip_sha256,
         "original_zip_length":self.original_zip_length,
         "frozen_prefix_sha256":self.frozen_prefix_sha256,
         "revocation_sha256":self.revocation_sha256,"ballot_sha256":self.ballot_sha256,
         "session_id":self.session_id,"nonce":self.nonce}
def hold(code,readbacks=0,conflicts=None):
    return {"phase":"AETHER-492","classification":code,"readbacks_checked":readbacks,
      "conflicts":list(conflicts or []),"exact_zip_byte_parity_verified":False,
      "real_external_acquisition_verified":False,
      "independent_custody_verified":False,"accepted_witnesses":0,
      "recovery_authorized":False,"historical_repair_authorized":False,
      "authority":"HOLD"}
def valid_zip(data):
    if not isinstance(data,bytes) or not data or len(data)>MAX_ZIP:return False
    try:
        with zipfile.ZipFile(io.BytesIO(data),"r") as z:
            files=z.infolist()
            if not files:return False
            # Avoid extraction or streaming decompression of unknown files.
            if len(files)>512 or any(i.file_size>MAX_ZIP or i.flag_bits&1 for i in files):
                return False
            return z.testzip() is None
    except (zipfile.BadZipFile,RuntimeError,ValueError,NotImplementedError,OverflowError,OSError):
        return False
def qualify(pins,challenges,transport,*,artifact_id,original_zip_sha256,
            frozen_prefix_sha256,revocation_sha256,ballot_sha256):
    if (type(artifact_id) is not int or artifact_id<1 or
        not all(isinstance(x,str) and HEX.fullmatch(x) for x in
        (original_zip_sha256,frozen_prefix_sha256,revocation_sha256,ballot_sha256))):
        raise ValueError("invalid immutable commitments")
    if not isinstance(pins,(list,tuple)) or len(pins)!=3 or not all(isinstance(p,Pin) for p in pins):
        return hold("THREE_PINNED_CUSTODIANS_REQUIRED_HOLD")
    for p in pins:
        if (not all(isinstance(s,str) and s for s in (p.custodian,p.domain,p.key_id))
            or p.domain=="github.com" or not isinstance(p.public_key,bytes)
            or len(p.public_key)!=32 or p.enrollment_sha256!=p.digest()):
            return hold("INVALID_ENROLLMENT_PIN_HOLD")
    if (len({p.custodian for p in pins})!=3 or len({p.domain for p in pins})!=3
        or len({p.public_key for p in pins})!=3 or len({p.key_id for p in pins})!=3):
        return hold("CLONED_CUSTODIAN_OR_KEY_HOLD")
    if (not isinstance(challenges,dict) or set(challenges)!={p.custodian for p in pins}
        or not all(isinstance(v,dict) and len(v)==2 for v in challenges.values())):
        return hold("TWO_SESSIONS_PER_CUSTODIAN_REQUIRED_HOLD")
    seen_nonce=set()
    for sessions in challenges.values():
        for session,nonce in sessions.items():
            if (not isinstance(session,str) or len(session)<8
                or not isinstance(nonce,str) or not 24<=len(nonce)<=128
                or nonce in seen_nonce):
                return hold("INVALID_OR_REPLAYED_NONCE_HOLD")
            seen_nonce.add(nonce)
    if not callable(transport):return hold("EXTERNAL_TRANSPORT_UNCONFIGURED_HOLD")
    count=0
    seen=[]
    for p in pins:
        for session,nonce in challenges[p.custodian].items():
            try:
                response=transport(p,session,nonce,MAX_ZIP)
            except Exception:
                return hold("ZIP_ACQUISITION_UNAVAILABLE_HOLD",count)
            if not isinstance(response,tuple) or len(response)!=2:
                return hold("INVALID_ACQUISITION_RESPONSE_HOLD",count)
            original,receipt=response
            if not valid_zip(original):
                return hold("INVALID_OR_OVERSIZED_ZIP_HOLD",count)
            if sha256(original).hexdigest()!=original_zip_sha256:
                return hold("ORIGINAL_ZIP_BYTES_FORK_HOLD",count)
            if not isinstance(receipt,Receipt):
                return hold("INVALID_SIGNED_RECEIPT_HOLD",count)
            if (receipt.custodian,receipt.domain,receipt.key_id)!=(p.custodian,p.domain,p.key_id):
                return hold("RECEIPT_CUSTODIAN_SUBSTITUTION_HOLD",count)
            if (receipt.session_id,receipt.nonce)!=(session,nonce):
                return hold("STALE_RECEIPT_OR_NONCE_REPLAY_HOLD",count)
            if (receipt.artifact_id!=artifact_id or receipt.original_zip_sha256!=original_zip_sha256
                or type(receipt.original_zip_length) is not int or receipt.original_zip_length!=len(original)):
                return hold("SIGNED_ORIGINAL_ZIP_COMMITMENT_FORK_HOLD",count)
            history=(receipt.frozen_prefix_sha256,receipt.revocation_sha256,receipt.ballot_sha256)
            if not all(isinstance(x,str) and HEX.fullmatch(x) for x in history):
                return hold("INVALID_HISTORICAL_COMMITMENTS_HOLD",count)
            if not isinstance(receipt.signature,bytes):
                return hold("INVALID_SIGNED_RECEIPT_HOLD",count)
            try:
                Ed25519PublicKey.from_public_bytes(p.public_key).verify(
                    receipt.signature,canonical(receipt.payload()))
            except (InvalidSignature,ValueError,TypeError):
                return hold("INVALID_SIGNED_RECEIPT_HOLD",count)
            count+=1
            seen.append({"custodian":p.custodian,"history":history})
    expected=(frozen_prefix_sha256,revocation_sha256,ballot_sha256)
    conflicts=[]
    for item in seen:
        if item["history"]!=expected:
            conflicts.append({"custodian":item["custodian"],"type":"FROZEN_ANCESTRY_FORK"})
    if conflicts:return hold("SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD",count,conflicts)
    result=hold("EXACT_ZIP_AND_SIGNED_RECEIPT_PARITY_CUSTODY_UNPROVEN_HOLD",count)
    result["exact_zip_byte_parity_verified"]=True
    return result
