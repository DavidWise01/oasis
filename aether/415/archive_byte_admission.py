#!/usr/bin/env python3
"""AETHER-415-RS: actual bounded AETHER-411 artifact byte admission.
The AETHER-414 locator is independently compared with GitHub run/artifact
metadata. ZIP member bytes and report semantics are checked before HOLD output.
"""
import argparse,hashlib,io,json,os,sys,urllib.error,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"414"))
import upstream_run_admission as upstream

API="https://api.github.com/repos/DavidWise01/oasis/actions"
COMMIT=upstream.UPSTREAM_COMMIT
WORKFLOW=upstream.UPSTREAM_PATH
ARTIFACT_NAME=upstream.UPSTREAM_ARTIFACT
MAX_ARCHIVE=1048576
MAX_REPORT=65536
HOLD=dict(operational_authority="HOLD",physical_act_allowed=False,
 physical_qualification_percent=0,independent_custody_verified=False,
 trusted_timestamp_verified=False,historical_finality_verified=False)

def require(value,reason):
 if not value:raise ValueError(reason)
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def api(url,loader=None,limit=1048576):
 require(type(url) is str and url.startswith(API+"/"),"API_URL_DENIED")
 if loader is not None:raw=loader(url)
 else:
  headers={"Accept":"application/vnd.github+json","User-Agent":"AETHER-415-RS",
           "X-GitHub-Api-Version":"2022-11-28"}
  if os.getenv("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  class StripBearer(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,request,fp,code,message,h,newurl):
    require(newurl.startswith("https://"),"ARTIFACT_NON_HTTPS_REDIRECT")
    new=super().redirect_request(request,fp,code,message,h,newurl)
    require(new is not None,"ARTIFACT_REDIRECT_DENIED")
    new.remove_header("Authorization")
    new.remove_unredirected_header("Authorization")
    return new
  with urllib.request.build_opener(StripBearer()).open(
   urllib.request.Request(url,headers=headers),timeout=20) as response:
   require(response.status==200,"API_HTTP_STATUS")
   raw=response.read(limit+1)
 require(type(raw) is bytes and 0<len(raw)<=limit,"API_RESPONSE_BOUND")
 return raw
def json_api(url,loader=None):
 try:response=json.loads(api(url,loader))
 except (ValueError,UnicodeError) as e:raise ValueError("API_JSON_INVALID") from e
 require(type(response) is dict,"API_SCHEMA")
 return response
def zip_json(raw):
 require(type(raw) is bytes and 0<len(raw)<=MAX_ARCHIVE,"ZIP_SIZE")
 try:
  with zipfile.ZipFile(io.BytesIO(raw)) as archive:
   entries=archive.infolist()
   require(len(entries)==1,"ZIP_ENTRY_COUNT")
   item=entries[0]
   require(item.filename in ("intake.json","aether411-output/intake.json"),
           "ZIP_MEMBER_NAME")
   require(not item.is_dir() and item.file_size<=MAX_REPORT and
    ((item.external_attr>>16)&0o170000)!=0o120000,"ZIP_UNSAFE_MEMBER")
   content=archive.read(item)
 except (OSError,RuntimeError,zipfile.BadZipFile) as error:
  raise ValueError("ZIP_CORRUPTED") from error
 require(0<len(content)<=MAX_REPORT,"JSON_BYTE_BOUND")
 try:report=json.loads(content)
 except (ValueError,UnicodeError) as error:raise ValueError("REPORT_INVALID_JSON") from error
 require(type(report) is dict,"REPORT_SCHEMA")
 return report,content
def require_hold(record,reason):
 require(type(record) is dict and record.get("operational_authority")=="HOLD" and
  all(record.get(k) is False for k in
   ("physical_act_allowed","independent_custody_verified","trusted_timestamp_verified",
    "historical_finality_verified")),reason)
def check_report(report):
 require_hold(report,"REPORT_AUTHORITY")
 category=report.get("classification")
 if category=="RUN_NOT_OBSERVED_HOLD":
  require("run_id" not in report and "artifact_id" not in report,
          "FALSE_RUN_DETAILS")
  return {"report_classification":category,"next_action":"DISCOVER_ACTUAL_AETHER409_RUN"}
 if category=="AETHER411_EVIDENCE_QUARANTINE_HOLD":
  require(type(report.get("reason")) is str,"QUARANTINE_REASON")
  return {"report_classification":category,"next_action":"INSPECT_EXACT_AETHER411_API_ERROR"}
 require(category=="HOSTED_RECEIPT_TRIAGED_HOLD","REPORT_CLASSIFICATION")
 require(report.get("source_commit")=="02900cf7121b47dd62005dc821be165f8bd0b51d",
         "AETHER409_COMMIT_FORK")
 needrun=report.get("run_id")
 require(type(needrun) is int and needrun>0 and type(report.get("run_attempt")) is int
  and report["run_attempt"]>0,"AETHER409_RUN_ID")
 require(type(report.get("artifact_id")) is int and report["artifact_id"]>0,
         "AETHER409_ARTIFACT_ID")
 digest_value=report.get("artifact_report_sha256")
 require(type(digest_value) is str and len(digest_value)==64 and
  all(ch in "0123456789abcdef" for ch in digest_value),"AETHER409_REPORT_HASH")
 require(report.get("triage_classification") in (
   "NON_CRYPTOGRAPHIC_EVIDENCE_BLOCKER_HOLD",
   "SIMULATED_EVIDENCE_NO_REMEDIATION_HOLD",
   "HOSTED_SUCCESS_REPORTED_NO_PATCH_HOLD",
   "CRYPTO_FAILURE_REPORTED_REQUIRES_LOG_REPLAY_HOLD"),"TRIAGE_CLASSIFICATION")
 require(report.get("triage_classification")!="SIMULATED_EVIDENCE_NO_REMEDIATION_HOLD",
         "SIMULATED_TRIAGE_NOT_LIVE")
 return {"report_classification":category,
  "underlying_aether409_run_id":needrun,
  "underlying_aether409_artifact_id":report["artifact_id"],
  "underlying_aether409_report_sha256":digest_value,
  "triage_classification":report["triage_classification"],
  "remediation_domain":report.get("remediation_domain"),
  "next_action":report.get("next_action")}
def assess_locator(locator,meta_loader=None,archive_loader=None):
 require_hold(locator,"LOCATOR_AUTHORITY")
 if locator.get("classification")!="UPSTREAM_RUN_AND_ARTIFACT_LOCATED_HOLD":
  require(locator.get("classification") in (
   "UPSTREAM_NOT_ATTESTED_HOLD","NON_RUN_REMEDIATION_HOLD",
   "UPSTREAM_RUN_INCOMPLETE_HOLD","UPSTREAM_ARTIFACT_NOT_OBSERVED_HOLD",
   "UPSTREAM_ARTIFACT_EXPIRED_HOLD","UPSTREAM_CUSTODY_QUARANTINE_HOLD",
   "BOUNDARY_RECEIPT_NOT_OBSERVED_HOLD"),"LOCATOR_CLASS")
  return {**HOLD,"classification":"UPSTREAM_ARTIFACT_BYTES_UNOBSERVED_HOLD",
   "source_locator_classification":locator["classification"]}
 require(locator.get("upstream_commit")==COMMIT and
   locator.get("upstream_workflow")==WORKFLOW and
   locator.get("artifact_name")==ARTIFACT_NAME,"LOCATOR_SOURCE_FORK")
 runid=locator.get("upstream_run_id")
 attempt=locator.get("upstream_attempt")
 artifact_id=locator.get("artifact_id")
 require(type(runid) is int and runid>0 and type(attempt) is int and attempt>0
   and type(artifact_id) is int and artifact_id>0,"LOCATOR_IDS")
 run=json_api(API+"/runs/"+str(runid),meta_loader)
 path=run.get("path")
 require(run.get("id")==runid and run.get("head_sha")==COMMIT and
  type(path) is str and (path==WORKFLOW or path.startswith(WORKFLOW+"@")) and
  run.get("event") in ("push","workflow_dispatch") and
  run.get("run_attempt")==attempt and run.get("status")=="completed",
  "LIVE_RUN_FORK")
 listing=json_api(API+"/runs/"+str(runid)+"/artifacts?per_page=100",meta_loader)
 items=listing.get("artifacts")
 require(type(items) is list and type(listing.get("total_count")) is int and
   len(items)==listing["total_count"] and len(items)<=100,"ARTIFACT_PAGE_INCOMPLETE")
 matches=[x for x in items if type(x) is dict and x.get("id")==artifact_id]
 require(len(matches)==1 and matches[0].get("name")==ARTIFACT_NAME and
    matches[0].get("expired") is False and
    matches[0].get("workflow_run",{}).get("id",runid)==runid,"ARTIFACT_IDENTITY_FORK")
 uri=API+"/artifacts/"+str(artifact_id)+"/zip"
 raw=api(uri,archive_loader,MAX_ARCHIVE)
 report,report_bytes=zip_json(raw)
 outcome=check_report(report)
 return {**HOLD,"classification":"UPSTREAM_ARCHIVE_BYTES_QUALIFIED_HOLD",
   "upstream_run_id":runid,"upstream_attempt":attempt,"upstream_artifact_id":artifact_id,
   "source_commit":COMMIT,"archive_sha256":sha(raw),
   "archive_bytes":len(raw),"report_sha256":sha(report_bytes),
   "report_bytes":len(report_bytes),**outcome,
   "limitations":["ONE_GITHUB_CUSTODY_DOMAIN",
                  "ARCHIVE_CONTENT_VALIDATION_NOT_INDEPENDENT_HISTORICAL_CUSTODY"]}
def assess(locator,meta_loader=None,archive_loader=None):
 try:return assess_locator(locator,meta_loader,archive_loader)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as e:
  return {**HOLD,"classification":"AETHER415_ARCHIVE_QUARANTINE_HOLD",
   "reason":str(e)[:160]}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--locator",type=Path)
 p.add_argument("--output",type=Path,required=True)
 args=p.parse_args()
 try:
  result=assess(upstream.load(args.locator)) if args.locator else {
   **HOLD,"classification":"UPSTREAM_LOCATOR_NOT_OBSERVED_HOLD"}
 except (ValueError,OSError) as e:
  result={**HOLD,"classification":"AETHER415_ARCHIVE_QUARANTINE_HOLD",
          "reason":str(e)[:160]}
 args.output.parent.mkdir(parents=True,exist_ok=True)
 require(not args.output.is_symlink(),"OUTPUT_SYMLINK")
 raw=canon(result)+b"\n"
 with args.output.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 require(args.output.read_bytes()==raw,"OUTPUT_READBACK")
 print(json.dumps({"classification":result["classification"],"report_sha256":sha(raw)},sort_keys=True))
 return 0 if result["classification"]=="UPSTREAM_ARCHIVE_BYTES_QUALIFIED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
