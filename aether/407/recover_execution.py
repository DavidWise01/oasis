#!/usr/bin/env python3
"""AETHER-407: chain real Actions registration -> exact run -> full log digest.
No synthetic run IDs, no claiming execution from installed source, no authority.
"""
import argparse,hashlib,json,os,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"406"))
sys.path.insert(0,str(ROOT/"405"))
import registration_probe as registration
import full_job_log as logs

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "trusted_timestamp_verified":False,"historical_finality_verified":False}
EXPECTED_COMMIT="5ec7d7802eb7c84cc95d0e2a537ae28e7d9dc810"
EXPECTED_WORKFLOW=".github/workflows/aether403-self-diagnostic.yml"
def need(ok,reason):
 if not ok:raise ValueError(reason)
def canonical(x):
 return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def sha(data):return hashlib.sha256(data).hexdigest()
def classify(registration_result,log_result=None):
 need(type(registration_result) is dict,"REGISTRATION_TYPE")
 need(registration_result.get("operational_authority")=="HOLD" and
   registration_result.get("physical_act_allowed") is False,"REGISTRATION_AUTHORITY")
 state=registration_result.get("classification")
 if state=="REGISTRATION_EVIDENCE_QUARANTINE_HOLD":
  return {**HOLD,"classification":"REGISTRATION_QUARANTINE_HOLD",
   "reason":registration_result.get("reason","unknown")[:160]}
 if state=="WORKFLOW_NOT_ACTIVE_HOLD":
  return {**HOLD,"classification":"WORKFLOW_INACTIVE_HOLD",
   "workflow_state":registration_result.get("workflow_state")}
 if state=="REGISTERED_NO_MATCHING_RUN_OBSERVED_HOLD":
  return {**HOLD,"classification":"REGISTERED_RUN_UNOBSERVED_HOLD",
   "workflow_state":registration_result.get("workflow_state"),
   "matches_observed":0}
 need(state=="WORKFLOW_RUN_IDENTIFIED_HOLD","REGISTRATION_CLASSIFICATION")
 need(registration_result.get("source_commit")==EXPECTED_COMMIT and
      registration_result.get("workflow_path")==EXPECTED_WORKFLOW and
      registration_result.get("workflow_state")=="active","REGISTRATION_PROVENANCE")
 rid=registration_result.get("matched_run_id")
 attempt=registration_result.get("matched_run_attempt")
 need(type(rid) is int and rid>0 and type(attempt) is int and attempt>0,
      "RUN_IDENTITY")
 if log_result is None:
  return {**HOLD,"classification":"RUN_IDENTIFIED_LOG_UNOBSERVED_HOLD",
   "run_id":rid,"run_attempt":attempt}
 need(type(log_result) is dict and log_result.get("operational_authority")=="HOLD" and
   log_result.get("physical_act_allowed") is False,"LOG_AUTHORITY")
 ls=log_result.get("classification")
 if ls=="LOG_EVIDENCE_QUARANTINE_HOLD":
  return {**HOLD,"classification":"RUN_LOG_QUARANTINE_HOLD",
    "run_id":rid,"reason":log_result.get("reason","unknown")[:160]}
 if ls in ("RUN_INCOMPLETE_HOLD","DIAGNOSTIC_STEP_INCOMPLETE_HOLD"):
  need(log_result.get("run_id")==rid,"RUN_ID_FORK")
  return {**HOLD,"classification":"RUN_OR_DIAGNOSTIC_INCOMPLETE_HOLD",
     "run_id":rid,"run_attempt":attempt}
 need(ls=="COMPLETE_BOUNDED_HOSTED_LOG_OBSERVED_HOLD","LOG_CLASSIFICATION")
 need(log_result.get("run_id")==rid and log_result.get("attempt")==attempt
      and log_result.get("source_run_commit")==EXPECTED_COMMIT,"LOG_PROVENANCE_FORK")
 need(type(log_result.get("job_id")) is int and log_result["job_id"]>0
      and type(log_result.get("log_bytes")) is int
      and 0<log_result["log_bytes"]<=logs.MAXLOG,"LOG_JOB_BOUND")
 hashvalue=log_result.get("log_sha256")
 need(type(hashvalue) is str and len(hashvalue)==64
      and all(c in "0123456789abcdef" for c in hashvalue),"LOG_SHA256")
 need(log_result.get("log_scope")=="ENTIRE_RECEIVED_JOB_LOG_WITHIN_8_MIB_BOUND",
      "LOG_SCOPE")
 return {**HOLD,"classification":"REGISTERED_RUN_AND_FULL_LOG_CROSSCHECKED_HOLD",
  "run_id":rid,"run_attempt":attempt,"job_id":log_result["job_id"],
  "complete_received_log_sha256":hashvalue,"received_log_bytes":log_result["log_bytes"],
  "github_run_conclusion":registration_result.get("run_conclusion"),
  "github_job_conclusion":log_result.get("job_conclusion"),
  "limitations":["GITHUB_IS_SINGLE_EVIDENCE_PROVIDER",
   "HISTORICAL_ROOT_CUSTODY_AND_TRUSTED_TIME_REMAIN_UNVERIFIED"]}
def recover(registration_probe=None,log_probe=None):
 registration_probe=registration_probe or registration.assess
 log_probe=log_probe or logs.assess
 try:
  reg=registration_probe()
  if reg.get("classification")!="WORKFLOW_RUN_IDENTIFIED_HOLD":
   return classify(reg)
  rid=reg.get("matched_run_id")
  log=log_probe(rid)
  return classify(reg,log)
 except (OSError,ValueError,TypeError,KeyError,AttributeError) as error:
  return {**HOLD,"classification":"RECOVERY_QUARANTINE_HOLD",
   "reason":str(error)[:160]}
def write_once(path,result):
 need(result.get("operational_authority")=="HOLD" and
     result.get("physical_act_allowed") is False,"UNSAFE_OUTPUT")
 path=Path(path);need(not path.is_symlink(),"OUTPUT_SYMLINK")
 path.parent.mkdir(parents=True,exist_ok=True)
 raw=canonical(result)+b"\n"
 with path.open("xb") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 need(path.read_bytes()==raw,"OUTPUT_READBACK")
 return sha(raw)
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument("--output",type=Path,required=True)
 args=parser.parse_args()
 result=recover()
 h=write_once(args.output,result)
 print(json.dumps({"classification":result["classification"],
  "report_sha256":h,"operational_authority":"HOLD"},sort_keys=True))
 return 0 if result["classification"]=="REGISTERED_RUN_AND_FULL_LOG_CROSSCHECKED_HOLD" else 1
if __name__=="__main__":raise SystemExit(main())
