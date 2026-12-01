#!/usr/bin/env python3
"""AETHER-405-RS: full bounded GitHub job-log acquisition and diagnostic comparison.

Job log digest covers *all received bytes*, not just a truncated excerpt.
Does not claim independent root custody, timestamp authority, or execution if
GitHub Actions has not actually returned a matching job and log.
"""
import argparse, hashlib, json, os, re, urllib.error, urllib.parse, urllib.request
from pathlib import Path

API="https://api.github.com/repos/DavidWise01/oasis"
WORKFLOW=".github/workflows/aether403-self-diagnostic.yml"
WORKFLOW_NAME="aether403-self-diagnostic.yml"
COMMIT="5ec7d7802eb7c84cc95d0e2a537ae28e7d9dc810"
CHECKS=("tuf_published_chain","rekor_signed_checkpoint","tuf_adversarial_suite",
        "rekor_adversarial_suite","unified_adversarial_suite","unified_real_evidence")
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False,
      "independent_bootstrap_custody_verified":False}
MAXLOG=8*1024*1024
MAXJSON=1048576
def need(value,reason):
 if not value:raise ValueError(reason)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def allowed_path(path):
 return isinstance(path,str) and (path==WORKFLOW or path.startswith(WORKFLOW+"@"))
def get(url,transport=None,limit=MAXJSON,log=False):
 need(isinstance(url,str) and url.startswith(API+"/actions/"),"URL_NOT_ALLOWED")
 if transport is not None:body=transport(url)
 else:
  headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28",
           "User-Agent":"AETHER-405-RS"}
  if os.environ.get("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  class StripRedirectAuth(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,req,fp,code,msg,h,newurl):
    need(newurl.startswith("https://"),"UNSAFE_REDIRECT")
    redirected=super().redirect_request(req,fp,code,msg,h,newurl)
    need(redirected is not None,"REDIRECT_DENIED")
    redirected.remove_header("Authorization")
    redirected.remove_unredirected_header("Authorization")
    return redirected
  opener=urllib.request.build_opener(StripRedirectAuth())
  with opener.open(urllib.request.Request(url,headers=headers),timeout=20) as response:
   need(response.status==200,"HTTP_STATUS")
   body=response.read(limit+1)
 need(type(body) is bytes and 0<len(body)<=limit,"RESPONSE_SIZE_BOUND")
 return body
def get_json(url,transport=None):
 try:return json.loads(get(url,transport))
 except (UnicodeError,ValueError) as exc:raise ValueError("INVALID_API_JSON") from exc
def find_run(transport=None):
 url=(API+"/actions/workflows/"+WORKFLOW_NAME+"/runs?head_sha="+COMMIT+
      "&per_page=100")
 response=get_json(url,transport)
 runs=response.get("workflow_runs")
 need(type(runs) is list and type(response.get("total_count")) is int and
      response["total_count"]==len(runs) and len(runs)<=100,"RUN_PAGE_INCOMPLETE")
 matches=[run for run in runs if type(run) is dict and type(run.get("id")) is int
          and run.get("head_sha")==COMMIT and allowed_path(run.get("path"))
          and run.get("event") in ("push","workflow_dispatch")]
 if not matches:return None
 matches.sort(key=lambda r:(r.get("created_at",""),r["id"],r.get("run_attempt",0)))
 return matches[-1]["id"]
def inspect(run_id,transport=None,claimed=None):
 need(type(run_id) is int and run_id>0,"RUN_ID")
 run=get_json(API+"/actions/runs/"+str(run_id),transport)
 need(type(run) is dict and run.get("id")==run_id and run.get("head_sha")==COMMIT and
      allowed_path(run.get("path")) and run.get("event") in ("push","workflow_dispatch"),
      "RUN_PROVENANCE")
 attempt=run.get("run_attempt")
 need(type(attempt) is int and attempt>=1,"RUN_ATTEMPT")
 if run.get("status")!="completed":
  return {**HOLD,"classification":"RUN_INCOMPLETE_HOLD","run_id":run_id}
 jobs_response=get_json(API+"/actions/runs/"+str(run_id)+"/attempts/"+str(attempt)+"/jobs?per_page=100",transport)
 jobs=jobs_response.get("jobs")
 need(type(jobs) is list and type(jobs_response.get("total_count")) is int and
      0<len(jobs)==jobs_response["total_count"]<=100,"JOBS_PAGE_INCOMPLETE")
 candidates=[]
 for job in jobs:
  need(type(job) is dict and type(job.get("id")) is int and job.get("run_id")==run_id
       and job.get("run_attempt",attempt)==attempt and type(job.get("steps")) is list,
       "JOB_PROVENANCE")
  if any(step.get("name")=="Execute six frozen checks and write bounded diagnostic"
         for step in job["steps"] if type(step) is dict):
   candidates.append(job)
 need(len(candidates)==1,"DIAGNOSTIC_JOB_NOT_UNIQUE")
 job=candidates[0]
 step=next(step for step in job["steps"] if step.get("name")==
           "Execute six frozen checks and write bounded diagnostic")
 if step.get("status")!="completed":
  return {**HOLD,"classification":"DIAGNOSTIC_STEP_INCOMPLETE_HOLD","run_id":run_id,
          "job_id":job["id"]}
 raw=get(API+"/actions/jobs/"+str(job["id"])+"/logs",transport,MAXLOG,log=True)
 result={**HOLD,"classification":"COMPLETE_BOUNDED_HOSTED_LOG_OBSERVED_HOLD",
   "run_id":run_id,"attempt":attempt,"job_id":job["id"],
   "job_status":job.get("status"),"job_conclusion":job.get("conclusion"),
   "step_conclusion":step.get("conclusion"),"log_sha256":digest(raw),
   "log_bytes":len(raw),"log_scope":"ENTIRE_RECEIVED_JOB_LOG_WITHIN_8_MIB_BOUND",
   "source_run_commit":COMMIT,"source_run_url":run.get("html_url"),
   "limits":["FULL_LOG_BYTES_NOT_PUBLISHED_TO_AVOID_SECRET_EXPLOITATION",
      "GITHUB_REPORTED_EXECUTION_IS_NOT_INDEPENDENT_HISTORICAL_WITNESS"]}
 if claimed is not None:
  need(type(claimed) is dict and claimed.get("source_run_id")==run_id and
       claimed.get("source_commit")==COMMIT,"CLAIM_SOURCE_MISMATCH")
  category=claimed.get("classification")
  need(category in ("ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD",
       "TUF_CHAIN_INVESTIGATION_HOLD","REKOR_SIGNATURE_INVESTIGATION_HOLD",
       "TUF_REGRESSION_INVESTIGATION_HOLD","REKOR_REGRESSION_INVESTIGATION_HOLD",
       "INTEGRATION_REGRESSION_INVESTIGATION_HOLD","UNIFIED_DATA_INVESTIGATION_HOLD"),
       "CLAIM_CLASSIFICATION")
  if category=="ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD":
   need(step.get("conclusion")=="success" and run.get("conclusion")=="success",
        "CLAIM_CONFLICT_WITH_HOSTED_STEP")
  if category!="ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD":
   need(step.get("conclusion") in ("failure","timed_out","cancelled"),
        "FAILURE_CLAIM_CONFLICT_WITH_HOSTED_STEP")
  result["diagnostic_category_crosschecked"]=category
  result["classification"]="COMPLETE_LOG_AND_DIAGNOSTIC_STATUS_CROSSCHECKED_HOLD"
 return result
def assess(run_id=None,transport=None,claimed=None):
 try:
  if run_id is None:run_id=find_run(transport)
  if run_id is None:return {**HOLD,"classification":"RUN_NOT_OBSERVED_HOLD"}
  return inspect(run_id,transport,claimed)
 except (OSError,ValueError,TypeError,AttributeError,KeyError,urllib.error.URLError) as exc:
  return {**HOLD,"classification":"LOG_EVIDENCE_QUARANTINE_HOLD","reason":str(exc)[:140]}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--run-id",type=int)
 p.add_argument("--aether404-report",type=Path)
 p.add_argument("--output",type=Path,required=True)
 args=p.parse_args()
 claim=json.loads(args.aether404_report.read_bytes()) if args.aether404_report else None
 result=assess(args.run_id,claimed=claim)
 args.output.parent.mkdir(parents=True,exist_ok=True)
 with args.output.open("xb") as f:f.write(canonical(result)+b"\n")
 print(json.dumps(result,sort_keys=True))
 return 0 if result["classification"] in (
  "COMPLETE_BOUNDED_HOSTED_LOG_OBSERVED_HOLD",
  "COMPLETE_LOG_AND_DIAGNOSTIC_STATUS_CROSSCHECKED_HOLD") else 1
if __name__=="__main__":raise SystemExit(main())
