#!/usr/bin/env python3
"""AETHER-400: read-only, exact-run GitHub Actions job-log reconciliation.
A missing run ID or unavailable evidence is UNKNOWN, never inferred PASS/FAIL.
"""
import argparse,hashlib,json,os,re,urllib.error,urllib.request
from pathlib import Path

REPO="DavidWise01/oasis"
API="https://api.github.com/repos/"+REPO
COMMIT="28adaca19493d5dfa189dd8be4869228a106bce9"
WORKFLOW=".github/workflows/aether398-unified-qualification.yml"
REQUIRED=("Execute published Sigstore TUF root rotation and metadata checks",
 "Execute Rekor signed checkpoint verification under observed public key",
 "Test TUF signature and checkpoint regressions",
 "Qualify unified evidence boundary",
 "Write non-authoritative unified report")
HOLD=dict(operational_authority="HOLD",physical_act_allowed=False,
 physical_qualification_percent=0,independent_custody_verified=False,
 trusted_timestamp_verified=False,historical_finality_verified=False)
MAXJSON=1048576
MAXLOG=524288

def require(ok,reason):
 if not ok:raise ValueError(reason)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def request(url,transport=None,limit=MAXJSON):
 require(type(url) is str and url.startswith(API+"/actions/"),"URL_NOT_ALLOWED")
 if transport is None:
  h={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28",
     "User-Agent":"AETHER-400-RS/1"}
  token=os.environ.get("GITHUB_TOKEN")
  if token:h["Authorization"]="Bearer "+token
  req=urllib.request.Request(url,headers=h)
  with urllib.request.urlopen(req,timeout=15) as r:
   require(r.status==200,"HTTP_STATUS")
   b=r.read(limit+1)
 else:b=transport(url)
 require(type(b) is bytes and 0<len(b)<=limit,"RESPONSE_BOUND")
 return b
def json_api(url,transport=None):
 try:return json.loads(request(url,transport))
 except (UnicodeError,ValueError) as e:raise ValueError("JSON_INVALID") from e
def url_run(run_id):return API+"/actions/runs/"+str(run_id)
def url_jobs(run_id,attempt):
 return API+"/actions/runs/"+str(run_id)+"/attempts/"+str(attempt)+"/jobs?per_page=100"
def url_log(job_id):return API+"/actions/jobs/"+str(job_id)+"/logs"
def sanitize(text):
 # Only expose short bounded lines. Logs can include personal info or secrets;
 # don't store full logs, nor unfiltered GitHub API response.
 lines=text.splitlines()
 output=[]
 for line in lines:
  if re.search(r"(password|token|secret|authorization|bearer|private.?key)",line,re.I):
   output.append("[redacted potentially sensitive line]")
  else:output.append(line[:240])
 return "\n".join(output[:12])[:2048]
def find_failed_steps(jobs):
 result=[]
 for job in jobs:
  for step in job.get("steps",[]):
   if type(step) is dict and step.get("conclusion") in ("failure","timed_out","cancelled"):
    result.append({"job_id":job["id"],"step":step.get("name"),
     "conclusion":step["conclusion"],"step_number":step.get("number")})
 return result
def diagnose(run_id,transport=None,fetch_logs=True):
 require(type(run_id) is int and run_id>0,"RUN_ID")
 run=json_api(url_run(run_id),transport)
 require(type(run) is dict and run.get("id")==run_id,"RUN_IDENTITY")
 require(run.get("head_sha")==COMMIT,"COMMIT_MISMATCH")
 path=run.get("path")
 require(type(path) is str and (path==WORKFLOW or path.startswith(WORKFLOW+"@")),
         "WORKFLOW_PATH_MISMATCH")
 require(run.get("event") in ("push","workflow_dispatch"),"EVENT_MISMATCH")
 attempt=run.get("run_attempt")
 require(type(attempt) is int and attempt>0,"ATTEMPT_INVALID")
 result={**HOLD,"run_id":run_id,"attempt":attempt,
  "run_status":run.get("status"),"run_conclusion":run.get("conclusion"),
  "run_html_url":run.get("html_url"),"commit_sha":COMMIT}
 if run.get("status")!="completed":
  return {**result,"classification":"HOSTED_RUN_INCOMPLETE_HOLD"}
 jobs_json=json_api(url_jobs(run_id,attempt),transport)
 jobs=jobs_json.get("jobs")
 total=jobs_json.get("total_count")
 require(type(jobs) is list and type(total) is int and 0<total<=100 and len(jobs)==total,
         "JOBS_PAGINATION_OR_EMPTY")
 for job in jobs:
  require(type(job) is dict and type(job.get("id")) is int and job.get("run_id")==run_id
       and job.get("run_attempt",attempt)==attempt and type(job.get("steps")) is list,
       "JOB_IDENTITY")
 failed=find_failed_steps(jobs)
 if run.get("conclusion")!="success":
  output={**result,"classification":"HOSTED_RUN_FAILURE_EVIDENCE_HOLD",
    "failed_steps":failed[:20],"jobs_inspected":len(jobs)}
  if failed and fetch_logs:
   failed_job_id=failed[0]["job_id"]
   raw=request(url_log(failed_job_id),transport,MAXLOG)
   output["first_failure_job_id"]=failed_job_id
   output["first_failure_log_sha256"]=sha(raw)
   try:decoded=raw.decode("utf-8")
   except UnicodeError:decoded=""
   failure_lines=[line for line in decoded.splitlines()
     if re.search(r"(error|failed|traceback|exception|fatal)",line,re.I)]
   output["redacted_failure_excerpt"]=sanitize("\n".join(failure_lines[:12]))
  return output
 qualifying=[job for job in jobs
  if all(name in [s.get("name") for s in job["steps"] if type(s) is dict] for name in REQUIRED)]
 require(len(qualifying)==1,"QUALIFICATION_JOB_NOT_UNIQUE")
 job=qualifying[0]
 require(job.get("status")=="completed" and job.get("conclusion")=="success","JOB_NOT_SUCCESS")
 for name in REQUIRED:
  step=next(step for step in job["steps"] if step.get("name")==name)
  require(step.get("status")=="completed" and step.get("conclusion")=="success",
          "REQUIRED_STEP_FAILED")
 return {**result,"classification":"HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD",
   "required_steps_successful":len(REQUIRED),"jobs_inspected":len(jobs)}
def discover(transport=None):
 """Enumerate push and dispatch runs by workflow, not PR-only commit wrappers."""
 url=API+"/actions/workflows/aether398-unified-qualification.yml/runs?head_sha="+COMMIT+"&per_page=100"
 data=json_api(url,transport)
 runs=data.get("workflow_runs");total=data.get("total_count")
 require(type(runs) is list and type(total) is int and 0<=total<=100 and len(runs)==total,
         "RUNS_PAGINATION_UNRESOLVED")
 matching=[]
 for item in runs:
  require(type(item) is dict and type(item.get("id")) is int,"RUN_DISCOVERY_SCHEMA")
  path=item.get("path","")
  if item.get("head_sha")==COMMIT and type(path) is str and (
      path==WORKFLOW or path.startswith(WORKFLOW+"@")) and item.get("event") in ("push","workflow_dispatch"):
   matching.append(item)
 if not matching:return None
 matching.sort(key=lambda x:(x.get("created_at",""),x["id"],x.get("run_attempt",0)))
 return matching[-1]["id"]

def assess(run_id,transport=None,fetch_logs=True):
 if run_id is None:return {**HOLD,"classification":"RUN_ID_UNKNOWN_HOLD"}
 try:return diagnose(run_id,transport,fetch_logs)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as exc:
  return {**HOLD,"classification":"RUN_EVIDENCE_QUARANTINE_HOLD",
   "reason":str(exc)[:140],"run_id":run_id}
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--run-id",type=int)
 parser.add_argument("--output",type=Path)
 parser.add_argument("--no-logs",action="store_true")
 args=parser.parse_args()
 if args.run_id is not None:
  result=assess(args.run_id,fetch_logs=not args.no_logs)
 else:
  try:
   discovered=discover()
   result=assess(discovered,fetch_logs=not args.no_logs)
  except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as exc:
   result={**HOLD,"classification":"RUN_DISCOVERY_QUARANTINE_HOLD",
           "reason":str(exc)[:140]}
 raw=canonical(result)+b"\n"
 if args.output:
  args.output.parent.mkdir(parents=True,exist_ok=True)
  with args.output.open("xb") as f:f.write(raw)
 print(raw.decode().strip())
 return 0 if result["classification"]=="HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
