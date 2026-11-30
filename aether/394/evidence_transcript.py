#!/usr/bin/env python3
"""AETHER-394: explicit root candidate, maintained Updater, exact acquisition transcript.
The historical root is public-source material, NOT an independently held trust pin.
"""
import argparse,hashlib,json,os,sys
from pathlib import Path
from datetime import datetime,timezone

PHASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PHASE/"393"))
from bootstrap_preflight import inspect_root,KNOWN_GIT_BLOB
MIRROR="https://tuf-repo-cdn.sigstore.dev/"
TARGET="trusted_root.json"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False,
 "independent_bootstrap_custody_verified":False}
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,why):
 if not ok:raise ValueError(why)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def safe_read(path,root,limit):
 p=Path(path)
 need(not p.is_symlink(),"SYMLINK_DENIED")
 resolved=p.resolve()
 need(resolved.is_relative_to(root),"PATH_ESCAPE")
 b=p.read_bytes()
 need(0<len(b)<=limit,"RECORD_SIZE")
 return b
def capture(root_bytes,work_dir,archive_dir,*,online=False,updater_factory=None,clock=None):
 """Injectable updater is testing only, never classified as a live TUF operation."""
 if not online:
  return {**HOLD,"classification":"NOT_ATTEMPTED_HOLD"}
 need(type(root_bytes) is bytes,"ROOT_TYPE")
 inspected=inspect_root(root_bytes,KNOWN_GIT_BLOB)
 need(inspected["root_version"]==10,"BOOTSTRAP_VERSION")
 work=Path(work_dir).resolve(); archive=Path(archive_dir).resolve()
 need(work!=Path("/") and archive!=Path("/") and work!=archive,"WORKDIR")
 need(not Path(work_dir).is_symlink() and not Path(archive_dir).exists(),
      "ARCHIVE_EXISTS_OR_SYMLINK")
 (work/"metadata").mkdir(parents=True,exist_ok=True)
 (work/"targets").mkdir(parents=True,exist_ok=True)
 testing=updater_factory is not None or clock is not None
 if updater_factory is None:
  try:from tuf.ngclient import Updater as updater_factory
  except ImportError as e:raise RuntimeError("PYTHON_TUF_NOT_INSTALLED") from e
 updater=updater_factory(metadata_dir=str(work/"metadata"),metadata_base_url=MIRROR,
   target_dir=str(work/"targets"),target_base_url=MIRROR+"targets/",bootstrap=root_bytes)
 updater.refresh()
 info=updater.get_targetinfo(TARGET)
 need(info is not None,"TARGET_MISSING")
 path=updater.download_target(info)
 target=safe_read(path,work/"targets",131072)
 need(type(info.length) is int and info.length==len(target),"TARGET_LENGTH")
 need(type(info.hashes) is dict and info.hashes.get("sha256")==sha(target),
      "TARGET_DIGEST")
 try:obj=json.loads(target)
 except (ValueError,UnicodeError) as e:raise ValueError("TARGET_JSON") from e
 need(type(obj) is dict and type(obj.get("tlogs")) is list,"TARGET_SCHEMA")
 records={"bootstrap-root.json":root_bytes,"trusted_root.json":target}
 for role in ("root","timestamp","snapshot","targets"):
  p=work/"metadata"/(role+".json")
  records["metadata/"+role+".json"]=safe_read(p,work/"metadata",1048576)
 need(records["metadata/root.json"]!=b"","UPDATED_ROOT_MISSING")
 timestamp=(clock or (lambda:datetime.now(timezone.utc)))()
 need(type(timestamp) is datetime and timestamp.tzinfo is not None,"CLOCK_TYPE")
 manifest={ "schema":"AETHER-394/transcript-v1",
  "classification":"INJECTED_UPDATER_TRANSCRIPT_HOLD" if testing else "TUF_CLIENT_TRANSCRIPT_HOLD",
  "source_candidate_git_blob":KNOWN_GIT_BLOB,"source_candidate_sha256":sha(root_bytes),
  "observation_utc_claim":timestamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
  "records":{name:{"sha256":sha(raw),"bytes":len(raw)} for name,raw in sorted(records.items())},
  "independent_bootstrap_custody_verified":False,
  "trusted_timestamp_verified":False,"operational_authority":"HOLD"}
 archive.mkdir(parents=True,exist_ok=False)
 try:
  for name,raw in records.items():
   dst=archive/name;dst.parent.mkdir(parents=True,exist_ok=True)
   with dst.open("xb") as f:f.write(raw)
  with (archive/"manifest.json").open("xb") as f:f.write(canonical(manifest)+b"\n")
 except Exception:
  # Failure is quarantine. Do not claim a completed transcript.
  raise
 return {**HOLD,"classification":manifest["classification"],
   "manifest_sha256":sha(canonical(manifest)+b"\n"),
   "record_count":len(records),"source_candidate_sha256":sha(root_bytes),
   "limitations":["CANDIDATE_ROOT_CUSTODY_UNVERIFIED","CLOCK_NOT_TRUSTED",
                  "RETRIEVAL_SOURCE_NOT_ATTESTED_BY_INDEPENDENT_WITNESS"]}
def verify_archive(archive_dir):
 archive=Path(archive_dir).resolve()
 manifest_bytes=safe_read(archive/"manifest.json",archive,32768)
 try:m=json.loads(manifest_bytes)
 except (ValueError,UnicodeError) as e:raise ValueError("MANIFEST_JSON") from e
 need(type(m) is dict and m.get("schema")=="AETHER-394/transcript-v1","MANIFEST_SCHEMA")
 need(type(m.get("records")) is dict and len(m["records"])==6,"RECORD_COUNT")
 need(m.get("operational_authority")=="HOLD" and
      m.get("independent_bootstrap_custody_verified") is False,"AUTHORITY_CHANGED")
 for name,descriptor in m["records"].items():
  need(name in ("bootstrap-root.json","trusted_root.json",
        "metadata/root.json","metadata/timestamp.json",
        "metadata/snapshot.json","metadata/targets.json"),"RECORD_NAME")
  data=safe_read(archive/name,archive,1048576)
  need(type(descriptor) is dict and set(descriptor)=={"sha256","bytes"} and
       sha(data)==descriptor["sha256"] and len(data)==descriptor["bytes"],"RECORD_FORK")
 root=(archive/"bootstrap-root.json").read_bytes()
 need(inspect_root(root,KNOWN_GIT_BLOB)["root_version"]==10,"BOOTSTRAP_CHANGED")
 return {**HOLD,"classification":"EXACT_ARCHIVE_REPLAY_HOLD",
         "manifest_sha256":sha(manifest_bytes),"record_count":6}
def assess(fn,*args,**kwargs):
 try:return fn(*args,**kwargs)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,RuntimeError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:140]}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--online",action="store_true")
 p.add_argument("--work-dir",type=Path,required=True)
 p.add_argument("--archive-dir",type=Path,required=True)
 p.add_argument("--root-file",type=Path,default=PHASE/"393/evidence/sigstore-root-history-10.json")
 args=p.parse_args()
 if not args.online:
  print(json.dumps({**HOLD,"classification":"NOT_ATTEMPTED_HOLD"}));return 0
 result=assess(capture,args.root_file.read_bytes(),args.work_dir,args.archive_dir,online=True)
 print(json.dumps(result,sort_keys=True))
 return 0 if result["classification"]=="TUF_CLIENT_TRANSCRIPT_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
