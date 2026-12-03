"""AETHER-486: signed monotonic epoch checkpoint comparison (simulation).

An externally *claimed* Ed25519 key is not proof of independent key custody.
Reconstructing a local journal can reproduce an old head; this verifier detects
a stale epoch only when a newer checkpoint is retained by the challenger.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX=re.compile(r"^[0-9a-f]{64}$")
ZERO="0"*64

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

@dataclass(frozen=True)
class Pin:
    keeper:str
    domain:str
    key_id:str
    public_key:bytes

@dataclass(frozen=True)
class Epoch:
    keeper:str
    domain:str
    key_id:str
    artifact_id:int
    original_sha256:str
    epoch:int
    local_head:str
    previous_checkpoint:str
    nonce_commitment:str
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-486-v1","keeper":self.keeper,
            "domain":self.domain,"key_id":self.key_id,
            "artifact_id":self.artifact_id,"original_sha256":self.original_sha256,
            "epoch":self.epoch,"local_head":self.local_head,
            "previous_checkpoint":self.previous_checkpoint,
            "nonce_commitment":self.nonce_commitment}
    def commitment(self):
        return sha256(canonical({"payload":self.payload(),
             "signature":self.signature.hex()})).hexdigest()

def verdict(code,count=0,head=ZERO):
    return {"phase":"AETHER-486","classification":code,
        "epochs_verified":count,"computed_checkpoint":head,
        "authenticated_claim_signatures":False,
        "remote_readback_performed":False,"external_key_custody_verified":False,
        "independent_historical_finality_verified":False,
        "accepted_witnesses":0,"authority":"HOLD",
        "historical_repair_authorized":False,"recovery_authorized":False}

def qualify(records,pin,*,artifact_id,original_sha256,
            minimum_epoch=1,minimum_checkpoint=None,
            current_local_head=None,max_epochs=1024):
    if (type(artifact_id) is not int or artifact_id<1 or
        not isinstance(original_sha256,str) or not HEX.fullmatch(original_sha256) or
        type(minimum_epoch) is not int or minimum_epoch<1):
        raise ValueError("invalid original challenge")
    if not isinstance(records,(list,tuple)) or len(records)>max_epochs:
        return verdict("CAPACITY_OR_TYPE_HOLD")
    if not records:return verdict("MISSING_EXTERNAL_EPOCH_HISTORY_HOLD")
    if (not isinstance(pin,Pin) or not all(isinstance(x,str) and x for x in
        (pin.keeper,pin.domain,pin.key_id)) or pin.domain=="github.com" or
        not isinstance(pin.public_key,bytes) or len(pin.public_key)!=32):
        return verdict("UNTRUSTED_EXTERNAL_EPOCH_PIN_HOLD")
    previous=ZERO; last_local=None; seen_nonce=set()
    for index,item in enumerate(records,1):
        if not isinstance(item,Epoch):
            return verdict("INVALID_EPOCH_RECORD_HOLD",index-1,previous)
        if (item.keeper,item.domain,item.key_id)!=(pin.keeper,pin.domain,pin.key_id):
            return verdict("EPOCH_KEEPER_SUBSTITUTION_HOLD",index-1,previous)
        if item.artifact_id!=artifact_id or item.original_sha256!=original_sha256:
            return verdict("ORIGINAL_ARCHIVE_FORK_HOLD",index-1,previous)
        if (type(item.epoch) is not int or item.epoch!=index or
            item.previous_checkpoint!=previous):
            return verdict("EPOCH_ANCESTRY_ROLLBACK_HOLD",index-1,previous)
        if not all(isinstance(v,str) and HEX.fullmatch(v) for v in
            (item.local_head,item.nonce_commitment)):
            return verdict("INVALID_EPOCH_COMMITMENT_HOLD",index-1,previous)
        if item.nonce_commitment in seen_nonce:
            return verdict("CHALLENGE_NONCE_REUSE_HOLD",index-1,previous)
        if not isinstance(item.signature,bytes):
            return verdict("INVALID_EPOCH_SIGNATURE_HOLD",index-1,previous)
        try:
            Ed25519PublicKey.from_public_bytes(pin.public_key).verify(
                item.signature,canonical(item.payload()))
        except (InvalidSignature,TypeError,ValueError):
            return verdict("INVALID_EPOCH_SIGNATURE_HOLD",index-1,previous)
        seen_nonce.add(item.nonce_commitment)
        previous=item.commitment()
        last_local=item.local_head
    if len(records)<minimum_epoch:
        return verdict("FROZEN_EXTERNAL_EPOCH_REPLAY_HOLD",len(records),previous)
    if minimum_checkpoint is not None:
        if (not isinstance(minimum_checkpoint,str) or
            not HEX.fullmatch(minimum_checkpoint) or minimum_checkpoint!=previous):
            return verdict("INDEPENDENTLY_ASSERTED_HEAD_FORK_HOLD",len(records),previous)
    if current_local_head is not None:
        if not isinstance(current_local_head,str) or not HEX.fullmatch(current_local_head):
            return verdict("INVALID_LOCAL_HEAD_HOLD",len(records),previous)
        if current_local_head!=last_local:
            return verdict("RECONSTRUCTED_LOCAL_HISTORY_FORK_HOLD",len(records),previous)
    result=verdict("SIGNED_MONOTONIC_CLAIMS_CUSTODY_UNPROVEN_HOLD",len(records),previous)
    result["authenticated_claim_signatures"]=True
    return result
