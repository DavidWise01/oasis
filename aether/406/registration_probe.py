#!/usr/bin/env python3
"""AETHER-406: distinguish registered workflows, missing runs, and API failures."""
import argparse,hashlib,json,os,urllib.error,urllib.request
from pathlib import Path
REPOSITORY="DavidWise01/oasis"
BASE=f"https://api.github.com/repos/{REPOSITORY}/actions"
WORKFLOW="aether403-self-diagnostic.yml"
COMMIT="5ec7d7802eb7c84cc95d0e2a537ae28e7d9dc810"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
"physical_qualification_percent":0,"independent_custody_verified":False,
"trusted_timestamp_verified":False,"historical_finality_verified":False}
def required(v,msg):
 if not v:raise ValueError(msg)
def sha256(raw):return hashlib.sha256(raw).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def retrieve(url,transport=None):
 required(isinstance(url,str) and url.startswith(BASE+"/"),"API_URL_DENIED")
 if transport is not None:data=transport(url)
 else:
  headers={"Accept":"application/vnd.github+json","User-Agent":"AETHER-406-RS",
           "X-GitHub-Api-Version":"2022-11-28"}
  if os.environ.get("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15) as res:
   required(res.status==200,"API_HTTP_STATUS");data=res.read(1048577)
 required(type(data) is bytes and 0<len(data)<=1048576,"API_SIZE_BOUND")
 try:return json.loads(data)
 except (ValueError,UnicodeError) as e:raise ValueError("API_JSON_INVALID") from e
def inspect(transport=None):
 detail=retrieve(BASE+"/workflows/"+WORKFLOW,transport)
 required(type(detail) is dict and detail.get("path")==".github/workflows/"+WORKFLOW,
          "WORKFLOW_IDENTITY_MISMATCH")
 required(type(detail.get("id")) is int and detail["id"]>0,"WORKFLOW_ID_INVALID")
 state=detail.get("state")
 required(state in ("active","disabled_manually","disabled_inactivity","deleted",
                    "disabled_fork","disabled"),"WORKFLOW_STATE_UNKNOWN")
 report={**HOLD,"workflow_id":detail["id"],"workflow_state":state,
         "source_commit":COMMIT,"workflow_path":detail["path"]}
 if state!="active":return {**report,"classification":"WORKFLOW_NOT_ACTIVE_HOLD"}
 response=retrieve(BASE+"/workflows/"+WORKFLOW+"/runs?head_sha="+COMMIT+"&per_page=100",transport)
 runs=response.get("workflow_runs");total=response.get("total_count")
 required(type(runs) is list and type(total) is int and 0<=total<=100 and len(runs)==total,
          "RUN_LIST_INCOMPLETE")
 expected=".github/workflows/"+WORKFLOW
 matches=[]
 for run in runs:
  required(type(run) is dict,"RUN_RECORD_INVALID")
  path=run.get("path")
  if run.get("head_sha")==COMMIT and type(path) is str and (path==expected or path.startswith(expected+"@")) and run.get("event") in ("push","workflow_dispatch"):
   required(type(run.get("id")) is int and run["id"]>0 and
    type(run.get("run_attempt")) is int and run["run_attempt"]>0,"MATCHING_RUN_FIELDS")
   matches.append(run)
 if not matches:return {**report,"classification":"REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD",
                        "runs_on_first_page":total}
 matches.sort(key=lambda r:(r.get("created_at",""),r["id"],r["run_attempt"]))
 r=matches[-1]
 return {**report,"classification":"WORKFLOW_RUN_IDENTIFIED_HOLD",
 "matched_run_id":r["id"],"matched_run_attempt":r["run_attempt"],
 "run_status":r.get("status"),"run_conclusion":r.get("conclusion"),
 "runs_on_first_page":total}
def assess(transport=None):
 try:return inspect(transport)
 except (OSError,urllib.error.URLError,ValueError,KeyError,TypeError,AttributeError) as e:
  return {**HOLD,"classification":"REGISTRATION_EVIDENCE_QUARANTINE_HOLD",
          "reason":str(e)[:160]}
def main():
 p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True)
 args=p.parse_args();result=assess()
 args.output.parent.mkdir(parents=True,exist_ok=True)
 with args.output.open("xb") as f:f.write(canonical(result)+b"\n")
 print(json.dumps(result,sort_keys=True))
 return 0 if result["classification"]=="WORKFLOW_RUN_IDENTIFIED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
