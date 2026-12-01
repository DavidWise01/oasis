#!/usr/bin/env python3
"""AETHER-416-RS: re-read original AETHER-409 artifact bytes and reconcile
their SHA-256 against the nested value admitted by AETHER-415.

All observations are GitHub-controlled. No historical or physical authority.
"""
import argparse,hashlib,io,json,os,urllib.error,urllib.request,zipfile
from pathlib import Path

ROOT="https://api.github.com/repos/DavidWise01/oasis/actions"
COMMIT="02900cf7121b47dd62005dc821be165f8bd0b51d"
WORKFLOW=".github/workflows/aether409-acquire.yml"
ARTIFACT="aether409-live-acquisition-hold"
MAX_ZIP=1048576
MAX_JSON=65536
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False}
CLASSES={"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD",
         "AETHER409_LOG_NOT_QUALIFIED_HOLD",
         "AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD",
         "AETHER409_ACQUISITION_QUARANTINE_HOLD",
         "REAL_GITHUB_THREE_WAY_CORRELATION_HOLD"}
def need(value,code):
 if not value:raise ValueError(code)
def canonical(value):
 return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def hold(record,name):
 need(type(record) is dict and record.get("operational_authority")=="HOLD" and
      all(record.get(k) is False for k in ("physical_act_allowed",
       "independent_custody_verified","trusted_timestamp_verified",
       "historical_finality_verified")),name+"_HOLD")
def fetch(url,transport=None,limit=MAX_ZIP):
 need(type(url) is str and url.startswith(ROOT+"/"),"URL_DENIED")
 if transport is not None:raw=transport(url)
 else:
  headers={"Accept":"application/vnd.github+json","User-Agent":"AETHER-416-RS",
           "X-GitHub-Api-Version":"2022-11-28"}
  if os.environ.get("GITHUB_TOKEN"):headers["Authorization"]="Bearer "+os.environ["GITHUB_TOKEN"]
  class StripAuth(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,req,fp,status,msg,headers,new):
    need(new.startswith("https://"),"REDIRECT_NOT_HTTPS")
    moved=super().redirect_request(req,fp,status,msg,headers,new)
    need(moved is not None,"REDIRECT_DENIED")
    moved.remove_header("Authorization")
    moved.remove_unredirected_header("Authorization")
    return moved
  with urllib.request.build_opener(StripAuth()).open(
    urllib.request.Request(url,headers=headers),timeout=20) as response:
   need(response.status==200,"HTTP_STATUS")
   raw=response.read(limit+1)
 need(type(raw) is bytes and 0<len(raw)<=limit,"RESPONSE_SIZE")
 return raw
def get_json(url,transport=None):
 try:value=json.loads(fetch(url,transport))
 except (ValueError,UnicodeError) as e:raise ValueError("API_JSON") from e
 need(type(value) is dict,"API_OBJECT")
 return value
def unpack(raw):
 need(type(raw) is bytes and 0<len(raw)<=MAX_ZIP,"ZIP_BOUND")
 try:
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   members=z.infolist()
   need(len(members)==1,"ZIP_COUNT")
   info=members[0]
   need(info.filename in ("aether409-results/acquisition.json","acquisition.json"),
        "ZIP_MEMBER")
   need(not info.is_dir() and 0<info.file_size<=MAX_JSON and
        ((info.external_attr>>16)&0o170000)!=0o120000,"ZIP_ENTRY_UNSAFE")
   report_raw=z.read(info)
 except (zipfile.BadZipFile,RuntimeError,OSError) as e:
  raise ValueError("ZIP_CORRUPT") from e
 need(0<len(report_raw)<=MAX_JSON,"REPORT_BOUND")
 try:report=json.loads(report_raw)
 except (ValueError,UnicodeError) as e:raise ValueError("REPORT_JSON") from e
 need(type(report) is dict,"REPORT_OBJECT")
 return report,report_raw
def inspect(source,api_transport=None,archive_transport=None):
 hold(source,"AETHER415_SOURCE")
 if source.get("classification")!="UPSTREAM_ARCHIVE_BYTES_QUALIFIED_HOLD":
  return {**HOLD,"classification":"AETHER415_SOURCE_NOT_ADMITTED_HOLD",
          "source_classification":source.get("classification")}
 need(source.get("source_commit")=="59d21e599ea033ac88ed0d55e48e05e1ba581a30",
      "AETHER411_SOURCE_SHA")
 need(source.get("report_classification")=="HOSTED_RECEIPT_TRIAGED_HOLD",
      "NESTED_AETHER409_NOT_IDENTIFIED")
 runid=source.get("underlying_aether409_run_id")
 artid=source.get("underlying_aether409_artifact_id")
 expected=source.get("underlying_aether409_report_sha256")
 need(type(runid) is int and runid>0 and type(artid) is int and artid>0,
      "NESTED_IDENTITY")
 need(type(expected) is str and len(expected)==64 and
      all(c in "0123456789abcdef" for c in expected),"EXPECTED_HASH")
 run=get_json(ROOT+"/runs/"+str(runid),api_transport)
 path=run.get("path")
 need(run.get("id")==runid and run.get("head_sha")==COMMIT and
   type(path) is str and (path==WORKFLOW or path.startswith(WORKFLOW+"@")) and
   run.get("event") in ("push","workflow_dispatch") and
   type(run.get("run_attempt")) is int and run["run_attempt"]>0,
   "ORIGINAL_RUN_FORK")
 if run.get("status")!="completed":
  return {**HOLD,"classification":"ORIGINAL_RUN_INCOMPLETE_HOLD",
          "original_run_id":runid}
 listing=get_json(ROOT+"/runs/"+str(runid)+"/artifacts?per_page=100",api_transport)
 rows=listing.get("artifacts")
 need(type(rows) is list and type(listing.get("total_count")) is int and
      len(rows)==listing["total_count"] and len(rows)<=100,"ARTIFACT_PAGE")
 matching=[a for a in rows if type(a) is dict and a.get("id")==artid]
 need(len(matching)==1 and matching[0].get("name")==ARTIFACT and
   matching[0].get("expired") is False and
   matching[0].get("workflow_run",{}).get("id",runid)==runid,
   "ORIGINAL_ARTIFACT_FORK")
 archive=fetch(ROOT+"/artifacts/"+str(artid)+"/zip",archive_transport,MAX_ZIP)
 report,raw=unpack(archive)
 need(sha(raw)==expected,"NESTED_REPORT_DIGEST_MISMATCH")
 hold(report,"ORIGINAL_REPORT")
 need(report.get("classification") in CLASSES,"ORIGINAL_CLASSIFICATION")
 need(report.get("evidence_origin")!="INJECTED_TEST","ORIGINAL_SIMULATED")
 if report.get("classification")=="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD":
  need(report.get("source_run_id") is not None and
       type(report["source_run_id"]) is int and report["source_run_id"]>0,
       "NESTED_SOURCE_ID")
 need(source.get("triage_classification") not in
   ("SIMULATED_EVIDENCE_NO_REMEDIATION_HOLD",),"NESTED_SIMULATED_TRIAGE")
 return {**HOLD,"classification":"ORIGINAL_AETHER409_BYTES_RECONCILED_HOLD",
  "original_run_id":runid,"original_run_attempt":run["run_attempt"],
  "original_artifact_id":artid,"original_archive_sha256":sha(archive),
  "original_report_sha256":sha(raw),"original_report_size":len(raw),
  "original_report_classification":report["classification"],
  "reported_triage_classification":source.get("triage_classification"),
  "limits":["SOURCE_DIGEST_REPORTED_BY_GITHUB_CONTROLLED_AETHER411",
            "ONLY_ONE_GITHUB_CUSTODY_DOMAIN","NO_TRUSTED_HISTORICAL_TIME"]}
def assess(source,api_transport=None,archive_transport=None):
 try:return inspect(source,api_transport,archive_transport)
 except (ValueError,TypeError,KeyError,AttributeError,OSError,urllib.error.URLError) as e:
  return {**HOLD,"classification":"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD",
          "reason":str(e)[:160]}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--aether415",type=Path)
 p.add_argument("--output",type=Path,required=True)
 a=p.parse_args()
 if a.aether415 is None:
  result={**HOLD,"classification":"AETHER415_RECEIPT_NOT_OBSERVED_HOLD"}
 else:
  try:
   need(not a.aether415.is_symlink(),"INPUT_SYMLINK")
   raw=a.aether415.read_bytes()
   need(0<len(raw)<=MAX_JSON,"INPUT_BOUND")
   result=assess(json.loads(raw))
  except (OSError,ValueError,UnicodeError) as e:
   result={**HOLD,"classification":"AETHER416_ORIGINAL_EVIDENCE_QUARANTINE_HOLD",
           "reason":str(e)[:160]}
 need(not a.output.is_symlink(),"OUTPUT_SYMLINK")
 a.output.parent.mkdir(parents=True,exist_ok=True)
 raw=canonical(result)+b"\n"
 with a.output.open("xb") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 need(a.output.read_bytes()==raw,"OUTPUT_READBACK")
 print(json.dumps({"classification":result["classification"],"sha256":sha(raw)},sort_keys=True))
 return 0 if result["classification"]=="ORIGINAL_AETHER409_BYTES_RECONCILED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
