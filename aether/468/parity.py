"""AETHER-468: repeat exact GitHub artifact bytes across hosted observations.

Three original GitHub archives are checked: AETHER-465, 466 and 467.
No external custody domain or independent timestamp is implied.
"""
import argparse,hashlib,io,json,os,zipfile
from pathlib import Path

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "independent_custody_verified":False,"historical_finality_verified":False,
      "trusted_timestamp_verified":False,"distinct_custody_domains":1}
GENESIS="fe76a2539ddb855113d5bbfd700ee818cc6d53db86c0426fc68c2548f207a40c"
PINS={
 "465":{"id":15633242795,"zip":"6a4fd9fe4760d06badad02bac9c83f98214129b1dd856b6d64877d6c6cb968bd","member":"transaction.json","classification":"LOCAL_TRANSACTION_HISTORY_VALID_HOLD"},
 "466":{"id":15635375108,"zip":"94915eeb5bc7b9464f8e0dc2f11072504db56e44abfe0d8f67fcafe9631ccb0f","member":"recovery.json","classification":"CROSS_PROCESS_LOCAL_RECOVERY_QUALIFIED_HOLD"},
 "467":{"id":15637187524,"zip":"001c1e9ab57b3554f5aeeb6a2eefda006ea6d7086e5de4ca29eac61a2ad685d6","member":"reconciliation.json","classification":"TWO_ORIGINAL_RECOVERY_RECEIPTS_RECONCILED_GITHUB_HOLD"},
}
def sha(data):return hashlib.sha256(data).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def result(code,**fields):return {**HOLD,"classification":code,**fields}
def extract(key,raw):
    cfg=PINS[key]
    if raw is None:return "SOURCE_DISAPPEARED_HOLD",None,None
    if type(raw) is not bytes or not 0<len(raw)<=1048576:return "SOURCE_BYTES_BOUND_INVALID_HOLD",None,None
    if sha(raw)!=cfg["zip"]:return "SOURCE_ZIP_MUTATED_OR_FORKED_HOLD",None,None
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            info=z.infolist()
            if len(info)!=1 or info[0].filename!=cfg["member"] or info[0].is_dir() or not 0<info[0].file_size<=65536:
                return "SOURCE_MEMBER_FORK_HOLD",None,None
            body=z.read(info[0])
        data=json.loads(body)
    except (zipfile.BadZipFile,RuntimeError,ValueError,TypeError,UnicodeDecodeError):
        return "SOURCE_MEMBER_UNREADABLE_HOLD",None,None
    if type(data) is not dict or data.get("classification")!=cfg["classification"]:
        return "SOURCE_CLASSIFICATION_FORK_HOLD",None,None
    if any(type(data.get(k)) is not type(v) or data.get(k)!=v for k,v in HOLD.items()):
        return "SOURCE_GOVERNANCE_FORK_HOLD",None,None
    return "SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD",data,sha(body)
def compare(raws):
    if type(raws) is not dict or set(raws)!=set(PINS):return result("SOURCE_SET_INCOMPLETE_HOLD")
    extracted={}
    statuses={}
    for key in ("465","466","467"):
        status,record,member_sha=extract(key,raws[key])
        statuses[key]=status
        if status!="SOURCE_EXACT_BYTES_REPRODUCED_GITHUB_HOLD":
            return result("CROSS_RUN_SOURCE_PARITY_BLOCKED_HOLD",source_status=statuses,failed_source=key)
        extracted[key]=(record,member_sha)
    r465,h465=extracted["465"];r466,h466=extracted["466"];r467,h467=extracted["467"]
    if (r465.get("head_sha256")!=GENESIS or r466.get("head_sha256")!=GENESIS
        or r467.get("original_head_sha256")!=GENESIS
        or r467.get("original_465_zip_sha256")!=PINS["465"]["zip"]
        or r467.get("original_466_zip_sha256")!=PINS["466"]["zip"]
        or r467.get("original_465_member_sha256")!=h465
        or r467.get("original_466_member_sha256")!=h466):
        return result("CROSS_RUN_MEMBER_ANCESTRY_FORK_HOLD")
    for item in (r465,r466,r467):
        if type(item.get("accepted_witness_count")) is not int or item["accepted_witness_count"]!=0:
            return result("ACCEPTED_WITNESS_COUNT_FORK_HOLD")
    if r465.get("quarantined_count")!=0 or r466.get("quarantined_count")!=0 or r467.get("independent_external_storage_observed") is not False or r467.get("historical_originals_amended") is not False:
        return result("STORAGE_OR_HISTORY_FORK_HOLD")
    return result("THREE_ORIGINAL_ARCHIVES_CROSS_RUN_PARITY_GITHUB_HOLD",
                  source_artifact_ids={k:v["id"] for k,v in PINS.items()},
                  source_zip_sha256={k:v["zip"] for k,v in PINS.items()},
                  source_member_sha256={"465":h465,"466":h466,"467":h467},
                  source_status=statuses,original_head_sha256=GENESIS,
                  accepted_witness_count=0,history_amended=False,
                  independent_external_retention_verified=False)
def main():
    p=argparse.ArgumentParser()
    for n in ("465","466","467"):p.add_argument("--zip"+n,type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:
        raws={n:getattr(a,"zip"+n).read_bytes() for n in ("465","466","467")}
        r=compare(raws)
    except OSError:r=result("SOURCE_ACQUISITION_UNAVAILABLE_HOLD")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.out.exists() or a.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    payload=canonical(r)+b"\n"
    with a.out.open("xb") as f:f.write(payload);f.flush();os.fsync(f.fileno())
    if a.out.read_bytes()!=payload:raise SystemExit("OUTPUT_READBACK_FAILED")
    print(r["classification"])
    return 0 if r["classification"]=="THREE_ORIGINAL_ARCHIVES_CROSS_RUN_PARITY_GITHUB_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
