#!/usr/bin/env python3
"""AETHER-412-RS: provenance-preserving GitHub Actions HTTP boundary diagnosis.
Never interpret an inaccessible API as evidence of no run or cryptographic failure.
"""
import argparse,hashlib,json,os,urllib.error,urllib.request
from pathlib import Path

API="https://api.github.com/repos/DavidWise01/oasis"
WORKFLOW="aether411-intake.yml"
PATH=".github/workflows/"+WORKFLOW
SOURCE_SHA="59d21e599ea033ac88ed0d55e48e05e1ba581a30"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False}
def require(value,why):
 if not value:raise ValueError(why)
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def digest(raw):return hashlib.sha256(raw).hexdigest()
class EndpointFailure(Exception):
 def __init__(self,kind,status=None):
  super().__init__(kind)
  self.kind=kind
  self.status=status
def get_json(url,loader=None):
 require(type(url) is str and url.startswith(API+"/actions/"),"ENDPOINT_NOT_ALLOWED")
 if loader is None:
  headers={"Accept":"application/vnd.github+json","User-Agent":"AETHER-412-RS",
           "X-GitHub-Api-Version":"2022-11-28"}
  if os.environ.get("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15) as response:
    if response.status!=200:raise EndpointFailure("HTTP_NON_200",response.status)
    raw=response.read(1048577)
  except urllib.error.HTTPError as error:
   raise EndpointFailure("HTTP_ERROR",error.code) from error
  except (urllib.error.URLError,TimeoutError,OSError) as error:
   raise EndpointFailure("NETWORK_ERROR") from error
 else:
  supplied=loader(url)
  if type(supplied) is tuple:
   status,raw=supplied
   require(type(status) is int,"HTTP_STATUS_TYPE")
   if status!=200:raise EndpointFailure("HTTP_ERROR",status)
  else:raw=supplied
 require(type(raw) is bytes and 0<len(raw)<=1048576,"RESPONSE_BOUND")
 try:obj=json.loads(raw)
 except (ValueError,UnicodeError) as error:
  raise ValueError("API_JSON_INVALID") from error
 require(type(obj) is dict,"API_JSON_OBJECT")
 return obj
def stage_exception(stage,ex):
 if isinstance(ex,EndpointFailure):
  code=ex.status
  if code in (401,403):classification="API_PERMISSION_OR_POLICY_BLOCK_HOLD"
  elif code==404:classification="WORKFLOW_NOT_VISIBLE_OR_NOT_REGISTERED_HOLD"
  elif code==429 or code is not None and code>=500:
   classification="GITHUB_API_RATE_LIMIT_OR_SERVER_HOLD"
  else:classification="API_TRANSPORT_UNKNOWN_HOLD"
  return {**HOLD,"classification":classification,"stage":stage,
          "http_status":code,"transport_reason":ex.kind}
 return {**HOLD,"classification":"MALFORMED_REGISTRATION_EVIDENCE_HOLD",
         "stage":stage,"reason":str(ex)[:120]}
def inspect(loader=None):
 stage="workflow_registration"
 try:
  detail=get_json(API+"/actions/workflows/"+WORKFLOW,loader)
  require(detail.get("path")==PATH and type(detail.get("id")) is int
      and detail["id"]>0,"WORKFLOW_IDENTITY")
  state=detail.get("state")
  require(type(state) is str and 0<len(state)<=80,"WORKFLOW_STATE")
  base={**HOLD,"workflow_id":detail["id"],"workflow_state":state,
        "workflow_path":PATH,"target_commit":SOURCE_SHA}
  if state!="active":
   return {**base,"classification":"WORKFLOW_REGISTERED_INACTIVE_HOLD"}
  stage="run_enumeration"
  runs=get_json(API+"/actions/workflows/"+WORKFLOW+
       "/runs?head_sha="+SOURCE_SHA+"&per_page=100",loader)
  entries=runs.get("workflow_runs");total=runs.get("total_count")
  require(type(entries) is list and type(total) is int and
      0<=total<=100 and total==len(entries),"RUN_PAGE_NOT_EXHAUSTIVE")
  selected=[]
  for run in entries:
   require(type(run) is dict,"RUN_TYPE")
   rp=run.get("path")
   if run.get("head_sha")==SOURCE_SHA and type(rp) is str and (
     rp==PATH or rp.startswith(PATH+"@")) and
       run.get("event") in ("push","workflow_dispatch"):
    require(type(run.get("id")) is int and run["id"]>0
       and type(run.get("run_attempt")) is int and run["run_attempt"]>0,
       "RUN_IDENTITY")
    selected.append(run)
  if not selected:
   return {**base,"classification":"ACTIVE_WORKFLOW_NO_MATCHING_RUN_RETURNED_HOLD",
           "run_count":total,"source":"API_RETURNED_LIST_NOT_INDEPENDENT_WITNESS"}
  selected.sort(key=lambda r:(str(r.get("created_at","")),r["id"],r["run_attempt"]))
  target=selected[-1]
  return {**base,"classification":"MATCHING_HOSTED_RUN_DISCOVERED_HOLD",
     "run_id":target["id"],"run_attempt":target["run_attempt"],
     "run_status":target.get("status"),"run_conclusion":target.get("conclusion"),
     "run_count":total}
 except (ValueError,EndpointFailure,TypeError,KeyError,AttributeError) as err:
  return stage_exception(stage,err)
def save(path,data):
 require(data.get("operational_authority")=="HOLD"
     and data.get("physical_act_allowed") is False,"OUTPUT_AUTHORITY")
 path=Path(path);require(not path.is_symlink(),"OUTPUT_SYMLINK")
 path.parent.mkdir(parents=True,exist_ok=True)
 raw=canonical(data)+b"\n"
 with path.open("xb") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 require(path.read_bytes()==raw,"OUTPUT_READBACK")
 return digest(raw)
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--output",type=Path,required=True)
 args=ap.parse_args()
 result=inspect()
 checksum=save(args.output,result)
 print(json.dumps({"classification":result["classification"],
   "receipt_sha256":checksum,"authority":"HOLD"},sort_keys=True))
 return 0 if result["classification"]=="MATCHING_HOSTED_RUN_DISCOVERED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
