#!/usr/bin/env python3
"""AETHER-399: exact-commit GitHub Actions run and job evidence; fail closed.
No private repository mutation, no replayed PASS from absent statuses.
"""
import argparse,hashlib,json,os,re,urllib.error,urllib.parse,urllib.request
from pathlib import Path
API="https://api.github.com"
REPO="DavidWise01/oasis"
WORKFLOW="aether398-unified-qualification.yml"
EXPECTED_PATH=".github/workflows/"+WORKFLOW
EXPECTED_COMMIT="28adaca19493d5dfa189dd8be4869228a106bce9"
REQUIRED_STEPS=(
 "Execute published Sigstore TUF root rotation and metadata checks",
 "Execute Rekor signed checkpoint verification under observed public key",
 "Test TUF signature and checkpoint regressions",
 "Qualify unified evidence boundary",
 "Write non-authoritative unified report")
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False,
 "github_ci_execution_independently_attested":False}
def need(ok,why):
 if not ok:raise ValueError(why)
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(buf):return hashlib.sha256(buf).hexdigest()
def url_runs():
 return f"{API}/repos/{REPO}/actions/workflows/{WORKFLOW}/runs?head_sha={EXPECTED_COMMIT}&per_page=100"
def url_jobs(run_id,attempt):
 need(type(run_id) is int and run_id>0 and type(attempt) is int and attempt>0,"RUN_ID")
 return f"{API}/repos/{REPO}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100"
def request_json(url,transport=None):
 need(type(url) is str and url.startswith(API+"/repos/"+REPO+"/actions/"),"URL_NOT_ALLOWLISTED")
 if transport is None:
  token=os.getenv("GITHUB_TOKEN","")
  headers={"Accept":"application/vnd.github+json",
   "X-GitHub-Api-Version":"2022-11-28","User-Agent":"AETHER-399-CI-Evidence/1"}
  if token:headers["Authorization"]="Bearer "+token
  req=urllib.request.Request(url,headers=headers,method="GET")
  with urllib.request.urlopen(req,timeout=15) as resp:
   need(resp.status==200,"HTTP_STATUS")
   body=resp.read(1048577)
 else:body=transport(url)
 need(type(body) is bytes and 0<len(body)<=1048576,"RESPONSE_BOUND")
 try:return json.loads(body)
 except (UnicodeError,ValueError) as exc:raise ValueError("JSON_INVALID") from exc
def verify_job_data(data,run):
 need(type(data) is dict and type(data.get("total_count")) is int and
      type(data.get("jobs")) is list,"JOBS_SCHEMA")
 need(data["total_count"]<=100 and len(data["jobs"])==data["total_count"],"JOBS_PAGINATION_UNRESOLVED")
 jobs=data["jobs"]
 need(len(jobs)>0,"JOBS_EMPTY")
 good=False
 for job in jobs:
  need(type(job) is dict and type(job.get("steps")) is list,"JOB_STEP_SCHEMA")
  if job.get("run_id")!=run["id"] or job.get("run_attempt") not in (None,run["run_attempt"]):
   raise ValueError("JOB_RUN_ID_MISMATCH")
  names=[step.get("name") for step in job["steps"]]
  if all(name in names for name in REQUIRED_STEPS):
   need(len(set(names))==len(names),"DUPLICATE_STEPS")
   for name in REQUIRED_STEPS:
    matched=next(step for step in job["steps"] if step.get("name")==name)
    need(matched.get("status")=="completed" and matched.get("conclusion")=="success",
         "REQUIRED_STEP_NOT_SUCCESS_"+name)
   need(job.get("status")=="completed" and job.get("conclusion")=="success","JOB_NOT_SUCCESS")
   good=True
 need(good,"QUALIFICATION_JOB_NOT_FOUND")
 return {"jobs_seen":len(jobs),"qualification_steps_confirmed":len(REQUIRED_STEPS)}
def classify_runs(data):
 need(type(data) is dict and type(data.get("total_count")) is int and
      type(data.get("workflow_runs")) is list,"RUNS_SCHEMA")
 need(data["total_count"]<=100 and len(data["workflow_runs"])==data["total_count"],"RUNS_PAGINATION_UNRESOLVED")
 runs=data["workflow_runs"]
 for run in runs:
  need(type(run) is dict and run.get("head_sha")==EXPECTED_COMMIT and
       run.get("path")==EXPECTED_PATH,"RUN_IDENTITY_MISMATCH")
  need(run.get("event") in ("push","workflow_dispatch"),"RUN_EVENT")
  need(type(run.get("id")) is int and type(run.get("run_attempt")) is int
       and run["run_attempt"]>=1,"RUN_IDENTIFIERS")
 if not runs:return None
 # Run attempt is the authoritative newer retry for the same run ID.
 return sorted(runs,key=lambda r:(r.get("created_at",""),r["id"],r["run_attempt"]))[-1]
def query(transport=None):
 try:
  response=request_json(url_runs(),transport)
  run=classify_runs(response)
  if run is None:return {**HOLD,"classification":"NO_MATCHING_HOSTED_RUN_OBSERVED_HOLD",
    "commit_sha":EXPECTED_COMMIT,"run_count":0}
  info={"commit_sha":EXPECTED_COMMIT,"run_id":run["id"],
        "attempt":run["run_attempt"],"run_status":run.get("status"),
        "run_conclusion":run.get("conclusion"),"run_url":run.get("html_url")}
  if run.get("status")!="completed":
   return {**HOLD,**info,"classification":"HOSTED_RUN_INCOMPLETE_HOLD"}
  if run.get("conclusion")!="success":
   return {**HOLD,**info,"classification":"HOSTED_CI_FAILURE_HOLD"}
  jobs=request_json(url_jobs(run["id"],run["run_attempt"]),transport)
  check=verify_job_data(jobs,run)
  return {**HOLD,**info,**check,"classification":"HOSTED_AETHER398_STEPS_CONFIRMED_HOLD",
          "ci_steps_verified_by_github_api":True}
 except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as exc:
  return {**HOLD,"classification":"CI_EVIDENCE_QUARANTINE_HOLD",
          "reason":str(exc)[:160],"commit_sha":EXPECTED_COMMIT}
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--output",type=Path)
 args=ap.parse_args()
 result=query()
 raw=canonical(result)+b"\n"
 if args.output:
  args.output.parent.mkdir(parents=True,exist_ok=True)
  with args.output.open("xb") as fh:fh.write(raw)
 print(raw.decode().strip())
 # Even a valid hosted CI run does not automatically establish custody authority.
 return 0 if result["classification"]=="HOSTED_AETHER398_STEPS_CONFIRMED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
