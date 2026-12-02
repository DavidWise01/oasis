"""AETHER-453: distinct historical original 444 artifact branch; fail-closed HOLD."""
import argparse,hashlib,io,json,os,zipfile
from pathlib import Path
PIN_ZIP="3652aae91be1f96b320385fbe21df931f870e975fdef44b51ae033709892a505"
PIN_JSON="96d32ba2606ebc16fe0ce8732e2ab78a5177e48d466b52bc090a0746f7a73701"
SOURCE_SHA="ef2d92477f4d311b58d0c754538ac65e685d0ae4"
RUN_ID=46768015592
JOB_ID=143073804122
ARTIFACT_ID=15551485592
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def qualify(raw):
    base={**HOLD,"source_branch":"NEW_453_INDEPENDENT_TIME_GITHUB_REREAD",
          "distinct_custody_domains":1,"independent_original_444_custody":False}
    if type(raw) is not bytes or not 0<len(raw)<=1048576:
        return {**base,"classification":"ORIGINAL_444_ZIP_UNOBSERVED_HOLD"}
    if sha(raw)!=PIN_ZIP:
        return {**base,"classification":"ORIGINAL_444_ZIP_DIGEST_FORK_HOLD"}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members=z.infolist()
            if len(members)!=1 or members[0].filename!="blocker.json" or members[0].is_dir() or not 0<members[0].file_size<=65536:
                raise ValueError("ZIP_STRUCTURE")
            body=z.read(members[0])
        if sha(body)!=PIN_JSON: raise ValueError("MEMBER_HASH")
        data=json.loads(body)
        if type(data) is not dict: raise ValueError("JSON_OBJECT")
    except (ValueError,TypeError,zipfile.BadZipFile,RuntimeError,OSError):
        return {**base,"classification":"ORIGINAL_444_MEMBER_QUARANTINED_HOLD"}
    if not all(type(data.get(k)) is type(v) and data[k]==v for k,v in HOLD.items()):
        return {**base,"classification":"ORIGINAL_444_GOVERNANCE_FORK_HOLD"}
    if data.get("classification")!="ORIGINAL_FIRST_NONPASSING_STEP_OBSERVED_HOLD":
        return {**base,"classification":"ORIGINAL_444_CLASSIFICATION_FORK_HOLD"}
    return {**base,"classification":"ORIGINAL_444_ARCHIVE_BYTES_VERIFIED_GITHUB_HOLD",
            "source_commit":SOURCE_SHA,"source_444_run_id":RUN_ID,
            "source_444_run_attempt":1,"source_444_job_id":JOB_ID,
            "source_444_artifact_id":ARTIFACT_ID,
            "original_444_zip_sha256":PIN_ZIP,"original_444_json_sha256":PIN_JSON,
            "original_443_run_reported":data.get("run_id"),
            "historical_445_receipt_amended":False}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--zip",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    try: record=qualify(args.zip.read_bytes())
    except OSError:record=qualify(None)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    if args.out.exists() or args.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    encoded=json.dumps(record,sort_keys=True,separators=(",",":")).encode()+b"\n"
    with args.out.open("xb") as f:
        f.write(encoded);f.flush();os.fsync(f.fileno())
    if args.out.read_bytes()!=encoded:raise SystemExit("OUTPUT_READBACK")
    print(record["classification"])
    return 0 if record["classification"]=="ORIGINAL_444_ARCHIVE_BYTES_VERIFIED_GITHUB_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
