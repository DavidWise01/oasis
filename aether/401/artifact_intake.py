#!/usr/bin/env python3
"""AETHER-401: strict GitHub-hosted AETHER-400 artifact intake.
A GitHub Actions report is execution evidence, NOT independent historical custody.
When no run ID or inaccessible artifact exists, the only verdict is UNKNOWN/HOLD.
"""
import argparse,hashlib,io,json,os,re,urllib.request,urllib.error,zipfile
from pathlib import Path

OWNER="DavidWise01"
REPO="oasis"
COMMIT_400="d6e3dea9cab689804c11532ec3158fb9f625ca70"
COMMIT_398="28adaca19493d5dfa189dd8be4869228a106bce9"
WORKFLOW_400=".github/workflows/aether400-job-reconciliation.yml"
ARTIFACT_NAME="aether400-job-reconciliation-hold"
MEMBER="job-report.json"
API=f"https://api.github.com/repos/{OWNER}/{REPO}"
HOLD=dict(operational_authority="HOLD",physical_act_allowed=False,
 physical_qualification_percent=0,independent_custody_verified=False,
 trusted_timestamp_verified=False,historical_finality_verified=False,
 external_root_authenticated=False,independent_github_run_witness=False)
def ensure(value,reason):
 if not value:raise ValueError(reason)
def digest(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def endpoint(url,loader=None,limit=1048576):
 ensure(isinstance(url,str) and url.startswith(API+"/actions/"),"ENDPOINT_NOT_ALLOWED")
 if loader is not None:raw=loader(url)
 else:
  h={"Accept":"application/vnd.github+json","User-Agent":"AETHER-401-RS",
     "X-GitHub-Api-Version":"2022-11-28"}
  if os.getenv("GITHUB_TOKEN"):h["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  with urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=20) as resp:
   ensure(resp.status==200,"HTTP_STATUS")
   raw=resp.read(limit+1)
 ensure(type(raw) is bytes and 0<len(raw)<=limit,"API_RESPONSE_BOUND")
 return raw
def json_endpoint(url,loader=None):
 try: return json.loads(endpoint(url,loader))
 except (UnicodeError,ValueError) as e:raise ValueError("API_JSON_INVALID") from e
def clean_workflow(path):
 return type(path) is str and (path==WORKFLOW_400 or path.startswith(WORKFLOW_400+"@"))
def validate_run(run,run_id):
 ensure(type(run) is dict and run.get("id")==run_id,"RUN_IDENTITY")
 ensure(run.get("head_sha")==COMMIT_400 and clean_workflow(run.get("path"))
        and run.get("event") in ("push","workflow_dispatch"),"RUN_PROVENANCE")
 ensure(type(run.get("run_attempt")) is int and run["run_attempt"]>=1,"RUN_ATTEMPT")
 return dict(id=run_id,attempt=run["run_attempt"],conclusion=run.get("conclusion"),
             status=run.get("status"),url=run.get("html_url"))
def extract_zip(data):
 ensure(type(data) is bytes and 0<len(data)<=1048576,"ZIP_BOUND")
 try:
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   entries=z.infolist()
   ensure(len(entries)==1,"ZIP_MEMBERS")
   entry=entries[0]
   ensure(not entry.is_dir() and Path(entry.filename).name==MEMBER and
          entry.filename in (MEMBER,"aether400-output/"+MEMBER),"ZIP_MEMBER_NAME")
   ensure(entry.file_size<=65536 and entry.compress_size<=1048576,"REPORT_SIZE")
   ensure((entry.external_attr>>16)&0o170000 not in (0o120000,),"ZIP_SYMLINK")
   raw=z.read(entry)
 except (zipfile.BadZipFile,RuntimeError,OSError) as e:raise ValueError("ZIP_INVALID") from e
 ensure(0<len(raw)<=65536,"REPORT_SIZE")
 try: obj=json.loads(raw)
 except (UnicodeError,ValueError) as e:raise ValueError("REPORT_JSON_INVALID") from e
 ensure(type(obj) is dict,"REPORT_SCHEMA")
 return obj,digest(raw)
def evaluate(report,run):
 ensure(type(report) is dict,"REPORT_SCHEMA")
 required={"classification","operational_authority","physical_act_allowed",
  "independent_custody_verified","trusted_timestamp_verified","historical_finality_verified"}
 ensure(required.issubset(report),"REPORT_REQUIRED_FIELDS")
 ensure(report["operational_authority"]=="HOLD" and report["physical_act_allowed"] is False and
        report["independent_custody_verified"] is False and report["trusted_timestamp_verified"] is False
        and report["historical_finality_verified"] is False,"REPORT_AUTHORITY_ESCALATION")
 claim=report["classification"]
 ensure(type(claim) is str,"REPORT_CLASSIFICATION")
 recognized={"RUN_ID_UNKNOWN_HOLD","HOSTED_RUN_INCOMPLETE_HOLD",
  "HOSTED_RUN_FAILURE_EVIDENCE_HOLD","HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD",
  "RUN_EVIDENCE_QUARANTINE_HOLD","RUN_DISCOVERY_QUARANTINE_HOLD"}
 ensure(claim in recognized,"REPORT_CLASSIFICATION")
 if claim in ("HOSTED_RUN_FAILURE_EVIDENCE_HOLD","HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD",
             "HOSTED_RUN_INCOMPLETE_HOLD"):
  ensure(type(report.get("run_id")) is int and report.get("commit_sha")==COMMIT_398,
         "TARGET_COMMIT_IDENTITY")
 if claim=="HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD":
  ensure(report.get("required_steps_successful")==5,"STEP_COUNT_MISMATCH")
 if claim=="HOSTED_RUN_FAILURE_EVIDENCE_HOLD":
  ensure(type(report.get("failed_steps")) is list and len(report["failed_steps"])>=1,
         "FAILURE_STEP_ABSENT")
  first=report["failed_steps"][0]
  ensure(type(first) is dict and type(first.get("step")) is str and
         type(first.get("job_id")) is int,"FAILURE_STEP_MALFORMED")
  classification="HOSTED_FAILURE_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD"
 elif claim=="HOSTED_REQUIRED_STEPS_CONFIRMED_HOLD":
  classification="HOSTED_SUCCESS_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD"
 else:classification="HOSTED_REPORT_INCONCLUSIVE_HOLD"
 return {**HOLD,"classification":classification,
  "source_report_classification":claim,"source_run_id":run["id"],
  "source_attempt":run["attempt"],"target_run_id":report.get("run_id"),
  "target_commit":COMMIT_398,"failure_step_name":report.get("failed_steps",[{}])[0].get("step")
    if claim=="HOSTED_RUN_FAILURE_EVIDENCE_HOLD" else None,
  "limits":["GITHUB_ARTIFACT_IS_NOT_EXTERNAL_HISTORICAL_CUSTODY",
            "A_REPORT_IS_NOT_CRYPTOGRAPHICALLY_INDEPENDENT_JOB_REPLAY"]}
def fetch(run_id,loader=None,artifact_loader=None):
 ensure(type(run_id) is int and run_id>0,"RUN_ID")
 run_data=json_endpoint(f"{API}/actions/runs/{run_id}",loader)
 run=validate_run(run_data,run_id)
 ensure(run["status"]=="completed","SOURCE_RUN_INCOMPLETE")
 # A failed source run can still upload an evidence artifact through if:always().
 artifact_list=json_endpoint(f"{API}/actions/runs/{run_id}/artifacts?per_page=100",loader)
 artifacts=artifact_list.get("artifacts")
 ensure(type(artifacts) is list and artifact_list.get("total_count")==len(artifacts)
        and len(artifacts)<=100,"ARTIFACT_PAGINATION")
 matches=[a for a in artifacts if type(a) is dict and a.get("name")==ARTIFACT_NAME]
 ensure(len(matches)==1 and type(matches[0].get("id")) is int,"ARTIFACT_MATCH")
 art=matches[0]
 ensure(art.get("expired") is False and art.get("workflow_run",{}).get("id",run_id)==run_id,
        "ARTIFACT_PROVENANCE")
 url=f"{API}/actions/artifacts/{art['id']}/zip"
 if artifact_loader is None:
  # GitHub returns a redirect to a short-lived archive URL. The API token is
  # deliberately never reused as Authorization to the archive host.
  h={"Accept":"application/vnd.github+json","User-Agent":"AETHER-401-RS"}
  if os.getenv("GITHUB_TOKEN"):h["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  class RemoveCredentialOnRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,request,fp,code,message,headers,newurl):
    ensure(newurl.startswith("https://"),"NON_HTTPS_ARTIFACT_REDIRECT")
    next_request=super().redirect_request(request,fp,code,message,headers,newurl)
    ensure(next_request is not None,"ARTIFACT_REDIRECT_REFUSED")
    next_request.remove_header("Authorization")
    next_request.remove_unredirected_header("Authorization")
    return next_request
  opener=urllib.request.build_opener(RemoveCredentialOnRedirect())
  with opener.open(urllib.request.Request(url,headers=h),timeout=20) as resp:
   payload=resp.read(1048577)
 else:payload=artifact_loader(url)
 report,report_hash=extract_zip(payload)
 result=evaluate(report,run)
 return {**result,"artifact_id":art["id"],"report_sha256":report_hash,
         "github_source_run_conclusion":run["conclusion"]}
def assess(run_id=None,loader=None,artifact_loader=None):
 if run_id is None:return {**HOLD,"classification":"SOURCE_RUN_NOT_OBSERVED_HOLD"}
 try:return fetch(run_id,loader,artifact_loader)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as e:
  return {**HOLD,"classification":"ARTIFACT_EVIDENCE_QUARANTINE_HOLD",
          "reason":str(e)[:140]}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--source-run-id",type=int)
 p.add_argument("--output",type=Path)
 args=p.parse_args()
 result=assess(args.source_run_id)
 raw=canon(result)+b"\n"
 if args.output:
  args.output.parent.mkdir(parents=True,exist_ok=True)
  with args.output.open("xb") as f:f.write(raw)
 print(raw.decode().strip())
 return 0 if result["classification"] in (
  "HOSTED_FAILURE_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD",
  "HOSTED_SUCCESS_REPORTED_NOT_INDEPENDENTLY_REPLAYED_HOLD") else 1
if __name__=="__main__":raise SystemExit(main())
