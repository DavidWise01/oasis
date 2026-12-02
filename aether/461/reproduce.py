"""AETHER-461: independently repeat exact original GitHub artifact byte hashing.

Independently in time, not independent custody. Historical source archives
are never modified or uploaded to a new artifact.
"""
import argparse
import hashlib
import io
import json
import os
import zipfile
from pathlib import Path

SOURCES={
    "aether444":{"artifact_id":15551485592,"member":"blocker.json",
        "zip_sha256":"3652aae91be1f96b320385fbe21df931f870e975fdef44b51ae033709892a505",
        "member_sha256":"96d32ba2606ebc16fe0ce8732e2ab78a5177e48d466b52bc090a0746f7a73701"},
    "aether445":{"artifact_id":15549768830,"member":"diagnostic.json",
        "zip_sha256":"f7567e10583da15be5581c254f636b4ec32f8946bba338047d21d9a0185512b8",
        "member_sha256":"58aeb3b606320a167e05fca68c18cbe6b6f8e4949b5a88d3b6945ce2eae672e3"}}
PIN460="418e834b77699940489f34b3d0ec6ebb80a4e0f40be578b655f7788daf1266a2"
PREVIOUS="EXTERNAL_CUSTODIAN_EVIDENCE_NOT_SUBMITTED_HOLD"
COMMITMENT="e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "independent_custody_verified":False,"trusted_timestamp_verified":False,
      "historical_finality_verified":False,"distinct_custody_domains":1}

def digest(value):
    return hashlib.sha256(value).hexdigest()

def response(name,**extra):
    return {**HOLD,"classification":name,**extra}

def inspect_source(name,raw):
    pin=SOURCES[name]
    if type(raw) is not bytes or not 0<len(raw)<=1048576:
        return "SOURCE_ZIP_UNOBSERVED_HOLD"
    if digest(raw)!=pin["zip_sha256"]:
        return "SOURCE_ZIP_HASH_FORK_HOLD"
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members=z.infolist()
            if len(members)!=1 or members[0].filename!=pin["member"] or members[0].is_dir() or not 0<members[0].file_size<=65536:
                return "SOURCE_ZIP_MEMBERS_FORK_HOLD"
            member=z.read(members[0])
        if digest(member)!=pin["member_sha256"]:
            return "SOURCE_MEMBER_HASH_FORK_HOLD"
        parsed=json.loads(member)
        if type(parsed) is not dict or parsed.get("operational_authority")!="HOLD":
            return "SOURCE_MEMBER_GOVERNANCE_FORK_HOLD"
    except (zipfile.BadZipFile,ValueError,TypeError,RuntimeError,UnicodeDecodeError):
        return "SOURCE_MEMBER_UNREADABLE_HOLD"
    return "SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD"

def verify(previous,z444,z445):
    if type(previous) is not dict or previous.get("classification")!=PREVIOUS:
        return response("AETHER460_RECEIPT_UNQUALIFIED_HOLD")
    if any(type(previous.get(k)) is not type(v) or previous.get(k)!=v for k,v in HOLD.items()):
        return response("AETHER460_GOVERNANCE_FORK_HOLD")
    if previous.get("source_commitment")!=COMMITMENT:
        return response("AETHER460_SOURCE_COMMITMENT_FORK_HOLD")
    status444=inspect_source("aether444",z444)
    status445=inspect_source("aether445",z445)
    if status444!="SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD" or status445!="SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD":
        return response("HISTORICAL_ARCHIVE_REPRODUCTION_BLOCKED_HOLD",
                        source444=status444,source445=status445)
    return response("FOUR_HISTORICAL_DIGESTS_REPRODUCED_GITHUB_HOLD",
                    source444=status444,source445=status445,
                    original_444_zip_sha256=SOURCES["aether444"]["zip_sha256"],
                    original_444_json_sha256=SOURCES["aether444"]["member_sha256"],
                    original_445_zip_sha256=SOURCES["aether445"]["zip_sha256"],
                    original_445_json_sha256=SOURCES["aether445"]["member_sha256"],
                    historical_445_amended=False,
                    independent_external_custodian_observed=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--prior",type=Path,required=True)
    p.add_argument("--zip444",type=Path,required=True)
    p.add_argument("--zip445",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    try:
        prior=args.prior.read_bytes()
        if not 0<len(prior)<=65536:
            raise ValueError("PRIOR_BOUND")
        record=verify(json.loads(prior),args.zip444.read_bytes(),args.zip445.read_bytes())
    except (OSError,ValueError,TypeError):
        record=response("SOURCE_ACQUISITION_UNAVAILABLE_HOLD")
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists() or args.out.is_symlink():
        raise SystemExit("OUTPUT_EXISTS")
    raw=(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode()
    with args.out.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    if args.out.read_bytes()!=raw:
        raise SystemExit("OUTPUT_READBACK")
    print(record["classification"])
    return 0 if record["classification"]=="FOUR_HISTORICAL_DIGESTS_REPRODUCED_GITHUB_HOLD" else 1

if __name__=="__main__":raise SystemExit(main())
