#!/usr/bin/env python3
"""AETHER-411: acquire a real AETHER-409 GitHub Actions artifact and triage it.
No source run or artifact => UNKNOWN/HOLD, not simulated execution.
"""
import argparse,hashlib,io,json,os,sys,urllib.error,urllib.request,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"410"))
import triage_acquisition as triage

API="https://api.github.com/repos/DavidWise01/oasis/actions"
COMMIT="02900cf7121b47dd62005dc821be165f8bd0b51d"
WORKFLOW="aether409-acquire.yml"
PATH=".github/workflows/"+WORKFLOW
ARTIFACT="aether409-live-acquisition-hold"
HOLD=dict(operational_authority="HOLD",physical_act_allowed=False,
 physical_qualification_percent=0,independent_custody_verified=False,
 trusted_timestamp_verified=False,historical_finality_verified=False)
def need(ok,code):
 if not ok:raise ValueError(code)
def canon(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(obj):return hashlib.sha256(obj).hexdigest()
def request(url,transport=None,limit=1048576):
 need(type(url) is str and url.startswith(API+"/"),"ENDPOINT_DENIED")
 if transport is not None:raw=transport(url)
 else:
  headers={"Accept":"application/vnd.github+json","User-Agent":"AETHER-411-RS"}
  if os.environ.get("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  class NoCredentialRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,req,fp,code,msg,h,newurl):
    need(newurl.startswith("https://"),"NON_HTTPS_REDIRECT")
    nextreq=super().redirect_request(req,fp,code,msg,h,newurl)
    need(nextreq is not None,"REDIRECT_REFUSED")
    nextreq.remove_header("Authorization");nextreq.remove_unredirected_header("Authorization")
    return nextreq
  with urllib.request.build_opener(NoCredentialRedirect()).open(
    urllib.request.Request(url,headers=headers),timeout=20) as response:
   raw=response.read(limit+1)
 need(type(raw) is bytes and 0<len(raw)<=limit,"RESPONSE_SIZE")
 return raw
def api_json(url,transport=None):
 try:return json.loads(request(url,transport))
 except (UnicodeError,ValueError) as e:raise ValueError("API_JSON") from e
def valid_run(run):
 need(type(run) is dict and type(run.get("id")) is int and run["id"]>0,
      "RUN_ID")
 path=run.get("path")
 need(run.get("head_sha")==COMMIT and
      type(path) is str and (path==PATH or path.startswith(PATH+"@")) and
      run.get("event") in ("push","workflow_dispatch"),"RUN_PROVENANCE")
 need(type(run.get("run_attempt")) is int and run["run_attempt"]>0,"RUN_ATTEMPT")
 return run
def discover(transport=None):
 response=api_json(API+"/workflows/"+WORKFLOW+"/runs?head_sha="+COMMIT+"&per_page=100",transport)
 rows=response.get("workflow_runs")
 need(type(rows) is list and type(response.get("total_count")) is int and
      len(rows)==response["total_count"]<=100,"RUN_PAGINATION")
 candidates=[valid_run(r) for r in rows]
 if not candidates:return None
 candidates.sort(key=lambda r:(str(r.get("created_at","")),r["id"],r["run_attempt"]))
 return candidates[-1]["id"]
def archive_json(raw):
 need(type(raw) is bytes and 0<len(raw)<=1048576,"ZIP_BOUND")
 try:
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   members=z.infolist()
   need(len(members)==1,"ZIP_MEMBER_COUNT")
   entry=members[0]
   need(entry.filename in ("acquisition.json","aether409-results/acquisition.json"),
        "ZIP_FILENAME")
   need(not entry.is_dir() and entry.file_size<=65536 and
    ((entry.external_attr>>16)&0o170000)!=0o120000,"ZIP_UNSAFE_ENTRY")
   data=z.read(entry)
 except (OSError,RuntimeError,zipfile.BadZipFile) as e:raise ValueError("ZIP_CORRUPT") from e
 need(0<len(data)<=65536,"REPORT_BOUND")
 try:obj=json.loads(data)
 except (UnicodeError,ValueError) as e:raise ValueError("REPORT_JSON") from e
 need(type(obj) is dict,"REPORT_SCHEMA")
 return obj,data
def evaluate(run_id,transport=None,archive=None):
 need(type(run_id) is int and run_id>0,"RUN_ID")
 run=valid_run(api_json(API+"/runs/"+str(run_id),transport))
 need(run["id"]==run_id and run.get("status")=="completed","RUN_INCOMPLETE_OR_FORK")
 listing=api_json(API+"/runs/"+str(run_id)+"/artifacts?per_page=100",transport)
 artifacts=listing.get("artifacts")
 need(type(artifacts) is list and type(listing.get("total_count")) is int and
      len(artifacts)==listing["total_count"]<=100,"ARTIFACT_PAGINATION")
 matches=[a for a in artifacts if type(a) is dict and a.get("name")==ARTIFACT]
 need(len(matches)==1 and type(matches[0].get("id")) is int and
      matches[0].get("expired") is False,"ARTIFACT_MATCH")
 item=matches[0]
 need(item.get("workflow_run",{}).get("id",run_id)==run_id,"ARTIFACT_RUN_FORK")
 url=API+"/artifacts/"+str(item["id"])+"/zip"
 raw=request(url,archive,1048576)
 receipt,bytes_=archive_json(raw)
 triaged=triage.assess(receipt)
 need(triaged.get("classification")!="TRIAGE_QUARANTINE_HOLD","SOURCE_RECEIPT_QUARANTINED")
 need(receipt.get("evidence_origin")!="INJECTED_TEST" and
      receipt.get("classification")!="SIMULATED_THREE_WAY_CORRELATION_HOLD",
      "SIMULATED_SOURCE_REJECTED")
 return {**HOLD,"classification":"HOSTED_RECEIPT_TRIAGED_HOLD",
         "run_id":run_id,"run_attempt":run["run_attempt"],
         "source_commit":COMMIT,"artifact_id":item["id"],
         "artifact_report_sha256":sha(bytes_),
         "source_classification":receipt["classification"],
         "triage_classification":triaged["classification"],
         "remediation_domain":triaged.get("remediation_domain"),
         "next_action":triaged.get("next_action"),
         "limitations":["GITHUB_ARTIFACT_IS_NOT_INDEPENDENT_CUSTODY",
                        "HOSTED_RECEIPT_NOT_SAME_AS_DIRECT_JOB_REPLAY"]}
def assess(run_id=None,transport=None,archive=None):
 try:
  if run_id is None:run_id=discover(transport)
  if run_id is None:return {**HOLD,"classification":"RUN_NOT_OBSERVED_HOLD"}
  return evaluate(run_id,transport,archive)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as error:
  return {**HOLD,"classification":"AETHER411_EVIDENCE_QUARANTINE_HOLD",
          "reason":str(error)[:160]}
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--run-id",type=int)
 parser.add_argument("--output",type=Path,required=True)
 args=parser.parse_args()
 outcome=assess(args.run_id)
 p=args.output;need(not p.is_symlink(),"OUTPUT_SYMLINK")
 p.parent.mkdir(parents=True,exist_ok=True)
 raw=canon(outcome)+b"\n"
 with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 need(p.read_bytes()==raw,"OUTPUT_READBACK")
 print(json.dumps({"classification":outcome["classification"],"sha256":sha(raw)},sort_keys=True))
 return 0 if outcome["classification"]=="HOSTED_RECEIPT_TRIAGED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
