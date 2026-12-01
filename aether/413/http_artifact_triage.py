#!/usr/bin/env python3
"""AETHER-413-RS: inspect exact AETHER-412 hosted Actions boundary artifact.
Distinct missing-run, permission, workflow-registration and run-discovery outcomes.
Every classification is observation-only HOLD.
"""
import argparse, hashlib, io, json, os, re, urllib.error, urllib.request, zipfile
from pathlib import Path

API="https://api.github.com/repos/DavidWise01/oasis/actions"
WORKFLOW="aether412-actions-boundary.yml"
WORKFLOW_PATH=".github/workflows/"+WORKFLOW
SOURCE_SHA="ff329e1140d0ed5c954a8a35429e4ac2dcb1a803"
ARTIFACT="aether412-actions-boundary-hold"
MEMBER="aether412-output/boundary.json"
MAX_ARCHIVE=1048576
MAX_REPORT=65536
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False}

ACTIONS={
 "API_PERMISSION_OR_POLICY_BLOCK_HOLD":("ACCESS","CHECK_ACTIONS_READ_PERMISSION_AND_TOKEN_POLICY"),
 "WORKFLOW_NOT_VISIBLE_OR_NOT_REGISTERED_HOLD":("REGISTRATION","CHECK_WORKFLOW_PATH_DEFAULT_BRANCH_AND_REGISTRATION"),
 "GITHUB_API_RATE_LIMIT_OR_SERVER_HOLD":("TRANSPORT","RETRY_WITH_BOUNDED_BACKOFF_AND_RETAIN_HTTP_STATUS"),
 "API_TRANSPORT_UNKNOWN_HOLD":("TRANSPORT","INSPECT_EXACT_ENDPOINT_AND_HTTP_STATUS"),
 "WORKFLOW_REGISTERED_INACTIVE_HOLD":("REGISTRATION","INSPECT_DISABLED_REASON_BEFORE_AUTHORIZED_ENABLEMENT"),
 "ACTIVE_WORKFLOW_NO_MATCHING_RUN_RETURNED_HOLD":("DISCOVERY","INSPECT_PUSH_FILTER_AND_DISPATCH_EVENTS"),
 "MATCHING_HOSTED_RUN_DISCOVERED_HOLD":("RUN_ACQUISITION","FETCH_EXACT_AETHER411_RUN_AND_ARTIFACT"),
 "MALFORMED_REGISTRATION_EVIDENCE_HOLD":("SCHEMA","RECONCILE_API_RESPONSE_AND_COMPLETE_PAGINATION")}
def require(v,reason):
 if not v:raise ValueError(reason)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def path_valid(p):return type(p) is str and (p==WORKFLOW_PATH or p.startswith(WORKFLOW_PATH+"@"))
def request(url,transport=None,limit=MAX_ARCHIVE):
 require(type(url) is str and url.startswith(API+"/"),"ENDPOINT_DENIED")
 if transport is not None:raw=transport(url)
 else:
  headers={"Accept":"application/vnd.github+json","User-Agent":"AETHER-413-RS",
           "X-GitHub-Api-Version":"2022-11-28"}
  if os.getenv("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  class NoAuthRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,req,fp,code,msg,h,newurl):
    require(newurl.startswith("https://"),"INSECURE_REDIRECT")
    result=super().redirect_request(req,fp,code,msg,h,newurl)
    require(result is not None,"REDIRECT_REFUSED")
    result.remove_header("Authorization")
    result.remove_unredirected_header("Authorization")
    return result
  opener=urllib.request.build_opener(NoAuthRedirect())
  with opener.open(urllib.request.Request(url,headers=headers),timeout=20) as resp:
   require(resp.status==200,"HTTP_STATUS")
   raw=resp.read(limit+1)
 require(type(raw) is bytes and 0<len(raw)<=limit,"RESPONSE_BOUND")
 return raw
def json_api(url,transport=None):
 try:obj=json.loads(request(url,transport))
 except (UnicodeError,ValueError) as e:raise ValueError("API_JSON") from e
 require(type(obj) is dict,"API_OBJECT")
 return obj
def verify_run(run,rid=None):
 require(type(run) is dict and type(run.get("id")) is int and run["id"]>0,"RUN_ID")
 if rid is not None:require(run["id"]==rid,"RUN_ID_FORK")
 require(run.get("head_sha")==SOURCE_SHA and path_valid(run.get("path")) and
   run.get("event") in ("push","workflow_dispatch"),"RUN_PROVENANCE")
 require(type(run.get("run_attempt")) is int and run["run_attempt"]>0,"RUN_ATTEMPT")
 return run
def discover(transport=None):
 response=json_api(API+"/workflows/"+WORKFLOW+"/runs?head_sha="+SOURCE_SHA+"&per_page=100",transport)
 rows=response.get("workflow_runs")
 require(type(rows) is list and type(response.get("total_count")) is int and
   response["total_count"]==len(rows) and len(rows)<=100,"RUN_PAGE_INCOMPLETE")
 matches=[verify_run(row) for row in rows]
 if not matches:return None
 matches.sort(key=lambda r:(str(r.get("created_at","")),r["id"],r["run_attempt"]))
 return matches[-1]["id"]
def unzip_report(raw):
 require(type(raw) is bytes and 0<len(raw)<=MAX_ARCHIVE,"ZIP_BOUND")
 try:
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   records=z.infolist()
   require(len(records)==1,"ZIP_MEMBER_COUNT")
   item=records[0]
   require(item.filename in (MEMBER,"boundary.json"),"ZIP_MEMBER_NAME")
   require(not item.is_dir() and item.file_size<=MAX_REPORT and
    ((item.external_attr>>16)&0o170000)!=0o120000,"ZIP_UNSAFE")
   data=z.read(item)
 except (OSError,RuntimeError,zipfile.BadZipFile) as e:raise ValueError("ZIP_INVALID") from e
 require(0<len(data)<=MAX_REPORT,"REPORT_SIZE")
 try:report=json.loads(data)
 except (UnicodeError,ValueError) as e:raise ValueError("REPORT_JSON") from e
 require(type(report) is dict,"REPORT_TYPE")
 return report,data
def qualify_report(report):
 require(report.get("operational_authority")=="HOLD" and
   all(report.get(k) is False for k in ("physical_act_allowed","independent_custody_verified",
      "trusted_timestamp_verified","historical_finality_verified")),"AUTHORITY_FORK")
 category=report.get("classification")
 require(category in ACTIONS,"UNKNOWN_HTTP_CLASSIFICATION")
 stage=report.get("stage")
 if category.startswith("API_") or category=="GITHUB_API_RATE_LIMIT_OR_SERVER_HOLD":
  require(stage in ("workflow_registration","run_enumeration"),"FAILED_STAGE_MISSING")
  status=report.get("http_status")
  if category=="API_PERMISSION_OR_POLICY_BLOCK_HOLD":
   require(status in (401,403),"HTTP_PERMISSION_FORK")
  if category=="WORKFLOW_NOT_VISIBLE_OR_NOT_REGISTERED_HOLD":
   require(status==404,"HTTP_NOT_FOUND_FORK")
  if category=="GITHUB_API_RATE_LIMIT_OR_SERVER_HOLD":
   require(type(status) is int and (status==429 or status>=500),"HTTP_RETRY_FORK")
 if category in ("WORKFLOW_REGISTERED_INACTIVE_HOLD",
    "ACTIVE_WORKFLOW_NO_MATCHING_RUN_RETURNED_HOLD","MATCHING_HOSTED_RUN_DISCOVERED_HOLD"):
  require(report.get("workflow_path")==".github/workflows/aether411-intake.yml"
    and report.get("target_commit")=="59d21e599ea033ac88ed0d55e48e05e1ba581a30",
    "UPSTREAM_WORKFLOW_FORK")
 if category=="MATCHING_HOSTED_RUN_DISCOVERED_HOLD":
  require(type(report.get("run_id")) is int and report["run_id"]>0 and
   type(report.get("run_attempt")) is int and report["run_attempt"]>0,
   "UPSTREAM_RUN_ID")
 domain,action=ACTIONS[category]
 return {"source_classification":category,"remediation_domain":domain,
         "next_action":action,"reported_upstream_run_id":report.get("run_id"),
         "http_status":report.get("http_status"),"failed_stage":stage}
def evaluate(run_id,transport=None,archive=None):
 require(type(run_id) is int and run_id>0,"RUN_ID")
 run=verify_run(json_api(API+"/runs/"+str(run_id),transport),run_id)
 require(run.get("status")=="completed","RUN_NOT_COMPLETED")
 listing=json_api(API+"/runs/"+str(run_id)+"/artifacts?per_page=100",transport)
 rows=listing.get("artifacts")
 require(type(rows) is list and type(listing.get("total_count")) is int and
  len(rows)==listing["total_count"] and len(rows)<=100,"ARTIFACT_PAGE_INCOMPLETE")
 hits=[x for x in rows if type(x) is dict and x.get("name")==ARTIFACT]
 require(len(hits)==1 and type(hits[0].get("id")) is int and hits[0]["id"]>0
  and hits[0].get("expired") is False,"ARTIFACT_MATCH")
 art=hits[0]
 require(art.get("workflow_run",{}).get("id",run_id)==run_id,"ARTIFACT_RUN_FORK")
 raw=request(API+"/artifacts/"+str(art["id"])+"/zip",archive)
 report,raw_report=unzip_report(raw)
 finding=qualify_report(report)
 return {**HOLD,"classification":"HOSTED_HTTP_BOUNDARY_TRIAGED_HOLD",
   "source_run_id":run_id,"source_attempt":run["run_attempt"],
   "source_commit":SOURCE_SHA,"artifact_id":art["id"],
   "source_report_sha256":digest(raw_report),**finding,
   "limitations":["GITHUB_REPORT_NOT_INDEPENDENT_ROOT_CUSTODY",
                  "GITHUB_REPORT_NOT_TRUSTED_HISTORICAL_TIME"]}
def assess(run_id=None,transport=None,archive=None):
 try:
  if run_id is None:run_id=discover(transport)
  if run_id is None:return {**HOLD,"classification":"SOURCE_RUN_NOT_OBSERVED_HOLD"}
  return evaluate(run_id,transport,archive)
 except (ValueError,OSError,TypeError,KeyError,AttributeError,urllib.error.URLError) as e:
  return {**HOLD,"classification":"HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD",
          "reason":str(e)[:160]}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--run-id",type=int)
 p.add_argument("--output",type=Path,required=True)
 args=p.parse_args()
 result=assess(args.run_id)
 out=args.output
 require(not out.is_symlink(),"OUTPUT_SYMLINK")
 out.parent.mkdir(parents=True,exist_ok=True)
 raw=canonical(result)+b"\n"
 with out.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 require(out.read_bytes()==raw,"OUTPUT_READBACK")
 print(json.dumps({"classification":result["classification"],"report_sha256":digest(raw)},sort_keys=True))
 return 0 if result["classification"]=="HOSTED_HTTP_BOUNDARY_TRIAGED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
