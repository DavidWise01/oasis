#!/usr/bin/env python3
"""AETHER-414: verify an AETHER-413 receipt's claimed AETHER-411 upstream run
against fresh GitHub Actions run and artifact metadata. No self-certification.
"""
import argparse,hashlib,json,os,re,urllib.error,urllib.request
from pathlib import Path

API="https://api.github.com/repos/DavidWise01/oasis/actions"
UPSTREAM_COMMIT="59d21e599ea033ac88ed0d55e48e05e1ba581a30"
UPSTREAM_PATH=".github/workflows/aether411-intake.yml"
UPSTREAM_ARTIFACT="aether411-evidence-triage-hold"
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False}
MAX_INPUT=65536
def require(ok,reason):
 if not ok:raise ValueError(reason)
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):
 path=Path(path);require(not path.is_symlink(),"INPUT_SYMLINK")
 raw=path.read_bytes();require(0<len(raw)<=MAX_INPUT,"INPUT_SIZE")
 try:v=json.loads(raw)
 except (ValueError,UnicodeError) as e:raise ValueError("INPUT_JSON") from e
 require(type(v) is dict,"INPUT_SCHEMA")
 return v
def get_json(url,transport=None):
 require(type(url) is str and url.startswith(API+"/"),"URL_NOT_ALLOWED")
 if transport is not None:data=transport(url)
 else:
  headers={"Accept":"application/vnd.github+json",
   "X-GitHub-Api-Version":"2022-11-28","User-Agent":"AETHER-414-RS"}
  if os.getenv("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15) as resp:
   require(resp.status==200,"HTTP_STATUS")
   data=resp.read(1048577)
 require(type(data) is bytes and 0<len(data)<=1048576,"HTTP_BODY_BOUND")
 try:obj=json.loads(data)
 except (ValueError,UnicodeError) as e:raise ValueError("API_JSON") from e
 require(type(obj) is dict,"API_SCHEMA")
 return obj
def check_hold(value,label):
 require(type(value) is dict and value.get("operational_authority")=="HOLD" and
   all(value.get(k) is False for k in ("physical_act_allowed",
      "independent_custody_verified","trusted_timestamp_verified",
      "historical_finality_verified")),label+"_AUTHORITY")
def verify_boundary(boundary):
 check_hold(boundary,"BOUNDARY")
 category=boundary.get("classification")
 if category in ("SOURCE_RUN_NOT_OBSERVED_HOLD",
                 "HTTP_BOUNDARY_ARTIFACT_QUARANTINE_HOLD"):
  return None,{"classification":"UPSTREAM_NOT_ATTESTED_HOLD",
    "boundary_classification":category}
 require(category=="HOSTED_HTTP_BOUNDARY_TRIAGED_HOLD","BOUNDARY_CLASS")
 require(boundary.get("source_commit")=="ff329e1140d0ed5c954a8a35429e4ac2dcb1a803",
    "BOUNDARY_SOURCE_COMMIT")
 require(type(boundary.get("source_run_id")) is int and
    boundary["source_run_id"]>0,"BOUNDARY_SOURCE_RUN")
 upstream=boundary.get("reported_upstream_run_id")
 if boundary.get("remediation_domain")!="RUN_ACQUISITION":
  require(upstream is None,"UPSTREAM_ID_WITHOUT_DISCOVERY")
  return None,{"classification":"NON_RUN_REMEDIATION_HOLD",
    "remediation_domain":boundary.get("remediation_domain"),
    "next_action":boundary.get("next_action")}
 require(type(upstream) is int and upstream>0,"UPSTREAM_RUN_ID")
 require(boundary.get("source_classification")=="MATCHING_HOSTED_RUN_DISCOVERED_HOLD",
    "UPSTREAM_DISCOVERY_CLASS")
 return upstream,None
def inspect(boundary,transport=None):
 check_hold(boundary,"BOUNDARY")
 upstream,early=verify_boundary(boundary)
 if early:return {**HOLD,**early}
 run=get_json(API+"/runs/"+str(upstream),transport)
 path=run.get("path")
 require(run.get("id")==upstream and run.get("head_sha")==UPSTREAM_COMMIT
    and type(path) is str and (path==UPSTREAM_PATH or path.startswith(UPSTREAM_PATH+"@"))
    and run.get("event") in ("push","workflow_dispatch"),"UPSTREAM_RUN_IDENTITY")
 attempt=run.get("run_attempt")
 require(type(attempt) is int and attempt>0,"UPSTREAM_ATTEMPT")
 if run.get("status")!="completed":
  return {**HOLD,"classification":"UPSTREAM_RUN_INCOMPLETE_HOLD",
    "upstream_run_id":upstream,"upstream_attempt":attempt}
 listing=get_json(API+"/runs/"+str(upstream)+"/artifacts?per_page=100",transport)
 artifacts=listing.get("artifacts")
 require(type(artifacts) is list and type(listing.get("total_count")) is int
    and 0<=listing["total_count"]<=100
    and len(artifacts)==listing["total_count"],"ARTIFACT_LIST_INCOMPLETE")
 matches=[a for a in artifacts if type(a) is dict and a.get("name")==UPSTREAM_ARTIFACT]
 if not matches:
  return {**HOLD,"classification":"UPSTREAM_ARTIFACT_NOT_OBSERVED_HOLD",
    "upstream_run_id":upstream,"upstream_attempt":attempt}
 require(len(matches)==1,"UPSTREAM_ARTIFACT_DUPLICATE")
 item=matches[0]
 require(type(item.get("id")) is int and item["id"]>0
    and item.get("workflow_run",{}).get("id",upstream)==upstream,"ARTIFACT_ORIGIN")
 if item.get("expired") is True:
  return {**HOLD,"classification":"UPSTREAM_ARTIFACT_EXPIRED_HOLD",
    "upstream_run_id":upstream,"upstream_attempt":attempt,"artifact_id":item["id"]}
 require(item.get("expired") is False,"ARTIFACT_EXPIRY_UNKNOWN")
 return {**HOLD,"classification":"UPSTREAM_RUN_AND_ARTIFACT_LOCATED_HOLD",
  "upstream_run_id":upstream,"upstream_attempt":attempt,
  "upstream_commit":UPSTREAM_COMMIT,"upstream_workflow":UPSTREAM_PATH,
  "artifact_id":item["id"],"artifact_name":UPSTREAM_ARTIFACT,
  "run_conclusion":run.get("conclusion"),
  "limitations":["ARTIFACT_METADATA_IS_NOT_ARCHIVE_BYTE_VERIFICATION",
   "GITHUB_IS_SINGLE_CUSTODY_DOMAIN"]}
def assess(boundary,transport=None):
 try:return inspect(boundary,transport)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as e:
  return {**HOLD,"classification":"UPSTREAM_CUSTODY_QUARANTINE_HOLD",
    "reason":str(e)[:140]}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--boundary",type=Path)
 p.add_argument("--out",type=Path,required=True)
 args=p.parse_args()
 result=assess(load(args.boundary)) if args.boundary else {
  **HOLD,"classification":"BOUNDARY_RECEIPT_NOT_OBSERVED_HOLD"}
 args.out.parent.mkdir(parents=True,exist_ok=True)
 require(not args.out.is_symlink(),"OUTPUT_SYMLINK")
 raw=canonical(result)+b"\n"
 with args.out.open("xb") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 require(args.out.read_bytes()==raw,"OUTPUT_READBACK")
 print(json.dumps({"classification":result["classification"],"sha256":sha(raw)},sort_keys=True))
 return 0 if result["classification"]=="UPSTREAM_RUN_AND_ARTIFACT_LOCATED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
