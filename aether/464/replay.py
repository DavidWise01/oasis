"""AETHER-464: bounded quarantine-head replay and competing-branch detection.

Every candidate is observation-only. No storage-level CAS, independent custody,
or admission is implied by successful hash-chain validation.
"""
import argparse,json,sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"463"))
import quarantine as q

HOLD=q.HOLD
BASE_ARTIFACT_ID=15626202571
BASE_ARTIFACT_SHA256="42c7901cd7b4071e21e2247526e362414723dd30f9f24aa0c697f46fe7810a8a"
BASE_HEAD="fe76a2539ddb855113d5bbfd700ee818cc6d53db86c0426fc68c2548f207a40c"
BASE_MANIFEST="9dd0a3e264238cfba167685825229f817b71842cd6e3b73e820c6150069eae79"
BASE_REGISTRY="6b85ebb7de4eedc1b2cc14d44c244df06a40cf8845b3a13e89b2c7800ea282e1"

def outcome(name,**kw):
    return {**HOLD,"classification":name,**kw}

def validate_base(base):
    if type(base) is not dict or base.get("classification")!="WITNESS_PROPOSALS_QUARANTINED_REGISTRY_EMPTY_HOLD":
        return False
    if any(type(base.get(k)) is not type(v) or base.get(k)!=v for k,v in HOLD.items()):
        return False
    data=base.get("quarantine")
    return (type(data) is dict and base.get("source_manifest_sha256")==BASE_MANIFEST
        and base.get("witness_registry_sha256")==BASE_REGISTRY
        and data.get("source_manifest_sha256")==BASE_MANIFEST
        and data.get("accepted_registry_sha256")==BASE_REGISTRY
        and data.get("genesis_sha256")==BASE_HEAD
        and data.get("quarantine_head_sha256")==BASE_HEAD
        and data.get("quarantined_proposals")==[]
        and data.get("accepted_witness_count")==0
        and data.get("witness_registry_unchanged") is True
        and q.sha(q.canon(data))==base.get("quarantine_sha256"))

def candidate_valid(base, candidate):
    if type(candidate) is not dict:return False
    if not all(candidate.get(k)==v and type(candidate.get(k)) is type(v) for k,v in HOLD.items()):
        return False
    data=candidate.get("quarantine")
    if type(data) is not dict or candidate.get("classification")!="WITNESS_PROPOSALS_QUARANTINED_REGISTRY_EMPTY_HOLD":
        return False
    if candidate.get("source_manifest_sha256")!=BASE_MANIFEST or candidate.get("witness_registry_sha256")!=BASE_REGISTRY:
        return False
    if data.get("source_manifest_sha256")!=BASE_MANIFEST or data.get("accepted_registry_sha256")!=BASE_REGISTRY:
        return False
    if data.get("genesis_sha256")!=BASE_HEAD or data.get("accepted_witness_count")!=0 or data.get("witness_registry_unchanged") is not True:
        return False
    if q.sha(q.canon(data))!=candidate.get("quarantine_sha256"):return False
    entries=data.get("quarantined_proposals")
    if type(entries) is not list or len(entries)>q.MAX_PROPOSALS:return False
    previous=BASE_HEAD
    for index,item in enumerate(entries,1):
        if type(item) is not dict or set(item)!={"sequence","proposal_sha256","decision","previous_sha256","receipt_sha256"}:return False
        if item.get("sequence")!=index or item.get("decision")!="QUARANTINED_UNVERIFIED_HOLD":return False
        if item.get("previous_sha256")!=previous:return False
        digest=item.get("proposal_sha256")
        if type(digest) is not str or len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest):return False
        computed=q.sha(q.canon({"previous_sha256":previous,"sequence":index,"proposal_sha256":digest,"decision":"QUARANTINED_UNVERIFIED_HOLD"}))
        if item.get("receipt_sha256")!=computed:return False
        previous=computed
    return data.get("quarantine_head_sha256")==previous

def is_prefix(a,b):
    ea=a["quarantine"]["quarantined_proposals"]
    eb=b["quarantine"]["quarantined_proposals"]
    return len(ea)<=len(eb) and ea==eb[:len(ea)]

def evaluate(base,candidates=()):
    if not validate_base(base):return outcome("PINNED_463_BASELINE_INVALID_HOLD")
    if type(candidates) not in (list,tuple) or len(candidates)>32:
        return outcome("CANDIDATE_SET_BOUND_INVALID_HOLD")
    if not candidates:
        return outcome("QUARANTINE_GENESIS_REPLAYED_NO_PROPOSALS_HOLD",
            original_head_sha256=BASE_HEAD,source_manifest_sha256=BASE_MANIFEST,
            accepted_registry_sha256=BASE_REGISTRY,accepted_witness_count=0,
            independently_atomic_storage_verified=False)
    if not all(candidate_valid(base,c) for c in candidates):
        return outcome("CANDIDATE_HASH_CHAIN_OR_GOVERNANCE_INVALID_HOLD",accepted_witness_count=0)
    histories=[]
    for c in candidates:
        h=c["quarantine"]["quarantine_head_sha256"]
        if h not in [v["head"] for v in histories]:
            histories.append({"head":h,"length":len(c["quarantine"]["quarantined_proposals"])})
    fork=any(not is_prefix(a,b) and not is_prefix(b,a) for i,a in enumerate(candidates) for b in candidates[i+1:])
    if fork:
        classification="COMPETING_QUARANTINE_BRANCHES_DETECTED_HOLD"
    elif all(not c["quarantine"]["quarantined_proposals"] for c in candidates):
        classification="QUARANTINE_GENESIS_REPLAYED_NO_PROPOSALS_HOLD"
    else:
        classification="QUARANTINE_PREFIX_EXTENSION_OBSERVED_UNCOMMITTED_HOLD"
    return outcome(classification,original_head_sha256=BASE_HEAD,
        source_manifest_sha256=BASE_MANIFEST,accepted_registry_sha256=BASE_REGISTRY,
        candidate_heads=histories,accepted_witness_count=0,
        independently_atomic_storage_verified=False)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--baseline",required=True,type=Path)
    parser.add_argument("--candidate",action="append",type=Path,default=[])
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args()
    try:
        raw=args.baseline.read_bytes()
        if not 0<len(raw)<=65536:raise ValueError("BASE_BOUND")
        base=json.loads(raw)
        candidates=[]
        for path in args.candidate:
            raw=path.read_bytes()
            if not 0<len(raw)<=131072:raise ValueError("CANDIDATE_BOUND")
            candidates.append(json.loads(raw))
        result=evaluate(base,candidates)
    except (OSError,ValueError,TypeError,KeyError):
        result=outcome("QUARANTINE_REPLAY_INPUT_UNAVAILABLE_HOLD")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists() or args.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    rendered=q.canon(result)+b"\n"
    with args.out.open("xb") as f:f.write(rendered);f.flush();os.fsync(f.fileno())
    if args.out.read_bytes()!=rendered:raise SystemExit("OUTPUT_READBACK")
    print(result["classification"])
    return 0 if result["classification"]=="QUARANTINE_GENESIS_REPLAYED_NO_PROPOSALS_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
