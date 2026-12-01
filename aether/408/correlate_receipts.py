#!/usr/bin/env python3
"""AETHER-408: reconcile three GitHub-controlled observations without promoting trust.
Inputs: AETHER-407 recovery, AETHER-405 full-log, AETHER-404 diagnostic.
No matching records means UNKNOWN. Passing correlations remain HOLD.
"""
import argparse,hashlib,json,os,re
from pathlib import Path

SOURCE_SHA="5ec7d7802eb7c84cc95d0e2a537ae28e7d9dc810"
LOG_SCOPE="ENTIRE_RECEIVED_JOB_LOG_WITHIN_8_MIB_BOUND"
GOOD_DIAGNOSTIC="ALL_SIX_DIAGNOSTIC_RESULTS_REPORTED_HOLD"
FAILURES={
 "TUF_CHAIN_INVESTIGATION_HOLD":"tuf_published_chain",
 "REKOR_SIGNATURE_INVESTIGATION_HOLD":"rekor_signed_checkpoint",
 "TUF_REGRESSION_INVESTIGATION_HOLD":"tuf_adversarial_suite",
 "REKOR_REGRESSION_INVESTIGATION_HOLD":"rekor_adversarial_suite",
 "INTEGRATION_REGRESSION_INVESTIGATION_HOLD":"unified_adversarial_suite",
 "UNIFIED_DATA_INVESTIGATION_HOLD":"unified_real_evidence"}
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False,
 "independently_authenticated_bootstrap":False}
MAX_BYTES=65536

def require(v,msg):
 if not v:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def valid_sha(value):
 return type(value) is str and bool(re.fullmatch(r"[0-9a-f]{64}",value))
def held(value,name):
 require(type(value) is dict,name+"_SCHEMA")
 require(value.get("operational_authority")=="HOLD" and
  value.get("physical_act_allowed") is False and
  value.get("independent_custody_verified") is False and
  value.get("trusted_timestamp_verified") is False and
  value.get("historical_finality_verified") is False,name+"_AUTHORITY")
def read(path):
 p=Path(path)
 require(not p.is_symlink(),"INPUT_SYMLINK")
 raw=p.read_bytes()
 require(0<len(raw)<=MAX_BYTES,"INPUT_SIZE")
 try:out=json.loads(raw)
 except (UnicodeError,ValueError) as e:raise ValueError("INPUT_JSON") from e
 require(type(out) is dict,"INPUT_TYPE")
 return out

def compare(recovery,joblog,diagnostic):
 if recovery is None or joblog is None or diagnostic is None:
  return {**HOLD,"classification":"MISSING_EVIDENCE_HOLD"}
 held(recovery,"RECOVERY")
 held(joblog,"JOBLOG")
 held(diagnostic,"DIAGNOSTIC")
 require(recovery.get("classification")=="REGISTERED_RUN_AND_FULL_LOG_CROSSCHECKED_HOLD",
   "RECOVERY_NOT_QUALIFIED")
 require(joblog.get("classification")=="COMPLETE_BOUNDED_HOSTED_LOG_OBSERVED_HOLD",
   "FULL_LOG_NOT_QUALIFIED")
 category=diagnostic.get("classification")
 require(category in (GOOD_DIAGNOSTIC,*FAILURES),"DIAGNOSTIC_NOT_QUALIFIED")
 run=recovery.get("run_id")
 attempt=recovery.get("run_attempt")
 job=recovery.get("job_id")
 require(type(run) is int and run>0 and type(attempt) is int and attempt>0
  and type(job) is int and job>0,"RUN_JOB_ID")
 require(recovery.get("run_id")==joblog.get("run_id")==diagnostic.get("source_run_id"),
   "SOURCE_RUN_FORK")
 require(joblog.get("attempt")==attempt and joblog.get("job_id")==job,
   "SOURCE_JOB_ATTEMPT_FORK")
 require(joblog.get("source_run_commit")==diagnostic.get("source_commit")==SOURCE_SHA,
   "SOURCE_COMMIT_FORK")
 left=recovery.get("complete_received_log_sha256")
 right=joblog.get("log_sha256")
 require(valid_sha(left) and left==right,"FULL_LOG_HASH_FORK")
 n=recovery.get("received_log_bytes")
 require(type(n) is int and 0<n<=8*1024*1024 and n==joblog.get("log_bytes"),
   "FULL_LOG_LENGTH_FORK")
 require(joblog.get("log_scope")==LOG_SCOPE,"FULL_LOG_SCOPE")
 expected_job_conclusion=recovery.get("github_job_conclusion")
 require(type(expected_job_conclusion) is str and
  expected_job_conclusion==joblog.get("job_conclusion"),"JOB_CONCLUSION_FORK")
 reported=diagnostic.get("first_nonpassing_check")
 if category==GOOD_DIAGNOSTIC:
  require(reported is None and diagnostic.get("passed_checks")==6
    and diagnostic.get("failed_or_unknown_checks")==0,"DIAGNOSTIC_SUCCESS_INVARIANT")
  require(joblog.get("step_conclusion")=="success" and
    joblog.get("job_conclusion")=="success" and
    recovery.get("github_run_conclusion")=="success","SUCCESS_JOB_CONTRADICTION")
  label="THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD"
 else:
  require(reported==FAILURES[category] and
    type(diagnostic.get("failed_or_unknown_checks")) is int and
    diagnostic["failed_or_unknown_checks"]>=1,"FAILURE_CATEGORY_FORK")
  require(joblog.get("step_conclusion") in ("failure","timed_out","cancelled")
   and recovery.get("github_run_conclusion") not in ("success",None),
   "FAILURE_JOB_CONTRADICTION")
  label="THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD"
 diag_hash=diagnostic.get("source_diagnostic_report_sha256")
 require(valid_sha(diag_hash),"DIAGNOSTIC_DIGEST")
 return {**HOLD,"classification":label,"original_run_id":run,
  "original_attempt":attempt,"original_job_id":job,
  "full_job_log_sha256":left,"full_job_log_bytes":n,
  "source_diagnostic_sha256":diag_hash,"diagnostic_category":category,
  "first_nonpassing_check":reported,"next_action":
     "INSPECT_ACTUAL_JOB_ERROR_BEFORE_PATCH" if reported else
     "NO_FAILURE_SPECIFIC_PATCH_SUPPORTED",
  "limitations":["ALL_THREE_RECORDS_ORIGINATE_FROM_GITHUB_CONTROL",
   "DIGEST_EQUALITY_DOES_NOT_PROVE_EXTERNAL_HISTORICAL_CUSTODY",
   "LOG_BYTES_ARE_NOT_REPLAYED_IN_THIS_COMPARATOR"]}
def assess(recovery=None,joblog=None,diagnostic=None):
 try:return compare(recovery,joblog,diagnostic)
 except (ValueError,TypeError,KeyError,AttributeError,OSError) as e:
  return {**HOLD,"classification":"THREE_WAY_EVIDENCE_QUARANTINE_HOLD",
    "reason":str(e)[:160]}
def write_once(path,result):
 require(result.get("operational_authority")=="HOLD" and
   result.get("physical_act_allowed") is False,"OUTPUT_AUTHORITY")
 path=Path(path);require(not path.is_symlink(),"OUTPUT_SYMLINK")
 path.parent.mkdir(parents=True,exist_ok=True)
 raw=canonical(result)+b"\n"
 with path.open("xb") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 require(path.read_bytes()==raw,"OUTPUT_READBACK")
 return sha(raw)
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--recovery",type=Path)
 p.add_argument("--full-log",type=Path)
 p.add_argument("--diagnostic",type=Path)
 p.add_argument("--output",type=Path,required=True)
 args=p.parse_args()
 all_present=all((args.recovery,args.full_log,args.diagnostic))
 result=assess(read(args.recovery),read(args.full_log),read(args.diagnostic)) if all_present else assess()
 digest=write_once(args.output,result)
 print(json.dumps({"classification":result["classification"],"report_sha256":digest,
  "operational_authority":"HOLD"},sort_keys=True))
 return 0 if result["classification"] in (
  "THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD",
  "THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD") else 1
if __name__=="__main__":raise SystemExit(main())
