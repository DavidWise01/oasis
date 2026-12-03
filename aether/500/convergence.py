"""AETHER-500 — two-signer historical-tip receipts and immutable journal convergence.

This is OFFLINE qualification. Enrollment keys and signed receipts are caller-
supplied, not proof of independent administration, retention or finality.
Quarantined PREPARE and signed forks are never rewritten or repaired.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json,re,sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"499"))
from journal import scan,Quarantine,ZERO
HEX=re.compile(r"^[0-9a-f]{64}$")
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def commitment(v):return sha256(canonical(v)).hexdigest()

@dataclass(frozen=True)
class Custodian:
    identity:str
    domain:str
    key_id:str
    public_key:bytes
    enrollment_sha256:str
    def enrollment(self):
        return commitment({"protocol":"AETHER-500-ENROLL-v1",
          "identity":self.identity,"domain":self.domain,
          "key_id":self.key_id,"public_key":self.public_key.hex()})

@dataclass(frozen=True)
class TipReceipt:
    identity:str
    domain:str
    key_id:str
    artifact_id:int
    original_zip_sha256:str
    frozen_head_sha256:str
    journal_tip:str
    events:int
    commits:int
    session:str
    nonce:str
    signature:bytes
    def payload(self):
        return {"protocol":"AETHER-500-TIP-v1","identity":self.identity,
            "domain":self.domain,"key_id":self.key_id,
            "artifact_id":self.artifact_id,
            "original_zip_sha256":self.original_zip_sha256,
            "frozen_head_sha256":self.frozen_head_sha256,
            "journal_tip":self.journal_tip,"events":self.events,
            "commits":self.commits,"session":self.session,"nonce":self.nonce}

def hold(code,checked=0,conflicts=None,local_tip=ZERO,commits=0):
    return {"phase":"AETHER-500","classification":code,
       "verified_receipts":checked,"conflicts":conflicts or [],
       "local_tip":local_tip,"commits":commits,
       "actual_independent_custodians":0,
       "external_receipt_readback_verified":False,
       "independent_historical_retention_verified":False,
       "accepted_witnesses":0,"authority":"HOLD",
       "recovery_authorized":False,"historical_repair_authorized":False}

def qualify(raw_journal,custodians,challenges,receipts,*,artifact_id,
            original_zip_sha256,frozen_head_sha256,claimed_prior_tip=None):
    if (type(artifact_id) is not int or artifact_id<1 or
        not all(isinstance(v,str) and HEX.fullmatch(v) for v in
        (original_zip_sha256,frozen_head_sha256))):
        raise ValueError("invalid immutable original")
    if not isinstance(raw_journal,bytes):return hold("JOURNAL_BYTES_REQUIRED_HOLD")
    try:
        events,commits,local_tip,pending,consumed=scan(raw_journal)
    except Quarantine as err:
        return hold("LOCAL_"+err.code)
    if pending:
        return hold("ORPHANED_PREPARE_RECOVERY_REFUSED_HOLD",local_tip=local_tip,commits=commits)
    if claimed_prior_tip is not None:
        if not isinstance(claimed_prior_tip,str) or not HEX.fullmatch(claimed_prior_tip) or claimed_prior_tip!=local_tip:
            return hold("EXTERNALLY_CLAIMED_PRIOR_TIP_FORK_HOLD",local_tip=local_tip,commits=commits)
    if not isinstance(custodians,(list,tuple)) or len(custodians)!=2 or not all(isinstance(c,Custodian) for c in custodians):
        return hold("TWO_CUSTODIANS_REQUIRED_HOLD",local_tip=local_tip,commits=commits)
    for c in custodians:
        if (not all(isinstance(v,str) and bool(v.strip()) for v in (c.identity,c.domain,c.key_id))
            or not isinstance(c.public_key,bytes) or len(c.public_key)!=32 or
            c.enrollment_sha256!=c.enrollment()):
            return hold("INVALID_CUSTODIAN_ENROLLMENT_HOLD",local_tip=local_tip,commits=commits)
    if any(getattr(custodians[0],f)==getattr(custodians[1],f) for f in
           ("identity","domain","key_id","public_key")):
        return hold("CLONED_CUSTODIAN_OR_KEY_HOLD",local_tip=local_tip,commits=commits)
    if (not isinstance(challenges,dict) or set(challenges)!={c.identity for c in custodians} or
        not all(isinstance(s,dict) and len(s)==2 for s in challenges.values())):
        return hold("TWO_SESSIONS_PER_CUSTODIAN_REQUIRED_HOLD",local_tip=local_tip,commits=commits)
    nonces=set();required=set()
    for identity,sessions in challenges.items():
        for session,nonce in sessions.items():
            if (not isinstance(session,str) or len(session)<8 or
                not isinstance(nonce,str) or len(nonce)<24 or nonce in nonces):
                return hold("CHALLENGE_REPLAY_OR_INVALID_NONCE_HOLD",local_tip=local_tip,commits=commits)
            nonces.add(nonce);required.add((identity,session))
    if not isinstance(receipts,(tuple,list)) or len(receipts)>32:
        return hold("RECEIPT_CAPACITY_HOLD",local_tip=local_tip,commits=commits)
    pins={p.identity:p for p in custodians}
    seen=set();claims=[];checked=0
    for r in receipts:
        if not isinstance(r,TipReceipt):return hold("INVALID_TIP_RECEIPT_HOLD",checked,local_tip=local_tip,commits=commits)
        p=pins.get(r.identity)
        if p is None or (r.domain,r.key_id)!=(p.domain,p.key_id):
            return hold("SIGNER_IDENTITY_SUBSTITUTION_HOLD",checked,local_tip=local_tip,commits=commits)
        if (r.identity,r.session) not in required or r.nonce!=challenges[r.identity][r.session]:
            return hold("STALE_SESSION_OR_NONCE_HOLD",checked,local_tip=local_tip,commits=commits)
        if (r.identity,r.session) in seen:
            return hold("DUPLICATE_SIGNED_SESSION_HOLD",checked,local_tip=local_tip,commits=commits)
        if (r.artifact_id!=artifact_id or r.original_zip_sha256!=original_zip_sha256 or
            r.frozen_head_sha256!=frozen_head_sha256):
            return hold("ORIGINAL_ARCHIVE_ANCESTRY_FORK_HOLD",checked,local_tip=local_tip,commits=commits)
        if (type(r.events) is not int or type(r.commits) is not int or
            r.events<0 or r.commits<0 or not isinstance(r.journal_tip,str) or
            not HEX.fullmatch(r.journal_tip)):
            return hold("INVALID_SIGNED_TIP_HOLD",checked,local_tip=local_tip,commits=commits)
        try:
            Ed25519PublicKey.from_public_bytes(p.public_key).verify(r.signature,canonical(r.payload()))
        except (InvalidSignature,ValueError,TypeError,AttributeError):
            return hold("INVALID_SIGNATURE_HOLD",checked,local_tip=local_tip,commits=commits)
        seen.add((r.identity,r.session));checked+=1
        claims.append((r.identity,r.journal_tip,r.events,r.commits))
    if seen!=required:
        return hold("MISSING_SIGNED_SESSIONS_HOLD",checked,local_tip=local_tip,commits=commits)
    conflicts=[]
    expected=(local_tip,events,commits)
    for identity,tip,n,k in claims:
        if (tip,n,k)!=expected:
            conflicts.append({"type":"SIGNED_TIP_ANCESTRY_FORK","identity":identity,
                 "claimed_tip":tip,"claimed_events":n,"claimed_commits":k})
    values={(tip,n,k) for _,tip,n,k in claims}
    if len(values)>1:conflicts.append({"type":"CROSS_CUSTODIAN_OR_SESSION_SPLIT"})
    if conflicts:
        return hold("SIGNED_SPLIT_HISTORY_QUARANTINE_HOLD",checked,conflicts,local_tip,commits)
    return hold("DUAL_SIGNED_TIP_PARITY_CUSTODY_UNPROVEN_HOLD",checked,
                local_tip=local_tip,commits=commits)
