"""AETHER-478: key-pinned remote readback claim qualification, observation-only.
No network acquisition, independent TLS verification, or storage custody proof.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json, re
from urllib.parse import urlsplit
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX=re.compile(r"^[0-9a-f]{64}$")
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class AnchorPin:
    custodian_id:str
    custody_domain:str
    key_id:str
    public_key:bytes
    enrollment_commitment:str

@dataclass(frozen=True)
class Readback:
    custodian_id:str
    custody_domain:str
    key_id:str
    endpoint:str
    enrollment_commitment:str
    artifact_id:int
    original_zip_sha256:str
    frozen_head_sha256:str
    frozen_event_count:int
    challenge_nonce:str
    readback_epoch:int
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-478-v1","custodian_id":self.custodian_id,
                "custody_domain":self.custody_domain,"key_id":self.key_id,
                "endpoint":self.endpoint,"enrollment_commitment":self.enrollment_commitment,
                "artifact_id":self.artifact_id,"original_zip_sha256":self.original_zip_sha256,
                "frozen_head_sha256":self.frozen_head_sha256,
                "frozen_event_count":self.frozen_event_count,
                "challenge_nonce":self.challenge_nonce,"readback_epoch":self.readback_epoch}

def assess(pin,response,*,artifact_id,original_zip_sha256,expected_head,
           min_event_count,nonce,min_epoch,source_domain="github.com"):
    result={"phase":"AETHER-478","classification":"MISSING_REMOTE_EVIDENCE_HOLD",
            "signature_verified":False,"nonce_bound":False,
            "actual_network_acquisition":False,"external_storage_verified":False,
            "independent_custody_verified":False,"accepted_witnesses":0,
            "authority":"HOLD","recovery_authorized":False,
            "historical_repair_authorized":False}
    if (type(artifact_id) is not int or artifact_id<1 or
        not isinstance(original_zip_sha256,str) or not HEX.fullmatch(original_zip_sha256)
        or not isinstance(expected_head,str) or not HEX.fullmatch(expected_head)
        or type(min_event_count) is not int or min_event_count<1
        or type(min_epoch) is not int or min_epoch<0
        or not isinstance(nonce,str) or not 16<=len(nonce)<=128):
        raise ValueError("invalid independent challenge commitments")
    if not isinstance(pin,AnchorPin) or not isinstance(response,Readback):
        return result
    if (not all(isinstance(x,str) and bool(x.strip()) for x in
                (pin.custodian_id,pin.custody_domain,pin.key_id,response.custodian_id,
                 response.custody_domain,response.key_id,response.endpoint,response.challenge_nonce))
        or not isinstance(pin.enrollment_commitment,str) or not HEX.fullmatch(pin.enrollment_commitment)
        or not isinstance(response.enrollment_commitment,str) or not HEX.fullmatch(response.enrollment_commitment)
        or not isinstance(pin.public_key,bytes) or len(pin.public_key)!=32
        or not isinstance(response.signature,bytes)):
        result["classification"]="MALFORMED_REMOTE_EVIDENCE_HOLD"
        return result
    try:
        parsed=urlsplit(response.endpoint)
        endpoint_ok=(parsed.scheme=="https" and parsed.hostname==response.custody_domain
            and parsed.username is None and parsed.password is None
            and not parsed.fragment and parsed.port in (None,443))
    except ValueError:
        endpoint_ok=False
    if not endpoint_ok:
        result["classification"]="ENDPOINT_PROVENANCE_CLAIM_INVALID_HOLD"
    elif response.custody_domain==source_domain or pin.custody_domain==source_domain:
        result["classification"]="SAME_PROVIDER_CUSTODY_HOLD"
    elif (pin.custodian_id!=response.custodian_id or pin.custody_domain!=response.custody_domain
          or pin.key_id!=response.key_id or
          not compare_digest(pin.enrollment_commitment,response.enrollment_commitment)):
        result["classification"]="TRUST_PIN_OR_ENROLLMENT_FORK_HOLD"
    elif response.artifact_id!=artifact_id or response.original_zip_sha256!=original_zip_sha256:
        result["classification"]="ORIGINAL_COMMITMENT_FORK_HOLD"
    else:
        try:
            Ed25519PublicKey.from_public_bytes(pin.public_key).verify(response.signature,canonical(response.payload()))
        except (InvalidSignature,ValueError,TypeError):
            result["classification"]="REMOTE_SIGNATURE_INVALID_HOLD"
            return result
        result["signature_verified"]=True
        if not compare_digest(response.challenge_nonce,nonce):
            result["classification"]="REMOTE_REPLAYED_NONCE_HOLD"
        else:
            result["nonce_bound"]=True
            if (type(response.readback_epoch) is not int or response.readback_epoch<min_epoch
                or type(response.frozen_event_count) is not int
                or response.frozen_event_count<min_event_count):
                result["classification"]="REMOTE_ROLLBACK_HOLD"
            elif not isinstance(response.frozen_head_sha256,str) or not HEX.fullmatch(response.frozen_head_sha256):
                result["classification"]="REMOTE_HEAD_MALFORMED_HOLD"
            elif not compare_digest(response.frozen_head_sha256,expected_head):
                result["classification"]="REMOTE_HEAD_SUBSTITUTION_OR_SPLIT_HOLD"
            else:
                result["classification"]="KEY_PINNED_CLAIM_PARITY_CUSTODY_UNPROVEN_HOLD"
    return result

def compare_two(first,second):
    out={"classification":"MISSING_PAIR_HOLD","authority":"HOLD","accepted_witnesses":0}
    if not isinstance(first,Readback) or not isinstance(second,Readback):
        return out
    if first.custodian_id==second.custodian_id or first.custody_domain==second.custody_domain:
        out["classification"]="SAME_ASSERTED_CUSTODIAN_HOLD"
    elif (first.artifact_id!=second.artifact_id
          or first.original_zip_sha256!=second.original_zip_sha256
          or first.frozen_event_count!=second.frozen_event_count
          or first.frozen_head_sha256!=second.frozen_head_sha256):
        out["classification"]="DUAL_DOMAIN_SPLIT_HISTORY_HOLD"
    else:
        out["classification"]="DUAL_DOMAIN_CLAIMS_MATCH_CUSTODY_UNPROVEN_HOLD"
    return out
