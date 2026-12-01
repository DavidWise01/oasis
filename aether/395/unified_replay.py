#!/usr/bin/env python3
"""AETHER-395: fixed web-extracted Rekor observation + exact 394 archive replay.
All checks are evidence-integrity checks, not trusted historical custody.
"""
import argparse,hashlib,json,sys
from pathlib import Path
PARENT=Path(__file__).resolve().parents[1]
for phase in ("387","394"):
 sys.path.insert(0,str(PARENT/phase))
import rekor_v1,evidence_transcript as phase394
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False,
 "independent_bootstrap_custody_verified":False}
SOURCE_URL="https://rekor.sigstore.dev/api/v1/log"
FIXTURE=Path(__file__).resolve().parent/"evidence"/"rekor-v1-observed-20261130.json"
REQUIRED_RECORDS=frozenset(("bootstrap-root.json","trusted_root.json",
 "metadata/root.json","metadata/timestamp.json",
 "metadata/snapshot.json","metadata/targets.json","manifest.json"))
def need(value,reason):
 if not value:raise ValueError(reason)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def source_check(source):
 need(type(source) is dict and set(source)=={"schema","url","mode","claimed_utc","expected_sha256"},"SOURCE_SCHEMA")
 need(source["schema"]=="AETHER-395/source-v1","SOURCE_VERSION")
 need(source["url"]==SOURCE_URL,"SOURCE_URL")
 need(source["mode"] in ("WEB_EXTRACTED_JSON","DIRECT_HTTPS_CAPTURE"),"SOURCE_MODE")
 need(type(source["expected_sha256"]) is str and len(source["expected_sha256"])==64,"SOURCE_PIN_FORMAT")
 # A named capture mode is only a claim; neither mode proves an authenticated transport or a timestamp.
 need(type(source["claimed_utc"]) is str and
      __import__("re").fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",source["claimed_utc"]),"CLAIMED_TIME_FORMAT")
def qualify_checkpoint(raw,source):
 source_check(source)
 need(type(raw) is bytes and sha(raw)==source["expected_sha256"],"CHECKPOINT_DIGEST_CHANGED")
 parsed=rekor_v1.verify_raw(raw,source["expected_sha256"])
 return {**HOLD,"classification":"PUBLIC_CHECKPOINT_OBSERVATION_HOLD",
  "transport_attested":False,"signed_note_verified_with_trusted_key":False,
  "source_mode_claim":source["mode"],"source_url":SOURCE_URL,
  "checkpoint_sha256":sha(raw),
  "checkpoint_tree_id":parsed["active_checkpoint"]["tree_id"],
  "checkpoint_tree_size":parsed["active_checkpoint"]["tree_size"],
  "checkpoint_root":parsed["active_checkpoint"]["root_sha256"],
  "inactive_shards":parsed["inactive_shards"]}
def replay(archive_dir,checkpoint_raw,source,*,expected_archive_manifest_sha256):
 """Never accept a caller-authored receipt as proof of a real TUF run."""
 checkpoint=qualify_checkpoint(checkpoint_raw,source)
 path=Path(archive_dir)
 need(path.exists() and path.is_dir() and not path.is_symlink(),"ARCHIVE_NOT_DIRECTORY")
 # Reject unexpected names and symlinks even if the 394 manifest omits them.
 files=set()
 for item in path.rglob("*"):
  need(not item.is_symlink(),"ARCHIVE_SYMLINK")
  if item.is_file():files.add(item.relative_to(path).as_posix())
 need(files==REQUIRED_RECORDS,"ARCHIVE_FILE_SET_CHANGED")
 prior=phase394.verify_archive(path)
 need(type(expected_archive_manifest_sha256) is str and
      prior["manifest_sha256"]==expected_archive_manifest_sha256,"ARCHIVE_MANIFEST_PIN_CHANGED")
 manifest=json.loads((path/"manifest.json").read_bytes())
 need(manifest["classification"]=="TUF_CLIENT_TRANSCRIPT_HOLD","LIVE_TUF_TRANSCRIPT_REQUIRED")
 # A caller-controlled manifest can forge this string. Thus this is a *claim* not attestation.
 return {**HOLD,"classification":"REKOR_AND_TUF_TRANSCRIPT_REPLAY_HOLD",
  "checkpoint_sha256":checkpoint["checkpoint_sha256"],
  "checkpoint_tree_size":checkpoint["checkpoint_tree_size"],
  "archive_manifest_sha256":prior["manifest_sha256"],
  "source_mode_claim":source["mode"],"transport_attested":False,
  "live_tuf_run_independently_attested":False,
  "signed_checkpoint_verified_with_tuf_key":False,
  "limitations":["MANIFEST_CLASSIFICATION_IS_NOT_CRYPTOGRAPHIC_ATTESTATION",
   "WEB_EXTRACTION_IS_NOT_RAW_TRANSPORT_EVIDENCE",
   "NO_AUTHENTICATED_HISTORICAL_TIMESTAMP","NO_INDEPENDENT_ROOT_CUSTODY"]}
def assess(fn,*args,**kwargs):
 try:return fn(*args,**kwargs)
 except (ValueError,TypeError,KeyError,AttributeError,OSError) as e:
  return {**HOLD,"classification":"QUARANTINE_HOLD","reason":str(e)[:140]}
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--checkpoint",type=Path,default=FIXTURE)
 ap.add_argument("--archive",type=Path)
 ap.add_argument("--manifest-sha256")
 args=ap.parse_args()
 raw=args.checkpoint.read_bytes()
 source={"schema":"AETHER-395/source-v1","url":SOURCE_URL,
 "mode":"WEB_EXTRACTED_JSON","claimed_utc":"2026-11-30T23:00:00Z",
 "expected_sha256":sha(raw)}
 result=assess(replay,args.archive,raw,source,expected_archive_manifest_sha256=args.manifest_sha256) if args.archive else assess(qualify_checkpoint,raw,source)
 print(json.dumps(result,sort_keys=True))
 return 0 if result["classification"] in ("PUBLIC_CHECKPOINT_OBSERVATION_HOLD",
  "REKOR_AND_TUF_TRANSCRIPT_REPLAY_HOLD") else 1
if __name__=="__main__":raise SystemExit(main())
