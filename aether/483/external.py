"""AETHER-483: read-only, offline signed external nonce ledger qualification.
Caller-provided receipts and pins are NOT independently retained evidence.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json,re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
HEX=re.compile(r"^[0-9a-f]{64}$")
ZERO="0"*64
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
@dataclass(frozen=True)
class Pin:
    custodian:str
    domain:str
    key_id:str
    public_key:bytes
@dataclass(frozen=True)
class Receipt:
    custodian:str
    domain:str
    key_id:str
    sequence:int
    predecessor:str
    nonce_digest:str
    original_artifact_id:int
    original_zip_sha256:str
    decision:str
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-483-v1","custodian":self.custodian,
          "domain":self.domain,"key_id":self.key_id,"sequence":self.sequence,
          "predecessor":self.predecessor,"nonce_digest":self.nonce_digest,
          "original_artifact_id":self.original_artifact_id,
          "original_zip_sha256":self.original_zip_sha256,"decision":self.decision}
    def digest(self):
        return sha256(canonical({"payload":self.payload(),
            "signature_hex":self.signature.hex()})).hexdigest()
def hold(code,count=0,head=ZERO,conflicts=None):
    return {"phase":"AETHER-483","classification":code,
      "records_checked":count,"computed_head":head,"conflicts":list(conflicts or []),
      "independent_remote_readback":False,"external_retention_verified":False,
      "independent_custody_verified":False,"accepted_witnesses":0,
      "authority":"HOLD","historical_repair_authorized":False,
      "recovery_authorized":False}
def qualify(records,pin,*,artifact_id,original_sha256,
            expected_nonce=None,asserted_external_head=None,max_records=1024):
    if type(artifact_id) is not int or artifact_id<1 or not isinstance(original_sha256,str) or not HEX.fullmatch(original_sha256):
        raise ValueError("invalid original")
    if not isinstance(records,(list,tuple)) or len(records)>max_records:
        return hold("CAPACITY_OR_TYPE_HOLD")
    if not records:return hold("MISSING_EXTERNAL_HISTORY_HOLD")
    if (not isinstance(pin,Pin) or not isinstance(pin.custodian,str) or not pin.custodian
        or not isinstance(pin.domain,str) or not pin.domain or not isinstance(pin.key_id,str)
        or not pin.key_id or not isinstance(pin.public_key,bytes) or len(pin.public_key)!=32
        or pin.domain=="github.com"):
        return hold("UNPINNED_EXTERNAL_KEEPER_HOLD")
    if expected_nonce is not None and (not isinstance(expected_nonce,str) or not HEX.fullmatch(expected_nonce)):
        return hold("INVALID_NONCE_CHALLENGE_HOLD")
    head=ZERO;admitted=set();decisions={};conflicts=[]
    for i,r in enumerate(records,1):
        if not isinstance(r,Receipt):return hold("INVALID_RECEIPT_HOLD",i-1,head,conflicts)
        if type(r.sequence) is not int or r.sequence!=i or r.predecessor!=head:
            return hold("HISTORICAL_ROLLBACK_OR_FORK_HOLD",i-1,head,conflicts)
        if (r.custodian,r.domain,r.key_id)!=(pin.custodian,pin.domain,pin.key_id):
            return hold("CUSTODIAN_PIN_FORK_HOLD",i-1,head,conflicts)
        if (not isinstance(r.nonce_digest,str) or not HEX.fullmatch(r.nonce_digest)
            or r.decision not in ("ADMIT","DENY") or not isinstance(r.signature,bytes)):
            return hold("MALFORMED_CLAIM_HOLD",i-1,head,conflicts)
        if r.original_artifact_id!=artifact_id or r.original_zip_sha256!=original_sha256:
            return hold("ORIGINAL_COMMITMENT_FORK_HOLD",i-1,head,conflicts)
        try: Ed25519PublicKey.from_public_bytes(pin.public_key).verify(r.signature,canonical(r.payload()))
        except (InvalidSignature,TypeError,ValueError):
            return hold("SIGNATURE_INVALID_HOLD",i-1,head,conflicts)
        prev=decisions.get(r.nonce_digest)
        if r.decision=="ADMIT":
            if r.nonce_digest in admitted:
                conflicts.append({"nonce_digest":r.nonce_digest,"sequence":i,"kind":"DUPLICATE_ADMISSION"})
            admitted.add(r.nonce_digest)
        if prev is not None and prev!=r.decision:
            conflicts.append({"nonce_digest":r.nonce_digest,"sequence":i,"kind":"CONFLICTING_DECISION"})
        decisions[r.nonce_digest]=r.decision
        head=r.digest()
    if conflicts:return hold("SIGNED_CONSUMPTION_EQUIVOCATION_HOLD",len(records),head,conflicts)
    if asserted_external_head is not None:
        if not isinstance(asserted_external_head,str) or not HEX.fullmatch(asserted_external_head) or not compare_digest(head,asserted_external_head):
            return hold("EXTERNAL_HEAD_FORK_HOLD",len(records),head)
    if expected_nonce is not None and expected_nonce not in admitted:
        return hold("EXPECTED_CONSUMPTION_UNOBSERVED_HOLD",len(records),head)
    return hold("SIGNED_CONSUMPTION_HISTORY_CUSTODY_UNPROVEN_HOLD",len(records),head)
