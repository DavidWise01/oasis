#!/usr/bin/env python3
"""AETHER-409: first single-process *live* acquisition and cross-correlation path.
All real GitHub API calls happen through read-only existing verifiers; synthetic
test injection is explicitly labeled. No invented evidence or trust promotion.
"""
import argparse,hashlib,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for phase in ("404","405","406","407","408"):
 sys.path.insert(0,str(ROOT/phase))
import registration_probe as registry
import full_job_log as full_log
import diagnostic_intake as intake
import recover_execution as recovery
import correlate_receipts as correlation

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False}
SUCCESS=("THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD",
         "THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD")
def need(v,msg):
 if not v:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def compact(record,fields):
 return {k:record[k] for k in fields if k in record}
def acquire(registry_check=None,log_check=None,diagnostic_check=None,*,fixture=False):
 registry_check=registry_check or registry.assess
 log_check=log_check or full_log.assess
 diagnostic_check=diagnostic_check or intake.assess
 trace={}
 try:
  reg=registry_check()
  need(type(reg) is dict and reg.get("operational_authority")=="HOLD"
       and reg.get("physical_act_allowed") is False,"REGISTRATION_AUTHORITY")
  trace["registration"]=compact(reg,("classification","workflow_state",
     "matched_run_id","matched_run_attempt","reason"))
  if reg.get("classification")!="WORKFLOW_RUN_IDENTIFIED_HOLD":
   interpreted=recovery.classify(reg)
   return {**HOLD,"classification":"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD",
    "reason":interpreted.get("classification"),"trace":trace,
    "evidence_origin":"INJECTED_TEST" if fixture else "GITHUB_API_UNCONFIRMED"}
  run_id=reg.get("matched_run_id")
  need(type(run_id) is int and run_id>0,"RUN_ID")
  log=log_check(run_id)
  need(type(log) is dict and log.get("operational_authority")=="HOLD" and
       log.get("physical_act_allowed") is False,"LOG_AUTHORITY")
  trace["log"]=compact(log,("classification","run_id","attempt","job_id","reason"))
  recovered=recovery.classify(reg,log)
  trace["recovery"]=compact(recovered,("classification","run_id",
                                      "run_attempt","job_id","reason"))
  if recovered["classification"]!="REGISTERED_RUN_AND_FULL_LOG_CROSSCHECKED_HOLD":
   return {**HOLD,"classification":"AETHER409_LOG_NOT_QUALIFIED_HOLD",
    "reason":recovered["classification"],"trace":trace,
    "evidence_origin":"INJECTED_TEST" if fixture else "GITHUB_API_UNCONFIRMED"}
  diag=diagnostic_check(run_id)
  need(type(diag) is dict and diag.get("operational_authority")=="HOLD"
       and diag.get("physical_act_allowed") is False,"DIAGNOSTIC_AUTHORITY")
  trace["diagnostic"]=compact(diag,("classification","source_run_id","source_commit",
                          "first_nonpassing_check","reason"))
  result=correlation.assess(recovered,log,diag)
  trace["correlation"]=compact(result,("classification","original_run_id",
     "diagnostic_category","first_nonpassing_check","reason"))
  if result["classification"] not in SUCCESS:
   return {**HOLD,"classification":"AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD",
    "reason":result["classification"],"trace":trace,
    "evidence_origin":"INJECTED_TEST" if fixture else "GITHUB_API_UNCONFIRMED"}
  return {**HOLD,"classification":("SIMULATED_THREE_WAY_CORRELATION_HOLD" if fixture
       else "REAL_GITHUB_THREE_WAY_CORRELATION_HOLD"),
   "source_run_id":run_id,"source_commit":full_log.COMMIT,
   "original_correlation":result["classification"],
   "log_sha256":result["full_job_log_sha256"],
   "first_nonpassing_check":result.get("first_nonpassing_check"),
   "evidence_origin":"INJECTED_TEST" if fixture else "GITHUB_API",
   "trace":trace,
   "limitations":["GITHUB_RECORDS_ARE_ONE_CUSTODY_DOMAIN",
    "NO_TRUSTED_HISTORICAL_TIMESTAMP","NO_INDEPENDENT_BOOTSTRAP_CUSTODY"]}
 except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
  return {**HOLD,"classification":"AETHER409_ACQUISITION_QUARANTINE_HOLD",
   "reason":str(exc)[:160],"trace":trace,
   "evidence_origin":"INJECTED_TEST" if fixture else "GITHUB_API_UNCONFIRMED"}
def write_once(result,path):
 need(type(result) is dict and result.get("operational_authority")=="HOLD"
      and result.get("physical_act_allowed") is False,"UNSAFE_REPORT")
 path=Path(path);need(not path.is_symlink(),"OUTPUT_SYMLINK")
 path.parent.mkdir(parents=True,exist_ok=True)
 raw=canon(result)+b"\n"
 with path.open("xb") as out:
  out.write(raw);out.flush();os.fsync(out.fileno())
 need(path.read_bytes()==raw,"OUTPUT_READBACK")
 return sha(raw)
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--output",type=Path,required=True)
 args=parser.parse_args()
 result=acquire()
 digest=write_once(result,args.output)
 print(json.dumps({"classification":result["classification"],
                   "receipt_sha256":digest,"authority":"HOLD"},sort_keys=True))
 return 0 if result["classification"]=="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
