"""AETHER-491: signed split-anchor readback and cross-session recovery quarantine.

Offline simulation: witnesses, signatures, and purported custody domains are
caller supplied. A matching signed receipt is not actual external acquisition.
All outcomes refuse recovery and historical repair.
"""
from dataclasses import dataclass
from hashlib import sha256
import json,re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
HEX=re.compile(r"^[0-9a-f]{64}$")
def canonical(x): return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
@dataclass(frozen=True)
class Keeper:
    name:str
    domain:str
    key_id:str
    public_key:bytes
    enrollment_hash:str
    def digest(self):
        return sha256(canonical({"protocol":"AETHER-491-ENROLL-v1","name":self.name,
            "domain":self.domain,"key_id":self.key_id,"public_key":self.public_key.hex()})).hexdigest()
@dataclass(frozen=True)
class Readback:
    keeper:str
    domain:str
    key_id:str
    artifact_id:int
    original_zip_sha256:str
    frozen_prefix_sha256:str
    revocation_sha256:str
    ballot_sha256:str
    frozen_count:int
    session:str
    nonce:str
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-491-v1","keeper":self.keeper,
        "domain":self.domain,"key_id":self.key_id,
        "artifact_id":self.artifact_id,"original_zip_sha256":self.original_zip_sha256,
        "frozen_prefix_sha256":self.frozen_prefix_sha256,
        "revocation_sha256":self.revocation_sha256,"ballot_sha256":self.ballot_sha256,
        "frozen_count":self.frozen_count,"session":self.session,"nonce":self.nonce}
def outcome(code,checked=0,conflicts=None):
    return {"phase":"AETHER-491","classification":code,"verified_signatures":checked,
        "conflicts":conflicts or [],"actual_external_acquisition":False,
        "independent_custody_verified":False,"independently_retained_original_zip":False,
        "accepted_witnesses":0,"authority":"HOLD","recovery_authorized":False,
        "historical_repair_authorized":False}
def qualify(keepers,readbacks,challenges,*,artifact_id,original_zip_sha256,
            expected_frozen=None,recovery_requested=False,maximum=48):
    if (type(artifact_id) is not int or artifact_id<=0 or
        not isinstance(original_zip_sha256,str) or not HEX.fullmatch(original_zip_sha256)):
        raise ValueError("invalid original")
    if not isinstance(keepers,(list,tuple)) or len(keepers)!=3 or not all(isinstance(k,Keeper) for k in keepers):
        return outcome("THREE_EXTERNAL_KEEPERS_REQUIRED_HOLD")
    for k in keepers:
        if (not all(isinstance(x,str) and x for x in (k.name,k.domain,k.key_id))
            or k.domain=="github.com" or not isinstance(k.public_key,bytes)
            or len(k.public_key)!=32 or k.enrollment_hash!=k.digest()):
            return outcome("INVALID_KEEPER_ENROLLMENT_HOLD")
    if (len({k.name for k in keepers})!=3 or len({k.domain for k in keepers})!=3
        or len({k.public_key for k in keepers})!=3):
        return outcome("CLONED_CUSTODIAN_OR_KEY_HOLD")
    if (not isinstance(challenges,dict) or set(challenges)!={k.name for k in keepers}
        or not all(isinstance(v,dict) and len(v)>=2 for v in challenges.values())):
        return outcome("CHALLENGES_MISSING_HOLD")
    seen_nonces=set()
    for name,session_challenges in challenges.items():
        for session,nonce in session_challenges.items():
            if (not isinstance(session,str) or len(session)<8 or not isinstance(nonce,str)
                or len(nonce)<24 or len(nonce)>128 or nonce in seen_nonces):
                return outcome("INVALID_OR_REUSED_CHALLENGE_HOLD")
            seen_nonces.add(nonce)
    if not isinstance(readbacks,(list,tuple)) or len(readbacks)>maximum:
        return outcome("READBACK_CAPACITY_HOLD")
    pins={k.name:k for k in keepers}; seen=set(); anchors={};count=0
    for r in readbacks:
        if not isinstance(r,Readback):return outcome("INVALID_READBACK_HOLD",count)
        pin=pins.get(r.keeper)
        if pin is None or (r.domain,r.key_id)!=(pin.domain,pin.key_id):
            return outcome("KEEPER_SUBSTITUTION_HOLD",count)
        if r.artifact_id!=artifact_id or r.original_zip_sha256!=original_zip_sha256:
            return outcome("ORIGINAL_ZIP_SUBSTITUTION_HOLD",count)
        if (not all(isinstance(h,str) and HEX.fullmatch(h) for h in
            (r.frozen_prefix_sha256,r.revocation_sha256,r.ballot_sha256))
            or type(r.frozen_count) is not int or r.frozen_count<1):
            return outcome("MALFORMED_FROZEN_ANCHOR_HOLD",count)
        if r.session not in challenges[r.keeper] or r.nonce!=challenges[r.keeper][r.session]:
            return outcome("SESSION_REPLAY_OR_NONCE_FORK_HOLD",count)
        if (r.keeper,r.session) in seen:
            return outcome("DUPLICATE_SESSION_RESPONSE_HOLD",count)
        try: Ed25519PublicKey.from_public_bytes(pin.public_key).verify(r.signature,canonical(r.payload()))
        except (ValueError,TypeError,InvalidSignature,AttributeError):
            return outcome("INVALID_SIGNED_READBACK_HOLD",count)
        seen.add((r.keeper,r.session));count+=1
        anchors.setdefault(r.keeper,set()).add((r.frozen_prefix_sha256,r.revocation_sha256,
                                                  r.ballot_sha256,r.frozen_count))
    required={(name,session) for name,sessions in challenges.items() for session in sessions}
    if not required.issubset(seen):return outcome("INCOMPLETE_MULTI_SESSION_READBACK_HOLD",count)
    conflicts=[]
    for name,values in anchors.items():
        if len(values)>1:conflicts.append({"type":"KEEPER_SPLIT_HISTORY","keeper":name})
    unique={v for group in anchors.values() for v in group}
    if len(unique)>1:conflicts.append({"type":"CROSS_CUSTODIAN_FROZEN_FORK"})
    if conflicts:return outcome("SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD",count,conflicts)
    sole=next(iter(unique))
    if expected_frozen is not None:
        if not isinstance(expected_frozen,tuple) or len(expected_frozen)!=4 or sole!=expected_frozen:
            return outcome("ORIGINAL_FROZEN_ANCESTRY_FORK_HOLD",count)
    if recovery_requested:return outcome("INDEPENDENT_RECOVERY_NOT_AUTHORIZED_HOLD",count)
    return outcome("THREE_CLAIMED_KEEPERS_PARITY_CUSTODY_UNPROVEN_HOLD",count)
