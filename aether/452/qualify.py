"""AETHER-452 — qualify original 445 diagnostic and reject invented 444 identities."""
import argparse, hashlib, io, json, os, zipfile
from pathlib import Path

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "independent_custody_verified":False,"trusted_timestamp_verified":False,
      "historical_finality_verified":False}
PIN445_ZIP="f7567e10583da15be5581c254f636b4ec32f8946bba338047d21d9a0185512b8"
PIN445_MEMBER="58aeb3b606320a167e05fca68c18cbe6b6f8e4949b5a88d3b6945ce2eae672e3"

def sha(data):return hashlib.sha256(data).hexdigest()
def verdict(raw):
    if type(raw) is not bytes or not 0<len(raw)<=1048576:
        return {**HOLD,"classification":"445_ARCHIVE_SIZE_INVALID_HOLD"}
    if sha(raw)!=PIN445_ZIP:
        return {**HOLD,"classification":"445_ARCHIVE_HASH_MISMATCH_HOLD"}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members=z.infolist()
            if len(members)!=1 or members[0].filename!="diagnostic.json" or members[0].is_dir() or members[0].file_size>65536:
                raise ValueError("ZIP_MEMBER_INVALID")
            body=z.read(members[0])
        if sha(body)!=PIN445_MEMBER:raise ValueError("MEMBER_HASH_MISMATCH")
        record=json.loads(body)
        if type(record) is not dict:raise ValueError("DIAGNOSTIC_NOT_OBJECT")
    except (ValueError,TypeError,zipfile.BadZipFile,RuntimeError,OSError):
        return {**HOLD,"classification":"445_MEMBER_INVALID_HOLD"}
    if not all(type(record.get(k)) is type(v) and record[k]==v for k,v in HOLD.items()):
        return {**HOLD,"classification":"445_GOVERNANCE_FORK_HOLD"}
    fields={"source_445_zip_sha256":sha(raw),"source_445_member_sha256":sha(body)}
    source=record.get("source_444_run_id")
    if type(source) is not int or source<=0:
        return {**HOLD,**fields,"classification":"ORIGINAL_444_RUN_ID_ABSENT_HOLD",
                "archived_classification":record.get("classification"),
                "archived_error_type":record.get("error_type"),
                "source_444_id_inherited":False}
    return {**HOLD,**fields,"classification":"444_RUN_ID_PRESENT_REQUIRES_ORIGINAL_VALIDATION_HOLD",
            "source_444_run_id":source,"source_444_id_inherited":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--zip",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:
        raw=a.zip.read_bytes()
        record=verdict(raw)
    except OSError:
        record={**HOLD,"classification":"445_ARCHIVE_UNAVAILABLE_HOLD"}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if a.out.exists() or a.out.is_symlink():raise SystemExit("OUTPUT_EXISTS")
    data=json.dumps(record,sort_keys=True,separators=(",",":")).encode()+b"\n"
    with a.out.open("xb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    assert a.out.read_bytes()==data
    print(record["classification"])
    return 0 if record["classification"]=="ORIGINAL_444_RUN_ID_ABSENT_HOLD" else 1

if __name__=="__main__":raise SystemExit(main())
