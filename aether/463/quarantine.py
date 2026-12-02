"""AETHER-463 — append-only proposed-witness quarantine; admission never implicit."""
import argparse,hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"462"))
import manifest as m
HOLD=dict(m.HOLD)
SOURCE="IMMUTABLE_SOURCE_MANIFEST_EMPTY_REGISTRY_GITHUB_HOLD"
MAX_PROPOSALS=64
def canon(v):return m.canonical(v)
def sha(v):return hashlib.sha256(v).hexdigest()
def fail(code,**fields):return {**HOLD,"classification":code,**fields}
def record(parent,proposal=None):
    if not m.verify(parent):
        return fail("AETHER462_MANIFEST_OR_REGISTRY_INVALID_HOLD")
    manifest_hash=parent["source_manifest_sha256"]
    registry_hash=parent["witness_registry_sha256"]
    if proposal is None:
        items=[]
    else:
        if type(proposal) is not dict or set(proposal)!={"claimed_domain","claimed_custodian_id","evidence_sha256","key_sha256","anchor_url","challenge_sha256"}:
            return fail("PROPOSAL_SCHEMA_INVALID_HOLD",source_manifest_sha256=manifest_hash,witness_registry_sha256=registry_hash)
        if any(type(x) is not str for x in proposal.values()):
            return fail("PROPOSAL_TYPE_INVALID_HOLD",source_manifest_sha256=manifest_hash,witness_registry_sha256=registry_hash)
        hashes=("evidence_sha256","key_sha256","challenge_sha256")
        if any(len(proposal[k])!=64 or any(c not in "0123456789abcdef" for c in proposal[k]) for k in hashes):
            return fail("PROPOSAL_HASH_FORMAT_INVALID_HOLD",source_manifest_sha256=manifest_hash,witness_registry_sha256=registry_hash)
        if not proposal["claimed_domain"] or not proposal["claimed_custodian_id"] or len(proposal["claimed_custodian_id"])>128:
            return fail("PROPOSAL_ID_INVALID_HOLD",source_manifest_sha256=manifest_hash,witness_registry_sha256=registry_hash)
        # Quarantine stores a digest of the proposal only. It does not fetch or trust the URL.
        items=[{"sequence":1,"proposal_sha256":sha(canon(proposal)),"decision":"QUARANTINED_UNVERIFIED_HOLD"}]
    genesis=sha(canon({"schema":"aether-463/quarantine/v1","source_manifest_sha256":manifest_hash,"accepted_registry_sha256":registry_hash}))
    previous=genesis
    entries=[]
    for item in items:
        h=sha(canon({"previous_sha256":previous,**item}))
        entries.append({**item,"previous_sha256":previous,"receipt_sha256":h})
        previous=h
    receipt={"schema":"aether-463/quarantine/v1","source_manifest_sha256":manifest_hash,
             "accepted_registry_sha256":registry_hash,"genesis_sha256":genesis,
             "quarantined_proposals":entries,"quarantine_head_sha256":previous,
             "accepted_witness_count":0,"witness_registry_unchanged":True}
    return {**HOLD,"classification":"WITNESS_PROPOSALS_QUARANTINED_REGISTRY_EMPTY_HOLD",
            "quarantine":receipt,"quarantine_sha256":sha(canon(receipt)),
            "source_manifest_sha256":manifest_hash,"witness_registry_sha256":registry_hash}
def verify(parent,r):
    if not m.verify(parent) or type(r) is not dict or r.get("classification")!="WITNESS_PROPOSALS_QUARANTINED_REGISTRY_EMPTY_HOLD":return False
    if any(type(r.get(k)) is not type(v) or r[k]!=v for k,v in HOLD.items()):return False
    q=r.get("quarantine")
    if type(q) is not dict or q.get("accepted_witness_count")!=0 or q.get("witness_registry_unchanged") is not True:return False
    if q.get("source_manifest_sha256")!=parent["source_manifest_sha256"] or q.get("accepted_registry_sha256")!=parent["witness_registry_sha256"]:return False
    if sha(canon(q))!=r.get("quarantine_sha256"):return False
    g=sha(canon({"schema":"aether-463/quarantine/v1","source_manifest_sha256":q["source_manifest_sha256"],"accepted_registry_sha256":q["accepted_registry_sha256"]}))
    if q.get("genesis_sha256")!=g:return False
    prev=g
    entries=q.get("quarantined_proposals")
    if type(entries) is not list or len(entries)>MAX_PROPOSALS:return False
    for i,item in enumerate(entries,1):
        if type(item) is not dict or set(item)!={"sequence","proposal_sha256","decision","previous_sha256","receipt_sha256"}:return False
        if item["sequence"]!=i or item["decision"]!="QUARANTINED_UNVERIFIED_HOLD" or item["previous_sha256"]!=prev:return False
        h=sha(canon({"previous_sha256":prev,"sequence":i,"proposal_sha256":item["proposal_sha256"],"decision":item["decision"]}))
        if item["receipt_sha256"]!=h:return False
        prev=h
    return q.get("quarantine_head_sha256")==prev and r.get("witness_registry_sha256")==parent["witness_registry_sha256"] and r.get("source_manifest_sha256")==parent["source_manifest_sha256"]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--proposal",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:
        raw=a.source.read_bytes()
        if not 0<len(raw)<=65536:raise ValueError("SOURCE_BOUND")
        parent=json.loads(raw)
        proposal=None
        if a.proposal is not None:
            raw=a.proposal.read_bytes()
            if not 0<len(raw)<=8192:raise ValueError("PROPOSAL_BOUND")
            proposal=json.loads(raw)
        r=record(parent,proposal)
        if r["classification"]=="WITNESS_PROPOSALS_QUARANTINED_REGISTRY_EMPTY_HOLD" and not verify(parent,r):
            raise ValueError("QUARANTINE_READBACK")
    except (OSError,ValueError,TypeError,KeyError):
        r=fail("QUARANTINE_SOURCE_OR_INPUT_UNAVAILABLE_HOLD")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.out.exists() or a.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    data=canon(r)+b"\n"
    with a.out.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    if a.out.read_bytes()!=data:raise SystemExit("READBACK_FAILURE")
    print(r["classification"])
    return 0 if r["classification"]=="WITNESS_PROPOSALS_QUARANTINED_REGISTRY_EMPTY_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
