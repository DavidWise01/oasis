"""AETHER-462: immutable digest manifest and empty append-only witness registry."""
import argparse,hashlib,json,os
from pathlib import Path
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,"independent_custody_verified":False,"trusted_timestamp_verified":False,"historical_finality_verified":False,"distinct_custody_domains":1}
PINS={"original_444_zip_sha256":"3652aae91be1f96b320385fbe21df931f870e975fdef44b51ae033709892a505","original_444_json_sha256":"96d32ba2606ebc16fe0ce8732e2ab78a5177e48d466b52bc090a0746f7a73701","original_445_zip_sha256":"f7567e10583da15be5581c254f636b4ec32f8946bba338047d21d9a0185512b8","original_445_json_sha256":"58aeb3b606320a167e05fca68c18cbe6b6f8e4949b5a88d3b6945ce2eae672e3"}
SOURCE="FOUR_HISTORICAL_DIGESTS_REPRODUCED_GITHUB_HOLD"
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def sha(v):return hashlib.sha256(v).hexdigest()
def hold(name,**kw):return {**HOLD,"classification":name,**kw}
def qualify(prior,proposed_witness=None):
    if type(prior) is not dict or prior.get("classification")!=SOURCE:return hold("AETHER461_RECEIPT_UNQUALIFIED_HOLD")
    if any(type(prior.get(k)) is not type(v) or prior[k]!=v for k,v in HOLD.items()):return hold("AETHER461_GOVERNANCE_FORK_HOLD")
    if (prior.get("historical_445_amended") is not False or prior.get("independent_external_custodian_observed") is not False or prior.get("source444")!="SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD" or prior.get("source445")!="SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD"):
        return hold("HISTORICAL_REPRODUCTION_FORK_HOLD")
    if any(prior.get(k)!=v for k,v in PINS.items()):return hold("HISTORICAL_DIGEST_FORK_HOLD")
    manifest={"schema":"aether-462/source-manifest/v1","provider":"github.com","original_444":{"artifact_id":15551485592,"zip_sha256":PINS["original_444_zip_sha256"],"member_sha256":PINS["original_444_json_sha256"]},"original_445":{"artifact_id":15549768830,"zip_sha256":PINS["original_445_zip_sha256"],"member_sha256":PINS["original_445_json_sha256"]},"historical_445_missing_444_id":True,"source_461_receipt_artifact_id":15622941047,"source_461_receipt_zip_sha256":"ac27e374e507eadf28694f72c663b3c3eafdabadd3ca5add28e411560c12e70c"}
    mh=sha(canonical(manifest))
    registry={"schema":"aether-462/empty-witness-registry/v1","source_manifest_sha256":mh,"entries":[],"accepted_witness_count":0,"next_sequence":1}
    rh=sha(canonical(registry))
    if proposed_witness is not None:return hold("UNANCHORED_WITNESS_PROPOSAL_REJECTED_HOLD",source_manifest_sha256=mh,witness_registry_sha256=rh,witness_count=0,witness_proposal_recorded=False)
    return hold("IMMUTABLE_SOURCE_MANIFEST_EMPTY_REGISTRY_GITHUB_HOLD",source_manifest=manifest,source_manifest_sha256=mh,witness_registry=registry,witness_registry_sha256=rh,witness_count=0,external_retention_verified=False)
def verify(v):
    if type(v) is not dict or v.get("classification")!="IMMUTABLE_SOURCE_MANIFEST_EMPTY_REGISTRY_GITHUB_HOLD":return False
    if any(type(v.get(k)) is not type(x) or v[k]!=x for k,x in HOLD.items()):return False
    m,r=v.get("source_manifest"),v.get("witness_registry")
    if type(m) is not dict or type(r) is not dict:return False
    return (sha(canonical(m))==v.get("source_manifest_sha256") and sha(canonical(r))==v.get("witness_registry_sha256") and r.get("source_manifest_sha256")==v["source_manifest_sha256"] and r.get("entries")==[] and r.get("accepted_witness_count")==0 and r.get("next_sequence")==1 and v.get("witness_count")==0 and v.get("external_retention_verified") is False and m.get("historical_445_missing_444_id") is True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    try:
        raw=a.source.read_bytes()
        if not 0<len(raw)<=65536:raise ValueError("SOURCE_BOUND")
        record=qualify(json.loads(raw))
    except (OSError,ValueError,TypeError):record=hold("AETHER461_RECEIPT_UNAVAILABLE_HOLD")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.out.exists() or a.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    data=canonical(record)+b"\n"
    with a.out.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    if a.out.read_bytes()!=data:raise SystemExit("READBACK")
    print(record["classification"])
    return 0 if verify(record) else 1
if __name__=="__main__":raise SystemExit(main())
