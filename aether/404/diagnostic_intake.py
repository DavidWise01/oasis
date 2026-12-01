#!/usr/bin/env python3
"""AETHER-404-RS: inspect AETHER-403 diagnostic artifacts, independently of a claim.
No source run: UNKNOWN. A diagnostic can classify failure, not authorize action.
"""
import argparse, hashlib, io, json, os, re, urllib.request, urllib.error, zipfile
from pathlib import Path

API="https://api.github.com/repos/DavidWise01/oasis"
SOURCE_COMMIT="5ec7d7802eb7c84cc95d0e2a537ae28e7d9dc810"
SOURCE_WORKFLOW=".github/workflows/aether403-self-diagnostic.yml"
ARTIFACT="aether403-frozen-diagnostic-hold"
CHECKS=("tuf_published_chain","rekor_signed_checkpoint","tuf_adversarial_suite",
        "rekor_adversarial_suite","unified_adversarial_suite","unified_real_evidence")
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False}
FAILURE_CLASSES={"tuf_published_chain":"TUF_CHAIN_INVESTIGATION_HOLD",
 "rekor_signed_checkpoint":"REKOR_SIGNATURE_INVESTIGATION_HOLD",
 "tuf_adversarial_suite":"TUF_REGRESSION_INVESTIGATION_HOLD",
 "rekor_adversarial_suite":"REKOR_REGRESSION_INVESTIGATION_HOLD",
 "unified_adversarial_suite":"INTEGRATION_REGRESSION_INVESTIGATION_HOLD",
 "unified_real_evidence":"UNIFIED_DATA_INVESTIGATION_HOLD"}
def require(value,reason):
 if not value:raise ValueError(reason)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def validate(report,source_run_id,source_sha):
 require(type(report) is dict and report.get("schema")=="AETHER-403/diagnostic-v1","DIAGNOSTIC_SCHEMA")
 require(report.get("operational_authority")=="HOLD" and
   all(report.get(k) is False for k in ("physical_act_allowed","independent_custody_verified",
     "trusted_timestamp_verified","historical_finality_verified")),"AUTHORITY_FORGED")
 claim=report.get("runner_claim")
 require(type(claim) is dict and claim.get("workflow")=="aether403-self-diagnostic.yml" and
         claim.get("run_id")==str(source_run_id) and claim.get("commit")==source_sha,"RUNNER_CLAIM_FORK")
 checks=report.get("checks")
 require(type(checks) is list and len(checks)==len(CHECKS),"CHECK_COUNT")
 seen=[]
 for i,item in enumerate(checks):
  require(type(item) is dict and item.get("check")==CHECKS[i],"CHECK_ORDER")
  require(item.get("outcome") in ("PASS","FAIL_OR_UNKNOWN"),"CHECK_OUTCOME")
  code=item.get("exit_code")
  require(code is None or type(code) is int,"EXIT_CODE_TYPE")
  require(type(item.get("timed_out")) is bool and
    type(item.get("excerpt")) is str and len(item["excerpt"])<=4096,"CHECK_BOUND")
  expected="PASS" if code==0 and item["timed_out"] is False else "FAIL_OR_UNKNOWN"
  require(item["outcome"]==expected,"OUTCOME_CONTRADICTION")
  dg=item.get("output_sha256_truncated")
  require(dg is None or (type(dg) is str and re.fullmatch("[0-9a-f]{64}",dg)),
          "DIGEST_FORMAT")
  seen.append(item["outcome"])
 first=next((CHECKS[i] for i,v in enumerate(seen) if v!="PASS"),None)
 require(report.get("first_nonpassing_check")==first,"FIRST_FAILURE_FORK")
 require(report.get("classification")==("FROZEN_CHECKS_EXECUTED_HOLD" if first is None else
    "FROZEN_CHECK_FAILURE_OR_UNKNOWN_HOLD"),"CLASSIFICATION_FORK")
 return {**HOLD,"classification":"ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD" if first is None
   else FAILURE_CLASSES[first],"first_nonpassing_check":first,
   "passed_checks":seen.count("PASS"),"failed_or_unknown_checks":seen.count("FAIL_OR_UNKNOWN"),
   "source_run_id":source_run_id,"source_commit":source_sha,
   "source_diagnostic_report_sha256":sha(canonical(report)),
   "log_digest_scope":"TRUNCATED_STDOUT_STDERR_NOT_FULL_HOSTED_LOG",
   "next_action":"CHECK_ORIGINAL_JOB_LOGS_BEFORE_PATCH" if first else "CHECK_HOSTED_JOB_BEFORE_CLAIMING_PASS",
   "limitations":["SOURCE_REPORT_IS_GITHUB_CONTROLLED",
                  "TEST_RESULTS_ARE_REPORT_CLAIMS_NOT_INDEPENDENT_REEXECUTION"]}
def get(url,transport=None,limit=1048576):
 require(type(url) is str and url.startswith(API+"/actions/"),"URL_DENIED")
 if transport is not None:raw=transport(url)
 else:
  headers={"Accept":"application/vnd.github+json",
           "User-Agent":"AETHER-404-RS/1","X-GitHub-Api-Version":"2022-11-28"}
  if os.getenv("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15) as resp:
   require(resp.status==200,"HTTP_STATUS")
   raw=resp.read(limit+1)
 require(type(raw) is bytes and 0<len(raw)<=limit,"RESPONSE_BOUND")
 return raw
def read_json(url,transport=None):
 try:return json.loads(get(url,transport))
 except (UnicodeError,ValueError) as e:raise ValueError("JSON_INVALID") from e
def zip_report(raw):
 require(type(raw) is bytes and 0<len(raw)<=1048576,"ARCHIVE_BOUND")
 try:
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   names=z.namelist()
   require(len(names)==1 and names[0] in ("diagnostic.json","aether403-results/diagnostic.json"),
           "ARCHIVE_MEMBER")
   item=z.infolist()[0]
   require(not item.is_dir() and item.file_size<=131072,"ARCHIVE_RECORD_SIZE")
   require(((item.external_attr>>16)&0o170000)!=0o120000,"ARCHIVE_SYMLINK")
   data=z.read(item)
 except (zipfile.BadZipFile,OSError,RuntimeError) as e:raise ValueError("ZIP_INVALID") from e
 try:return json.loads(data)
 except (UnicodeError,ValueError) as e:raise ValueError("DIAGNOSTIC_JSON") from e
def inspect_run(run_id,transport=None,download=None):
 require(type(run_id) is int and run_id>0,"RUN_ID")
 run=read_json(f"{API}/actions/runs/{run_id}",transport)
 path=run.get("path")
 require(run.get("id")==run_id and run.get("head_sha")==SOURCE_COMMIT and
  type(path) is str and (path==SOURCE_WORKFLOW or path.startswith(SOURCE_WORKFLOW+"@")) and
  run.get("event") in ("push","workflow_dispatch"),"SOURCE_RUN_FORK")
 require(run.get("status")=="completed","SOURCE_RUN_NOT_COMPLETED")
 listing=read_json(f"{API}/actions/runs/{run_id}/artifacts?per_page=100",transport)
 artifacts=listing.get("artifacts")
 require(type(artifacts) is list and type(listing.get("total_count")) is int and
  len(artifacts)==listing["total_count"] and len(artifacts)<=100,"ARTIFACT_PAGE_INCOMPLETE")
 hits=[item for item in artifacts if type(item) is dict and item.get("name")==ARTIFACT]
 require(len(hits)==1 and type(hits[0].get("id")) is int and hits[0].get("expired") is False,
         "ARTIFACT_UNAVAILABLE")
 item=hits[0]
 require(item.get("workflow_run",{}).get("id",run_id)==run_id,"ARTIFACT_RUN_FORK")
 url=f"{API}/actions/artifacts/{item['id']}/zip"
 if download is not None:raw=download(url)
 else:
  # No token is carried from the GitHub API to its redirected archive host.
  class StripAuth(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,request,fp,code,msg,headers,newurl):
    require(newurl.startswith("https://"),"UNSAFE_REDIRECT")
    redirected=super().redirect_request(request,fp,code,msg,headers,newurl)
    require(redirected is not None,"REDIRECT_REFUSED")
    redirected.remove_header("Authorization")
    redirected.remove_unredirected_header("Authorization")
    return redirected
  headers={"User-Agent":"AETHER-404-RS/1"}
  if os.getenv("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  with urllib.request.build_opener(StripAuth()).open(
    urllib.request.Request(url,headers=headers),timeout=15) as response:raw=response.read(1048577)
 report=zip_report(raw)
 return {**validate(report,run_id,SOURCE_COMMIT),"artifact_id":item["id"],
         "source_run_conclusion":run.get("conclusion")}
def assess(run_id=None,transport=None,download=None):
 if run_id is None:return {**HOLD,"classification":"RUN_NOT_OBSERVED_HOLD"}
 try:return inspect_run(run_id,transport,download)
 except (OSError,ValueError,TypeError,KeyError,AttributeError,urllib.error.URLError) as e:
  return {**HOLD,"classification":"DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD","reason":str(e)[:160]}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--source-run-id",type=int)
 p.add_argument("--out",type=Path,required=True)
 args=p.parse_args()
 result=assess(args.source_run_id)
 args.out.parent.mkdir(parents=True,exist_ok=True)
 with args.out.open("xb") as f:f.write(canonical(result)+b"\n")
 print(json.dumps(result,sort_keys=True))
 return 0 if result["classification"] in (
  "ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD",*FAILURE_CLASSES.values()) else 1
if __name__=="__main__":raise SystemExit(main())
