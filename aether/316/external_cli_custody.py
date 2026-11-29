#!/usr/bin/env python3
"""AETHER-316-RS: separately signed CLI checkpoint and selector history assessment.

All external custody, signer control, and historical coverage claims remain HOLD.
No native AWS validation or network operation occurs without explicit opt-in.
"""
import argparse,base64,datetime,hashlib,json,re,sqlite3,sys
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"264"),str(ROOT/"294"),str(ROOT/"292"),str(ROOT/"315")]
from acquisition import acquire,validate_url
from live_provider_capture import observation
from attestation_audit import verify as verify_ed25519
from native_cli_validation import qualify as qualify315,canonical,raw_hash
SCHEMA="AETHER-316/external-cli-highwater-v1"
ZERO="0"*64
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_custody_verified":False,
      "independent_elapsed_time_verified":False,
      "historical_selector_coverage_verified":False,
      "aws_execution_provenance_independently_verified":False}
def sha(v):return raw_hash(canonical(v))
def strict(obj,fields,reason):
    if not isinstance(obj,dict) or set(obj)!=set(fields):raise ValueError(reason)
def ishash(v):return isinstance(v,str) and re.fullmatch("[a-f0-9]{64}",v) is not None
def host(url):
    if not isinstance(url,str):raise ValueError("URL_INVALID")
    name=urlsplit(url).hostname
    if not name:raise ValueError("URL_HOST_MISSING")
    return validate_url(url,[name])[0]
def validate_plan(trust,pin):
    fields={"schema","receipt_url","custodian_id","custodian_public_key_pem",
            "custodian_key_sha256","cli_record_sha256","source_plan_sha256",
            "history_sha256","expected_head_sha256","expected_sequence",
            "declared_source_roots"}
    strict(trust,fields,"TRUST_PLAN_SCHEMA_INVALID")
    if trust["schema"]!="AETHER-316/trust-v1" or not ishash(pin) or sha(trust)!=pin:
        raise ValueError("TRUST_PIN_INVALID")
    host(trust["receipt_url"])
    for field in ("custodian_key_sha256","cli_record_sha256","source_plan_sha256",
                  "history_sha256","expected_head_sha256"):
        if not ishash(trust[field]):raise ValueError("HASH_PIN_INVALID:"+field)
    if (not isinstance(trust["custodian_public_key_pem"],str) or
        raw_hash(trust["custodian_public_key_pem"].encode())!=trust["custodian_key_sha256"]):
        raise ValueError("CUSTODIAN_KEY_PIN_INVALID")
    if type(trust["expected_sequence"]) is not int or trust["expected_sequence"]<1:
        raise ValueError("EXPECTED_SEQUENCE_INVALID")
    roots=trust["declared_source_roots"]
    strict(roots,{"provider","custodian","clock","owned_corpus"},"ANCESTRY_SCHEMA_INVALID")
    if any(not isinstance(x,str) or not x for x in roots.values()):
        raise ValueError("ANCESTRY_ROOT_INVALID")
    if len(set(roots.values()))!=4:raise ValueError("DECLARED_SHARED_ANCESTRY")
    # Distinct labels are NEVER sufficient to mark independent custody.
def utc_stamp(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",value):
        raise ValueError("HISTORY_TIMESTAMP_INVALID")
    try:return datetime.datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError as exc:raise ValueError("HISTORY_TIMESTAMP_INVALID") from exc
def historical_coverage(history,plan):
    strict(history,{"schema","trail_arn","region","interval_start","interval_end",
                    "periods"},"HISTORY_SCHEMA_INVALID")
    if history["schema"]!="AETHER-316/selector-periods-v1" or history["trail_arn"]!=plan["validate_logs_trail_arn"] or history["region"]!=plan["region"]:
        raise ValueError("TRAIL_HISTORY_SCOPE_CHANGED")
    if history["interval_start"]!=plan["validate_logs_start"] or history["interval_end"]!=plan["validate_logs_end"]:
        raise ValueError("HISTORY_INTERVAL_CHANGED")
    utc_stamp(history["interval_start"]);utc_stamp(history["interval_end"])
    if utc_stamp(history["interval_start"])>=utc_stamp(history["interval_end"]):
        raise ValueError("HISTORY_INTERVAL_INVALID")
    periods=history["periods"]
    if not isinstance(periods,list) or not 1<=len(periods)<=128:
        raise ValueError("HISTORY_PERIODS_INVALID")
    cursor=history["interval_start"];eligible=True;gaps=[]
    for idx,p in enumerate(periods):
        strict(p,{"start","end","logging_claim","s3_getobject_claim","config_sha256",
                  "provenance_type"},"HISTORY_PERIOD_SCHEMA_INVALID")
        if not all(isinstance(p[k],str) for k in ("start","end","provenance_type")):
            raise ValueError("HISTORY_PERIOD_TYPE_INVALID")
        utc_stamp(p["start"]);utc_stamp(p["end"])
        if not cursor==p["start"] or not p["start"]<p["end"] or p["end"]>history["interval_end"]:
            raise ValueError("HISTORY_GAP_OVERLAP_OR_ORDER")
        if not ishash(p["config_sha256"]):raise ValueError("HISTORY_CONFIGURATION_PIN_INVALID")
        if type(p["logging_claim"]) is not bool or type(p["s3_getobject_claim"]) is not bool:
            raise ValueError("HISTORY_SELECTOR_BOOLEAN_REQUIRED")
        if p["provenance_type"] not in ("local_snapshot","aws_cloudtrail_configuration_event"):
            raise ValueError("HISTORY_PROVENANCE_UNKNOWN")
        if not (p["logging_claim"] and p["s3_getobject_claim"]):
            gaps.append(idx);eligible=False
        cursor=p["end"]
    if cursor!=history["interval_end"]:raise ValueError("HISTORY_FINAL_GAP")
    return {"declarations_contiguous":True,"claimed_coverage_full":eligible,
            "coverage_gap_periods":gaps,"periods":len(periods),
            "historical_authenticity_verified":False}
def check_receipt(trust,pin,cli_record,source_plan,history,receipt):
    validate_plan(trust,pin)
    expected={"schema":"AETHER-316/custody-ack-v1",
       "controller_id":trust["custodian_id"],"trust_plan_sha256":pin,
       "cli_record_sha256":sha(cli_record),"source_plan_sha256":sha(source_plan),
       "historical_config_sha256":sha(history),
       "cli_stdout_sha256":cli_record["stdout_sha256"],
       "cli_stderr_sha256":cli_record["stderr_sha256"],
       "sequence":trust["expected_sequence"],
       "head_sha256":trust["expected_head_sha256"]}
    strict(receipt,set(expected)|{"receipt_nonce","signature_b64"},"RECEIPT_SCHEMA_INVALID")
    for k,v in expected.items():
        if receipt[k]!=v:raise ValueError("RECEIPT_BINDING_CHANGED:"+k)
    if not isinstance(receipt["receipt_nonce"],str) or not 16<=len(receipt["receipt_nonce"])<=128:
        raise ValueError("RECEIPT_NONCE_INVALID")
    unsigned={k:v for k,v in receipt.items() if k!="signature_b64"}
    if not verify_ed25519(trust["custodian_public_key_pem"],unsigned,receipt["signature_b64"]):
        raise ValueError("CUSTODIAN_SIGNATURE_INVALID")
    if (trust["cli_record_sha256"]!=sha(cli_record) or
        trust["source_plan_sha256"]!=sha(source_plan) or
        trust["history_sha256"]!=sha(history)):
        raise ValueError("SOURCE_OR_HISTORY_PIN_CHANGED")
    return sha(receipt)
def qualify(trust,pin,source_plan,bundle,evidence,saved314,cli_record,history,receipt):
    receipt_sha=check_receipt(trust,pin,cli_record,source_plan,history,receipt)
    native=qualify315(source_plan,bundle,evidence,saved314,cli_record)
    coverage=historical_coverage(history,source_plan)
    return {**HOLD,"custodian_signature_matched":True,
            "cli_reported_expected_objects_valid":native["cli_result_consistent_for_expected_objects"],
            "local_crypto_and_object_parity":native["local_crypto_and_object_parity"],
            "historical_periods_contiguous_as_declared":coverage["declarations_contiguous"],
            "selector_coverage_complete_as_declared":coverage["claimed_coverage_full"],
            "declared_coverage_gap_periods":coverage["coverage_gap_periods"],
            "receipt_sha256":receipt_sha,
            "reasons":["SIGNED_RECEIPT_NOT_PROOF_OF_INDEPENDENT_CUSTODIAN",
                       "HISTORICAL_SELECTOR_PERIODS_NOT_AWS_AUTHENTICATED",
                       "AWS_CLI_SAVED_OUTPUT_NOT_EXECUTION_PROVENANCE",
                       "REMOTE_STORAGE_IMMUTABILITY_UNVERIFIED"]}
def read_remote(trust,collector=acquire):
    url=trust["receipt_url"]
    raw,obs=observation(collector(url,[host(url)]),url)
    if len(raw)>65536 or not raw:raise ValueError("REMOTE_RECEIPT_SIZE_INVALID")
    try:obj=json.loads(raw)
    except (UnicodeError,ValueError) as e:raise ValueError("REMOTE_RECEIPT_JSON_INVALID") from e
    if canonical(obj)!=raw:raise ValueError("REMOTE_RECEIPT_NONCANONICAL")
    return obj,obs
def acquire_receipt(trust,pin,source_plan,bundle,evidence,saved314,cli_record,history,
                    collector=acquire):
    validate_plan(trust,pin)
    receipt,obs=read_remote(trust,collector)
    result=qualify(trust,pin,source_plan,bundle,evidence,saved314,cli_record,history,receipt)
    return {**result,"remote_observation_sha256":obs["observation_sha256"],
            "remote_receipt_fetched":True,
            "independent_custody_verified":False}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--trust",type=Path,required=True);p.add_argument("--trust-sha256",required=True)
    for field in ("plan","bundle","evidence","saved314","cli-record","history"):
        p.add_argument("--"+field,type=Path,required=True)
    p.add_argument("--receipt",type=Path)
    p.add_argument("--fetch",action="store_true")
    a=p.parse_args()
    try:
        def get(name):return json.loads(getattr(a,name).read_bytes())
        trust=get("trust");args=[trust,a.trust_sha256,get("plan"),get("bundle"),
            get("evidence"),get("saved314"),get("cli_record"),get("history")]
        if a.fetch:
            if a.receipt:raise ValueError("CHOOSE_FETCH_OR_OFFLINE_RECEIPT")
            result=acquire_receipt(*args)
        else:
            if not a.receipt:raise ValueError("RECEIPT_FILE_REQUIRED")
            result=qualify(*args,get("receipt"))
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as e:
        result={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:120]]}
    print(json.dumps(result,sort_keys=True,indent=2));return 1
if __name__=="__main__":raise SystemExit(main())
