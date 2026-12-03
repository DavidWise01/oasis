"""AETHER-488: three-witness epoch arbitration over synthetic signed observations.

No custodian is independently enrolled or contacted. Public-key distinctness
alone cannot establish separate administrators, storage, or finality.
"""
from dataclasses import dataclass
from hashlib import sha256
import json,re
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

HEX=re.compile(r"^[0-9a-f]{64}$")
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
@dataclass(frozen=True)
class Pin:
    witness:str
    domain:str
    key_id:str
    key:bytes
    enrollment_sha256:str
    def commitment(self):
        return sha256(canonical({"protocol":"AETHER-488-ENROLL-v1",
            "witness":self.witness,"domain":self.domain,
            "key_id":self.key_id,"public_key":self.key.hex()})).hexdigest()
@dataclass(frozen=True)
class Ballot:
    witness:str
    domain:str
    key_id:str
    artifact_id:int
    original_sha256:str
    epoch:int
    previous_head:str
    epoch_head:str
    session_id:str
    nonce:str
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-488-BALLOT-v1","witness":self.witness,
                "domain":self.domain,"key_id":self.key_id,
                "artifact_id":self.artifact_id,"original_sha256":self.original_sha256,
                "epoch":self.epoch,"previous_head":self.previous_head,
                "epoch_head":self.epoch_head,"session_id":self.session_id,
                "nonce":self.nonce}
def report(code,verified=0,conflicts=None):
    return {"phase":"AETHER-488","classification":code,
        "signatures_verified":verified,"conflicts":conflicts or [],
        "actual_remote_readback":False,"separately_controlled_keys_verified":False,
        "independently_retained_head_verified":False,"accepted_witnesses":0,
        "authority":"HOLD","historical_repair_authorized":False,
        "recovery_authorized":False}
def qualify(pins,ballots,challenges,*,artifact_id,original_sha256,epoch,
            expected_previous=None,maximum=48):
    if (type(artifact_id) is not int or artifact_id<1 or type(epoch) is not int or epoch<1
        or not isinstance(original_sha256,str) or not HEX.fullmatch(original_sha256)):
        raise ValueError("invalid original target")
    if not isinstance(pins,(list,tuple)) or len(pins)!=3:
        return report("THREE_ENROLLMENTS_REQUIRED_HOLD")
    if not all(isinstance(p,Pin) for p in pins):
        return report("INVALID_ENROLLMENT_HOLD")
    for p in pins:
        if (not all(isinstance(x,str) and bool(x) for x in (p.witness,p.domain,p.key_id))
            or p.domain=="github.com" or not isinstance(p.key,bytes) or len(p.key)!=32
            or p.enrollment_sha256!=p.commitment()):
            return report("ENROLLMENT_PIN_INVALID_HOLD")
    if (len({p.witness for p in pins})!=3 or len({p.domain for p in pins})!=3 or
        len({p.key_id for p in pins})!=3 or len({p.key for p in pins})!=3):
        return report("CLONED_IDENTITY_OR_KEY_HOLD")
    if not isinstance(challenges,dict) or set(challenges)!={p.witness for p in pins}:
        return report("THREE_CHALLENGES_REQUIRED_HOLD")
    if (not all(isinstance(v,tuple) and len(v)==2
                and all(isinstance(x,str) and len(x)>=16 for x in v)
                for v in challenges.values()) or
        len(set(challenges.values()))!=3 or
        len({v[1] for v in challenges.values()})!=3):
        return report("REPLAYED_OR_MALFORMED_CHALLENGE_HOLD")
    if not isinstance(ballots,(list,tuple)) or len(ballots)>maximum:
        return report("BALLOT_CAPACITY_OR_TYPE_HOLD")
    if len(ballots)<3:return report("THREE_BALLOTS_REQUIRED_HOLD")
    by_witness={p.witness:p for p in pins}
    seen={}
    valid=0;conflicts=[]
    for b in ballots:
        if not isinstance(b,Ballot):return report("INVALID_BALLOT_HOLD",valid,conflicts)
        p=by_witness.get(b.witness)
        if p is None or (b.domain,b.key_id)!=(p.domain,p.key_id):
            return report("WITNESS_SUBSTITUTION_HOLD",valid,conflicts)
        if b.artifact_id!=artifact_id or b.original_sha256!=original_sha256:
            return report("ORIGINAL_ARTIFACT_FORK_HOLD",valid,conflicts)
        if (type(b.epoch) is not int or b.epoch!=epoch or
            not isinstance(b.previous_head,str) or not HEX.fullmatch(b.previous_head) or
            not isinstance(b.epoch_head,str) or not HEX.fullmatch(b.epoch_head)):
            return report("EPOCH_OR_HEAD_INVALID_HOLD",valid,conflicts)
        if (b.session_id,b.nonce)!=challenges[b.witness]:
            return report("CHALLENGE_REPLAY_HOLD",valid,conflicts)
        try:
            Ed25519PublicKey.from_public_bytes(p.key).verify(b.signature,canonical(b.payload()))
        except (InvalidSignature,TypeError,ValueError,AttributeError):
            return report("SIGNATURE_INVALID_HOLD",valid,conflicts)
        valid+=1
        earlier=seen.get(b.witness)
        if earlier is not None:
            if earlier!=(b.previous_head,b.epoch_head):
                conflicts.append({"witness":b.witness,"kind":"SIGNED_WITNESS_EQUIVOCATION"})
            else:
                return report("DUPLICATE_WITNESS_BALLOT_HOLD",valid,conflicts)
        seen[b.witness]=(b.previous_head,b.epoch_head)
    if conflicts:return report("SIGNED_WITNESS_EQUIVOCATION_HOLD",valid,conflicts)
    if len(seen)!=3:return report("THREE_BALLOTS_REQUIRED_HOLD",valid)
    if len(set(seen.values()))!=1:
        return report("THREE_WITNESS_EPOCH_FORK_HOLD",valid)
    if expected_previous is not None and (
        not isinstance(expected_previous,str) or not HEX.fullmatch(expected_previous)
        or next(iter(seen.values()))[0]!=expected_previous):
        return report("PREVIOUS_FROZEN_HEAD_FORK_HOLD",valid)
    return report("THREE_SIGNED_BALLOTS_CUSTODY_UNPROVEN_HOLD",valid)
