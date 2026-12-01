#!/usr/bin/env python3
"""AETHER-410-RS: deterministic evidence-specific triage of AETHER-409 receipts.

This is *classification*, not proof that GitHub Actions ran. No source code
patch is recommended without observed, relevant failure evidence.
"""
import argparse,hashlib,json,os,re
from pathlib import Path

HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"independent_custody_verified":False,
 "trusted_timestamp_verified":False,"historical_finality_verified":False}
EXPECTED={"AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD",
 "AETHER409_LOG_NOT_QUALIFIED_HOLD","AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD",
 "AETHER409_ACQUISITION_QUARANTINE_HOLD","REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
 "SIMULATED_THREE_WAY_CORRELATION_HOLD"}
ACTIONS={
 "REGISTRATION_QUARANTINE_HOLD":("ACCESS","REPAIR_REGISTERED_WORKFLOW_API_ACCESS"),
 "WORKFLOW_INACTIVE_HOLD":("REGISTRATION","INSPECT_WORKFLOW_STATE_AND_ENABLE_VIA_AUTHORIZED_OPERATOR"),
 "REGISTERED_RUN_UNOBSERVED_HOLD":("DISCOVERY","CHECK_PUSH_FILTERS_AND_WORKFLOW_DISPATCH"),
 "RUN_IDENTIFIED_LOG_UNOBSERVED_HOLD":("LOG_ACQUISITION","FETCH_EXACT_RUN_JOB_LOG"),
 "RUN_OR_DIAGNOSTIC_INCOMPLETE_HOLD":("INCOMPLETE","CHECK_LATEST_RUN_ATTEMPT"),
 "RUN_LOG_QUARANTINE_HOLD":("LOG_ACQUISITION","RECONCILE_API_ERROR_OR_JOB_IDENTITY"),
 "LOG_EVIDENCE_QUARANTINE_HOLD":("LOG_ACQUISITION","RECONCILE_API_ERROR_OR_JOB_IDENTITY"),
 "THREE_WAY_EVIDENCE_QUARANTINE_HOLD":("CORRELATION","COMPARE_THREE_ACTUAL_RECEIPTS"),
 "MISSING_EVIDENCE_HOLD":("CORRELATION","ACQUIRE_MISSING_SIGNED_ORIGIN_RECEIPTS"),
 "DIAGNOSTIC_EVIDENCE_QUARANTINE_HOLD":("DIAGNOSTIC","FETCH_VERIFIED_DIAGNOSTIC_ARTIFACT")}
CRYPTO_CATEGORIES={
 "tuf_published_chain":"TUF_CHAIN",
 "rekor_signed_checkpoint":"REKOR_CHECKPOINT",
 "tuf_adversarial_suite":"TUF_TEST",
 "rekor_adversarial_suite":"REKOR_TEST",
 "unified_adversarial_suite":"INTEGRATION_TEST",
 "unified_real_evidence":"UNIFIED_EVIDENCE"}
def require(ok,reason):
 if not ok:raise ValueError(reason)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
def hashbytes(v):return hashlib.sha256(v).hexdigest()
def read_receipt(path):
 p=Path(path)
 require(not p.is_symlink(),"INPUT_SYMLINK")
 data=p.read_bytes()
 require(0<len(data)<=65536,"INPUT_BOUND")
 try:v=json.loads(data)
 except (ValueError,UnicodeError) as e:raise ValueError("INPUT_JSON") from e
 return v,data
def validate(receipt):
 require(type(receipt) is dict,"RECEIPT_TYPE")
 require(receipt.get("classification") in EXPECTED,"RECEIPT_CLASS")
 require(receipt.get("operational_authority")=="HOLD" and
     all(receipt.get(k) is False for k in ("physical_act_allowed",
         "independent_custody_verified","trusted_timestamp_verified",
         "historical_finality_verified")),"RECEIPT_AUTHORITY")
 trace=receipt.get("trace")
 require(type(trace) is dict,"TRACE_TYPE")
 for field in trace:
  require(field in ("registration","log","recovery","diagnostic","correlation"),"TRACE_FIELD")
  require(type(trace[field]) is dict,"TRACE_ENTRY")
 return trace
def triage(receipt):
 trace=validate(receipt)
 source=receipt["classification"]
 result={**HOLD,"schema":"AETHER-410/triage-v1",
  "source_classification":source,
  "evidence_origin":receipt.get("evidence_origin","UNSPECIFIED"),
  "source_fingerprint_sha256":hashbytes(canonical(receipt))}
 if source=="SIMULATED_THREE_WAY_CORRELATION_HOLD":
  return {**result,"classification":"SIMULATED_EVIDENCE_NO_REMEDIATION_HOLD",
   "remediation_domain":"TEST_ONLY","next_action":"NO_LIVE_CI_CLAIM"}
 if source=="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD":
  category=receipt.get("original_correlation")
  if category is None:
   # Phase 409 reports the correlation in trace and first failing check.
   category=trace.get("correlation",{}).get("classification")
  require(category in ("THREE_WAY_HOSTED_FAILURE_CORRELATED_HOLD",
      "THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD"),"CORRELATION_NOT_QUALIFIED")
  if category=="THREE_WAY_HOSTED_SUCCESS_CORRELATED_HOLD":
   require(receipt.get("first_nonpassing_check") is None,"SUCCESS_FAILURE_FORK")
   return {**result,"classification":"HOSTED_SUCCESS_REPORTED_NO_PATCH_HOLD",
       "remediation_domain":"NONE","next_action":"INSPECT_REAL_EXECUTION_ARTIFACTS"}
  failing=receipt.get("first_nonpassing_check")
  require(failing in CRYPTO_CATEGORIES,"MISSING_EXACT_FAILED_CHECK")
  return {**result,"classification":"CRYPTO_FAILURE_REPORTED_REQUIRES_LOG_REPLAY_HOLD",
       "remediation_domain":CRYPTO_CATEGORIES[failing],"first_failed_check":failing,
       "next_action":"FETCH_COMPLETE_ORIGINAL_JOB_LOG_AND_REPRODUCE_BEFORE_PATCH"}
 if source=="AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD":
  reason=receipt.get("reason")
  require(type(reason) is str,"MISSING_REGISTRATION_REASON")
  domain,action=ACTIONS.get(reason,("DISCOVERY","OBTAIN_ACTUAL_WORKFLOW_REGISTRATION_REPORT"))
 elif source=="AETHER409_LOG_NOT_QUALIFIED_HOLD":
  reason=receipt.get("reason")
  require(type(reason) is str,"MISSING_LOG_REASON")
  domain,action=ACTIONS.get(reason,("LOG_ACQUISITION","RECONCILE_ACTUAL_LOG_ERROR"))
 elif source=="AETHER409_THREE_WAY_NOT_QUALIFIED_HOLD":
  domain,action="CORRELATION","ACQUIRE_AND_VERIFY_ALL_THREE_REAL_RECEIPTS"
 else:
  domain,action="EVIDENCE_ACCESS","EXAMINE_REDACTED_API_ERROR_WITHOUT_ASSUMING_CI_FAILURE"
 return {**result,"classification":"NON_CRYPTOGRAPHIC_EVIDENCE_BLOCKER_HOLD",
         "remediation_domain":domain,"next_action":action,
         "source_reason":receipt.get("reason")}
def assess(receipt):
 try:return triage(receipt)
 except (ValueError,KeyError,TypeError,AttributeError) as err:
  return {**HOLD,"classification":"TRIAGE_QUARANTINE_HOLD",
          "reason":str(err)[:160]}
def write_once(result,outfile):
 require(result.get("operational_authority")=="HOLD" and
         result.get("physical_act_allowed") is False,"OUTPUT_AUTHORITY")
 p=Path(outfile)
 require(not p.is_symlink(),"OUTPUT_SYMLINK")
 p.parent.mkdir(parents=True,exist_ok=True)
 raw=canonical(result)+b"\n"
 with p.open("xb") as handle:
  handle.write(raw);handle.flush();os.fsync(handle.fileno())
 require(p.read_bytes()==raw,"OUTPUT_READBACK")
 return hashbytes(raw)
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--source",type=Path)
 ap.add_argument("--output",type=Path,required=True)
 args=ap.parse_args()
 if args.source is None:
  result={**HOLD,"classification":"SOURCE_ACQUISITION_NOT_OBSERVED_HOLD"}
 else:
  try:
   source,_=read_receipt(args.source)
   result=assess(source)
  except (OSError,ValueError,TypeError) as err:
   result={**HOLD,"classification":"TRIAGE_QUARANTINE_HOLD",
           "reason":str(err)[:160]}
 digest=write_once(result,args.output)
 print(json.dumps({"classification":result["classification"],
                   "report_sha256":digest,"authority":"HOLD"},sort_keys=True))
 return 0 if result["classification"] in (
   "NON_CRYPTOGRAPHIC_EVIDENCE_BLOCKER_HOLD","HOSTED_SUCCESS_REPORTED_NO_PATCH_HOLD",
   "CRYPTO_FAILURE_REPORTED_REQUIRES_LOG_REPLAY_HOLD") else 1
if __name__=="__main__":raise SystemExit(main())
