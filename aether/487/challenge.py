"""AETHER-487: two-session signed epoch challenge and equivocation qualification.

Everything here is an OFFLINE fixture: enrollment pins, signed observations and
challenge receipts come from callers. No independent key custody or remote
readback is performed. Valid cryptography never changes authority from HOLD.
"""
from dataclasses import dataclass
from hashlib import sha256
import json, re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

HEX = re.compile(r"^[0-9a-f]{64}$")
ZERO = "0" * 64
def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def hash_obj(x):
    return sha256(canonical(x)).hexdigest()

@dataclass(frozen=True)
class Enrollment:
    witness: str
    domain: str
    key_id: str
    public_key: bytes
    pinned_enrollment: str

@dataclass(frozen=True)
class Observation:
    witness: str
    domain: str
    key_id: str
    artifact_id: int
    original_sha256: str
    epoch: int
    previous_head: str
    head: str
    session_id: str
    nonce: str
    signature: bytes
    def payload(self):
        return {"protocol":"AETHER-487-v1","witness":self.witness,
                "domain":self.domain,"key_id":self.key_id,
                "artifact_id":self.artifact_id,"original_sha256":self.original_sha256,
                "epoch":self.epoch,"previous_head":self.previous_head,
                "head":self.head,"session_id":self.session_id,"nonce":self.nonce}

def enrollment_digest(e):
    return hash_obj({"protocol":"AETHER-487-ENROLL-v1","witness":e.witness,
                     "domain":e.domain,"key_id":e.key_id,"public_key":e.public_key.hex()})

def result(code, verified=0, conflicts=None):
    return {"phase":"AETHER-487","classification":code,
            "cryptographic_observations_verified":verified,
            "observed_conflicts":conflicts or [],
            "actual_remote_challenge":False,
            "independent_enrollment_proven":False,
            "external_retention_verified":False,
            "accepted_witnesses":0,"authority":"HOLD",
            "recovery_authorized":False,"historical_repair_authorized":False}

def qualify(enrollment, observations, *, artifact_id,original_sha256,
            requested_challenges,minimum_epoch=1,max_observations=1024):
    if (type(artifact_id) is not int or artifact_id<1 or
        not isinstance(original_sha256,str) or not HEX.fullmatch(original_sha256) or
        type(minimum_epoch) is not int or minimum_epoch<1):
        raise ValueError("invalid original challenge")
    if (not isinstance(observations,(list,tuple)) or len(observations)>max_observations):
        return result("OBSERVATION_CAPACITY_OR_TYPE_HOLD")
    if len(observations)<2:return result("TWO_SESSIONS_REQUIRED_HOLD")
    if (not isinstance(enrollment,Enrollment) or
        not isinstance(enrollment.public_key,bytes) or len(enrollment.public_key)!=32 or
        not all(isinstance(x,str) and x for x in
                (enrollment.witness,enrollment.domain,enrollment.key_id)) or
        enrollment.domain=="github.com" or
        not isinstance(enrollment.pinned_enrollment,str) or
        enrollment.pinned_enrollment!=enrollment_digest(enrollment)):
        return result("ENROLLMENT_PIN_UNTRUSTED_HOLD")
    if not isinstance(requested_challenges,dict) or len(requested_challenges)<2:
        return result("MISSING_FRESH_CHALLENGES_HOLD")
    for sid,nonce in requested_challenges.items():
        if (not isinstance(sid,str) or len(sid)<8 or
            not isinstance(nonce,str) or len(nonce)<24 or len(nonce)>128):
            return result("MALFORMED_CHALLENGE_HOLD")
    if len(set(requested_challenges.values()))!=len(requested_challenges):
        return result("CHALLENGE_NONCE_REUSE_HOLD")
    verified=0
    seen_sessions=set()
    session_replies={}
    epoch_heads={}
    conflicts=[]
    for o in observations:
        if not isinstance(o,Observation):return result("INVALID_OBSERVATION_HOLD",verified,conflicts)
        if (o.witness,o.domain,o.key_id)!=(enrollment.witness,enrollment.domain,enrollment.key_id):
            return result("ENROLLED_IDENTITY_SUBSTITUTION_HOLD",verified,conflicts)
        if o.artifact_id!=artifact_id or o.original_sha256!=original_sha256:
            return result("ORIGINAL_COMMITMENT_FORK_HOLD",verified,conflicts)
        if (type(o.epoch) is not int or o.epoch<minimum_epoch or
            not isinstance(o.head,str) or not HEX.fullmatch(o.head) or
            not isinstance(o.previous_head,str) or not HEX.fullmatch(o.previous_head)):
            return result("HISTORICAL_EPOCH_INVALID_HOLD",verified,conflicts)
        if o.session_id not in requested_challenges or o.nonce!=requested_challenges[o.session_id]:
            return result("SESSION_NONCE_REPLAY_HOLD",verified,conflicts)
        if not isinstance(o.signature,bytes):
            return result("INVALID_OBSERVATION_SIGNATURE_HOLD",verified,conflicts)
        try:
            Ed25519PublicKey.from_public_bytes(enrollment.public_key).verify(o.signature,canonical(o.payload()))
        except (InvalidSignature,ValueError,TypeError):
            return result("INVALID_OBSERVATION_SIGNATURE_HOLD",verified,conflicts)
        verified+=1
        if o.session_id in session_replies:
            prior=session_replies[o.session_id]
            if prior!=o.payload():
                conflicts.append({"type":"SESSION_EQUIVOCATION","session":o.session_id})
            else:
                return result("DUPLICATE_SESSION_RESPONSE_HOLD",verified,conflicts)
        session_replies[o.session_id]=o.payload()
        earlier=epoch_heads.get(o.epoch)
        ancestry=(o.previous_head,o.head)
        if earlier is not None and earlier!=ancestry:
            conflicts.append({"type":"SAME_EPOCH_FORK","epoch":o.epoch})
        epoch_heads[o.epoch]=ancestry
        seen_sessions.add(o.session_id)
    if conflicts:return result("SIGNED_CROSS_SESSION_EQUIVOCATION_HOLD",verified,conflicts)
    if len(seen_sessions)<2:return result("TWO_SESSIONS_REQUIRED_HOLD",verified)
    for epoch,(parent,head) in epoch_heads.items():
        if epoch>minimum_epoch and epoch-1 in epoch_heads:
            if parent!=epoch_heads[epoch-1][1]:
                return result("CROSS_EPOCH_ANCESTRY_FORK_HOLD",verified)
    return result("SIGNED_CROSS_SESSION_PARITY_CUSTODY_UNPROVEN_HOLD",verified)
