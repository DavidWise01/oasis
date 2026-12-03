"""AETHER-489 — three-witness immutable key succession and revocation replay.

Offline evidence checker; caller-owned keys, events, and claimed domains never
constitute independent custodian enrollment or externally retained finality.
"""
from dataclasses import dataclass
from hashlib import sha256
import json,re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
HEX=re.compile(r"^[0-9a-f]{64}$")
ZERO="0"*64
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def commitment(v):return sha256(canonical(v)).hexdigest()
@dataclass(frozen=True)
class Enroll:
    witness:str
    domain:str
    generation:int
    key_id:str
    public_key:bytes
    parent:str
    def payload(self):return dict(type="enroll",witness=self.witness,domain=self.domain,
      generation=self.generation,key_id=self.key_id,public_key=self.public_key.hex(),parent=self.parent)
    def digest(self):return commitment(self.payload())
@dataclass(frozen=True)
class Revoke:
    witness:str
    generation:int
    key_id:str
    reason:str
    signature:bytes
    def payload(self):return dict(type="revoke",witness=self.witness,
      generation=self.generation,key_id=self.key_id,reason=self.reason)
@dataclass(frozen=True)
class Ballot:
    witness:str
    generation:int
    key_id:str
    artifact_id:int
    original_sha256:str
    epoch:int
    prior_head:str
    head:str
    signature:bytes
    def payload(self):return dict(type="ballot",witness=self.witness,generation=self.generation,
      key_id=self.key_id,artifact_id=self.artifact_id,original_sha256=self.original_sha256,
      epoch=self.epoch,prior_head=self.prior_head,head=self.head)
def status(code,processed=0,conflicts=None,ledger_head=ZERO):
    return dict(phase="AETHER-489",classification=code,processed=processed,
      historical_conflicts=conflicts or [],ledger_head=ledger_head,authority="HOLD",
      accepted_witnesses=0,independent_custody_verified=False,
      external_history_retained=False,recovery_authorized=False,
      historical_repair_authorized=False)
def qualify(events,*,artifact_id,original_sha256,max_events=1024):
    if type(artifact_id) is not int or artifact_id<1 or not isinstance(original_sha256,str) or not HEX.fullmatch(original_sha256):
        raise ValueError("invalid original")
    if not isinstance(events,(list,tuple)) or len(events)>max_events:
        return status("INVALID_CAPACITY_HOLD")
    active={};old_keys={};retired=set();heads={};conflicts=[];ledger_head=ZERO;count=0
    def reject(code):return status(code,count,conflicts,ledger_head)
    for event in events:
        if isinstance(event,Enroll):
            if (not all(isinstance(s,str) and s.strip() for s in (event.witness,event.domain,event.key_id))
                or event.domain=="github.com" or type(event.generation) is not int or event.generation<1
                or not isinstance(event.public_key,bytes) or len(event.public_key)!=32
                or not isinstance(event.parent,str) or not HEX.fullmatch(event.parent)):
                return reject("INVALID_ENROLLMENT_HOLD")
            before=active.get(event.witness)
            if before is None:
                if event.generation!=1 or event.parent!=ZERO:return reject("ENROLLMENT_ANCESTRY_FORK_HOLD")
                if len(active)>=3:return reject("EXTRA_WITNESS_HOLD")
            else:
                if (event.generation!=before.generation+1 or event.parent!=before.digest()
                    or event.domain!=before.domain or
                    (event.witness,before.generation) not in retired):
                    return reject("UNAUTHORIZED_SUCCESSION_HOLD")
            if event.public_key in (e.public_key for e in old_keys.values()):
                return reject("CLONED_SIGNING_KEY_HOLD")
            if any(e.domain==event.domain and e.witness!=event.witness for e in old_keys.values()):
                return reject("CLONED_DOMAIN_HOLD")
            active[event.witness]=event
            old_keys[(event.witness,event.generation)]=event
        elif isinstance(event,(Revoke,Ballot)):
            if type(event.generation) is not int or not isinstance(event.signature,bytes):
                return reject("INVALID_SIGNED_EVENT_HOLD")
            signer=old_keys.get((event.witness,event.generation))
            if signer is None or event.key_id!=signer.key_id:
                return reject("UNKNOWN_SIGNER_HOLD")
            if (event.witness,event.generation) in retired:
                return reject("RETIRED_KEY_REPLAY_HOLD")
            try:
                Ed25519PublicKey.from_public_bytes(signer.public_key).verify(
                    event.signature,canonical(event.payload()))
            except (InvalidSignature,ValueError,TypeError):
                return reject("INVALID_SIGNATURE_HOLD")
            if isinstance(event,Revoke):
                if not isinstance(event.reason,str) or not event.reason.strip():
                    return reject("INVALID_REVOCATION_HOLD")
                retired.add((event.witness,event.generation))
            else:
                if event.artifact_id!=artifact_id or event.original_sha256!=original_sha256:
                    return reject("ORIGINAL_COMMITMENT_FORK_HOLD")
                if (type(event.epoch) is not int or event.epoch<1 or
                    not isinstance(event.prior_head,str) or not HEX.fullmatch(event.prior_head)
                    or not isinstance(event.head,str) or not HEX.fullmatch(event.head)):
                    return reject("INVALID_EPOCH_HEAD_HOLD")
                key=(event.witness,event.epoch)
                earlier=heads.get(key)
                current=(event.prior_head,event.head)
                if earlier is not None and earlier!=current:
                    conflicts.append(dict(witness=event.witness,epoch=event.epoch,
                                          earlier=earlier,competing=current))
                heads[key]=current
        else:return reject("INVALID_EVENT_TYPE_HOLD")
        record=dict(payload=event.payload())
        if isinstance(event,(Revoke,Ballot)):record["signature"]=event.signature.hex()
        ledger_head=sha256(bytes.fromhex(ledger_head)+canonical(record)).hexdigest()
        count+=1
    if len(active)!=3:return reject("THREE_WITNESSES_REQUIRED_HOLD")
    if conflicts:return reject("HISTORICAL_EQUIVOCATION_PRESERVED_HOLD")
    if not heads:return reject("NO_BALLOTS_HOLD")
    latest_epoch=max(epoch for witness,epoch in heads)
    selected=[heads.get((w,latest_epoch)) for w in sorted(active)]
    if None in selected:return reject("ASYMMETRIC_WITNESS_SUCCESSION_HOLD")
    if len(set(selected))!=1:return reject("THREE_WITNESS_HEAD_FORK_HOLD")
    return reject("THREE_WITNESS_SUCCESSION_CUSTODY_UNPROVEN_HOLD")
