#!/usr/bin/env python3
"""AETHER-402: cross-examine hosted artifact claim against original GitHub run/jobs.
No self-reported artifact classification is independently authoritative.
"""
import argparse,hashlib,json,os,sys,urllib.error,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'401'))
import artifact_intake

API="https://api.github.com/repos/DavidWise01/oasis"
TARGET_SHA="28adaca19493d5dfa189dd8be4869228a106bce9"
TARGET_WORKFLOW=".github/workflows/aether398-unified-qualification.yml"
SOURCE_SHA="d6e3dea9cab689804c11532ec3158fb9f625ca70"
REQUIRED=(
 "Execute published Sigstore TUF root rotation and metadata checks",
 "Execute Rekor signed checkpoint verification under observed public key",
 "Test TUF signature and checkpoint regressions",
 "Qualify unified evidence boundary",
 "Write non-authoritative unified report")
HOLD=dict(operational_authority="HOLD",physical_act_allowed=False,
 physical_qualification_percent=0,independent_custody_verified=False,
 trusted_timestamp_verified=False,historical_finality_verified=False,
 independently_authenticated_bootstrap=False)

def require(ok,why):
 if not ok:raise ValueError(why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def load_json(url,transport=None):
 require(type(url) is str and url.startswith(API+"/actions/"),"API_URL_DENIED")
 if transport is None:
  headers={"Accept":"application/vnd.github+json","User-Agent":"AETHER-402-RS/1",
   "X-GitHub-Api-Version":"2022-11-28"}
  if os.environ.get("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15) as response:
   require(response.status==200,"HTTP_STATUS")
   raw=response.read(1048577)
 else:raw=transport(url)
 require(type(raw) is bytes and 0<len(raw)<=1048576,"API_BODY_BOUND")
 try:return json.loads(raw)
 except (ValueError,UnicodeError) as e:raise ValueError("API_JSON_INVALID") from e
def run_url(run_id):return API+"/actions/runs/"+str(run_id)
def jobs_url(run_id,attempt):return API+"/actions/runs/"+str(run_id)+"/attempts/"+str(attempt)+"/jobs?per_page=100"
def admissible_path(path):
 return type(path) is str and (path==TARGET_WORKFLOW or path.startswith(TARGET_WORKFLOW+"@"))
def normalize_intake(intake):
 require(type(intake) is dict,"INTAKE_SCHEMA")
 if intake.get("classification") in (
   "SOURCE_RUN_NOT_OBSERVED_HOLD","ARTIFACT_EVIDENCE_QUARANTINE_HOLD"):
  return None
 require(intake.get("classification") in (
   "HOSTED_SUCCESS_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD",
   "HOSTED_FAILURE_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD",
   "HOSTED_REPORT_INCONCLUSIVE_HOLD"),"INTAKE_CLASSIFICATION")
 for k in ("operational_authority","physical_act_allowed","independent_custody_verified",
           "trusted_timestamp_verified","historical_finality_verified"):
  require(k in intake,"INTAKE_FIELDS")
 require(intake["operational_authority"]=="HOLD" and
  all(intake[k] is False for k in ("physical_act_allowed","independent_custody_verified",
    "trusted_timestamp_verified","historical_finality_verified")),"INTAKE_AUTHORITY")
 require(intake.get("target_commit")==TARGET_SHA,"INTAKE_TARGET_COMMIT")
 require(type(intake.get("source_run_id")) is int and
  type(intake.get("source_attempt")) is int and
  type(intake.get("artifact_id")) is int and
  type(intake.get("report_sha256")) is str and
  len(intake["report_sha256"])==64,"INTAKE_ORIGIN")
 target=intake.get("target_run_id")
 if target is None:return None
 require(type(target) is int and target>0,"TARGET_RUN_ID")
 return target
def check(original_run,job_response,intake,run_id):
 require(type(original_run) is dict and original_run.get("id")==run_id,"ORIGINAL_RUN_ID")
 require(original_run.get("head_sha")==TARGET_SHA and
  admissible_path(original_run.get("path")) and
  original_run.get("event") in ("push","workflow_dispatch"),"ORIGINAL_PROVENANCE")
 attempt=original_run.get("run_attempt")
 require(type(attempt) is int and attempt>=1,"ORIGINAL_ATTEMPT")
 require(type(job_response) is dict and type(job_response.get("jobs")) is list
  and type(job_response.get("total_count")) is int and
  0<job_response["total_count"]<=100 and
  job_response["total_count"]==len(job_response["jobs"]),"JOBS_INCOMPLETE")
 jobs=job_response["jobs"]
 for job in jobs:
  require(type(job) is dict and type(job.get("id")) is int and
   job.get("run_id")==run_id and job.get("run_attempt",attempt)==attempt and
   type(job.get("steps")) is list,"JOB_PROVENANCE")
 matching=[]
 for job in jobs:
  steps=job["steps"]
  names=[s.get("name") for s in steps if type(s) is dict]
  if all(name in names for name in REQUIRED):
   require(len(names)==len(set(names)),"STEP_DUPLICATE")
   matching.append(job)
 require(len(matching)==1,"QUALIFICATION_JOB_AMBIGUOUS")
 job=matching[0]
 state={s["name"]:(s.get("status"),s.get("conclusion"))
        for s in job["steps"] if type(s) is dict and "name" in s}
 first_problem=next((name for name in REQUIRED if state[name]!=("completed","success")),None)
 live_success=(original_run.get("status")=="completed" and original_run.get("conclusion")=="success"
  and job.get("status")=="completed" and job.get("conclusion")=="success"
  and first_problem is None)
 claim=intake["classification"]
 if claim=="HOSTED_SUCCESS_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD":
  require(live_success,"SUCCESS_CLAIM_CONTRADICTS_ORIGINAL")
  label="HOSTED_SUCCESS_CROSSCHECKED_HOLD"
 elif claim=="HOSTED_FAILURE_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD":
  require(original_run.get("status")=="completed" and
    original_run.get("conclusion")!="success" and
    (first_problem is not None or job.get("conclusion")!="success"),
    "FAILURE_CLAIM_CONTRADICTS_ORIGINAL")
  reported=intake.get("failure_step_name")
  require(type(reported) is str and reported in names and
   state[reported][1] in ("failure","cancelled","timed_out"),"FAILED_STEP_CLAIM_CONTRADICTS_ORIGINAL")
  label="HOSTED_FAILURE_CROSSCHECKED_HOLD"
 else:
  label="HOSTED_INCONCLUSIVE_CROSSCHECKED_HOLD"
 return {**HOLD,"classification":label,"target_commit":TARGET_SHA,
  "run_id":run_id,"attempt":attempt,"job_id":job["id"],
  "github_run_conclusion":original_run.get("conclusion"),
  "first_nonpassing_required_step":first_problem,
  "required_steps_confirmed":len(REQUIRED) if live_success else 0,
  "source_artifact_report_sha256":intake["report_sha256"],
  "source_artifact_id":intake["artifact_id"],
  "notes":["HOSTED_API_AND_ARTIFACT_ARE_BOTH_GITHUB_CONTROLLED",
    "NOT_AN_INDEPENDENT_TIMESTAMP_OR_HISTORICAL_ROOT_WITNESS"]}
def reconcile(intake,transport=None):
 try:
  run_id=normalize_intake(intake)
  if run_id is None:return {**HOLD,"classification":"RUN_NOT_OBSERVED_HOLD"}
  run=load_json(run_url(run_id),transport)
  attempt=run.get("run_attempt")
  require(type(attempt) is int and attempt>=1,"ATTEMPT_INVALID")
  jobs=load_json(jobs_url(run_id,attempt),transport)
  return check(run,jobs,intake,run_id)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as e:
  return {**HOLD,"classification":"CROSS_EXAMINATION_QUARANTINE_HOLD",
   "reason":str(e)[:180]}
def combined_query(source_run_id,artifact_fetch=None,transport=None):
 """Fetch actual AETHER-400 artifact, then independently query original run."""
 if source_run_id is None:
  return {**HOLD,"classification":"RUN_NOT_OBSERVED_HOLD"}
 try:
  intake=(artifact_fetch or artifact_intake.fetch)(source_run_id)
  return reconcile(intake,transport)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as e:
  return {**HOLD,"classification":"ARTIFACT_FETCH_QUARANTINE_HOLD",
          "reason":str(e)[:140]}

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--intake",type=Path)
 p.add_argument("--source-run-id",type=int)
 p.add_argument("--output",type=Path)
 args=p.parse_args()
 require(not (args.intake and args.source_run_id),"CONFLICTING_INPUTS")
 result=(reconcile(json.loads(args.intake.read_bytes())) if args.intake
  else combined_query(args.source_run_id))
 raw=canonical(result)+b"\n"
 if args.output:
  args.output.parent.mkdir(parents=True,exist_ok=True)
  with args.output.open("xb") as file:file.write(raw)
 print(raw.decode().strip())
 return 0 if result["classification"] in (
  "HOSTED_SUCCESS_CROSSCHECKED_HOLD","HOSTED_FAILURE_CROSSCHECKED_HOLD") else 1
if __name__=="__main__":raise SystemExit(main())
