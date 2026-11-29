#!/usr/bin/env python3
"""AETHER-315-RS: bounded AWS CLI validate-logs evidence and strict reconciliation.

The AWS CLI is invoked ONLY with explicit --execute. Offline qualification does
not infer historical coverage, independent custody, or physical authority.
"""
import argparse,base64,hashlib,json,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"314"))
from versioned_cloudtrail_objects import (
    command_argv,validate_plan,verify_saved,canonical,sha as sha_bytes)
SCHEMA="AETHER-315/native-cli-evidence-v1"
MAX_OUTPUT=512*1024
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,
      "aws_cli_validation_executed":False,
      "historical_selector_coverage_verified":False,
      "independent_external_custody_verified":False,
      "authenticated_elapsed_time_verified":False}
def reject(message):raise ValueError(message)
def strict(obj,fields,message):
    if not isinstance(obj,dict) or set(obj)!=set(fields):reject(message)
def raw_hash(b):return hashlib.sha256(b).hexdigest()
def decode(value):
    try:return base64.b64decode(value,validate=True)
    except (TypeError,ValueError) as e:raise ValueError("RAW_BASE64_INVALID") from e
def expected_paths(plan):
    return {kind:{"s3://"+item["bucket"]+"/"+item["key"]
                  for item in plan["objects"] if item["kind"]==kind}
            for kind in ("digest","log")}
def output_lines(stdout):
    """AWS CLI documented verbose lines. Unknown lines never become PASS."""
    rows=[];unknown=[]
    pattern=re.compile(r"^\s*(?:\(backfill\)\s+)?(Digest file|Log file)\s+(s3://\S+)\s+(valid|INVALID:.*)$")
    for line in stdout.decode("utf-8","replace").splitlines():
        m=pattern.match(line)
        if m:
            rows.append({"kind":"digest" if m.group(1)=="Digest file" else "log",
                         "path":m.group(2),"status":m.group(3),
                         "backfill":line.lstrip().startswith("(backfill)")})
        elif "INVALID:" in line or "not found" in line.lower():
            unknown.append(line[:300])
    return rows,unknown
def check_output(stdout,stderr,exit_code,plan):
    if type(exit_code) is not int or not -255<=exit_code<=255:
        reject("CLI_EXIT_INVALID")
    if not isinstance(stdout,bytes) or not isinstance(stderr,bytes):
        reject("CLI_OUTPUT_INVALID")
    if len(stdout)>MAX_OUTPUT or len(stderr)>MAX_OUTPUT:
        reject("CLI_OUTPUT_LIMIT")
    rows,unknown=output_lines(stdout)
    expected=expected_paths(plan)
    problems=[]
    if exit_code!=0:problems.append("CLI_NONZERO_EXIT")
    if unknown:problems.append("UNRECOGNIZED_INVALID_OR_MISSING_STATUS")
    if any(row["status"]!="valid" for row in rows):
        problems.append("CLI_REPORTED_INVALID_OBJECT")
    for kind,paths in expected.items():
        matched={r["path"] for r in rows if r["kind"]==kind and not r["backfill"] and r["status"]=="valid"}
        if not paths.issubset(matched):
            problems.append("EXPECTED_"+kind.upper()+"_NOT_VALIDATED")
    if not rows:problems.append("NO_VERIFIED_VERBOSE_OBJECT_LINES")
    if any(len([r for r in rows if r["path"]==path and r["kind"]==kind and not r["backfill"]])!=1
           for kind,paths in expected.items() for path in paths):
        problems.append("EXPECTED_OBJECT_AMBIGUOUS_OR_ABSENT")
    # This is a parser of AWS CLI reported statements, not AWS account attestation.
    return {"cli_result_consistent_for_expected_objects":not problems,
            "observed_digest_lines":sum(r["kind"]=="digest" for r in rows),
            "observed_log_lines":sum(r["kind"]=="log" for r in rows),
            "invalid_lines":sum(r["status"]!="valid" for r in rows),
            "backfill_lines":sum(r["backfill"] for r in rows),
            "stdout_sha256":raw_hash(stdout),"stderr_sha256":raw_hash(stderr),
            "problems":sorted(set(problems))}
def command(plan):
    args=command_argv(plan)
    # Validated trail ARN, time bounds and region originate in frozen phase 314.
    if args[:3]!=["aws","cloudtrail","validate-logs"] or args[-1]!="--verbose":
        reject("COMMAND_TEMPLATE_CHANGED")
    return args
def capture(plan,bundle,evidence,runner=subprocess.run):
    validate_plan(plan,bundle,evidence)
    argv=command(plan)
    try:
        proc=runner(argv,capture_output=True,timeout=120,check=False,
                    env=None)
    except subprocess.TimeoutExpired as e:
        reject("CLI_TIMEOUT_NO_SUCCESS_CLAIM")
    rawout=proc.stdout
    rawerr=proc.stderr
    if not isinstance(rawout,bytes) or not isinstance(rawerr,bytes):
        reject("CLI_OUTPUT_NOT_BYTES")
    if len(rawout)>MAX_OUTPUT or len(rawerr)>MAX_OUTPUT:
        reject("CLI_OUTPUT_TOO_LARGE")
    return {"schema":SCHEMA,"plan_sha256":raw_hash(canonical(plan)),
            "argv":argv,"exit_code":proc.returncode,
            "stdout_b64":base64.b64encode(rawout).decode(),
            "stderr_b64":base64.b64encode(rawerr).decode(),
            "stdout_sha256":raw_hash(rawout),"stderr_sha256":raw_hash(rawerr),
            "claim_type":"local_aws_cli_execution_observation"}
def qualify(plan,bundle,evidence,saved314,cli_record):
    validate_plan(plan,bundle,evidence)
    local=verify_saved(plan,bundle,evidence,saved314)
    strict(cli_record,{"schema","plan_sha256","argv","exit_code",
                       "stdout_b64","stderr_b64","stdout_sha256",
                       "stderr_sha256","claim_type"},"CLI_RECORD_SCHEMA_INVALID")
    if (cli_record["schema"]!=SCHEMA or cli_record["claim_type"]!="local_aws_cli_execution_observation"
        or cli_record["plan_sha256"]!=raw_hash(canonical(plan))
        or cli_record["argv"]!=command(plan)):
        reject("CLI_COMMAND_OR_SOURCE_PIN_CHANGED")
    stdout,stderr=decode(cli_record["stdout_b64"]),decode(cli_record["stderr_b64"])
    if raw_hash(stdout)!=cli_record["stdout_sha256"] or raw_hash(stderr)!=cli_record["stderr_sha256"]:
        reject("CLI_OUTPUT_DIGEST_CHANGED")
    parsed=check_output(stdout,stderr,cli_record["exit_code"],plan)
    return {**HOLD,"cli_execution_claim_present":True,
            "local_crypto_and_object_parity":local["byte_and_crypto_parity"],
            **parsed,"evidence_sha256":raw_hash(canonical(cli_record)),
            "reasons":["CLI_STDOUT_UNTRUSTED_WITHOUT_EXECUTION_PROVENANCE",
                       "CLI_VALIDATION_ONLY_COVERS_DIGEST_REFERENCED_LOGS",
                       "CURRENT_EVENT_SELECTORS_NOT_PROOF_OF_PAST_COVERAGE",
                       "LOCAL_SOURCE_AND_CUSTODIAN_ANCESTRY_NOT_INDEPENDENT"]}
def main():
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest="mode",required=True)
    for name in ("capture","qualify"):
        p=sub.add_parser(name)
        for field in ("plan","bundle","evidence"):
            p.add_argument("--"+field,type=Path,required=True)
        if name=="capture":
            p.add_argument("--out",type=Path,required=True)
            p.add_argument("--execute",action="store_true",
                           help="Explicitly call AWS CLI with your configured credentials")
        else:
            p.add_argument("--saved314",type=Path,required=True)
            p.add_argument("--cli-record",type=Path,required=True)
    args=parser.parse_args()
    try:
        source={field:json.loads(getattr(args,field).read_bytes())
                for field in ("plan","bundle","evidence")}
        if args.mode=="capture":
            if not args.execute:reject("EXPLICIT_EXECUTE_REQUIRED")
            record=capture(**source)
            with args.out.open("x",encoding="utf-8") as f:
                f.write(canonical(record).decode())
            result={**HOLD,"record_sha256":raw_hash(canonical(record)),
                    "aws_cli_validation_executed":True,
                    "recorded_only":True,
                    "reasons":["AWAIT_OFFLINE_RECONCILIATION",
                               "CLI_EXECUTION_NOT_INDEPENDENT_CUSTODY_PROOF"]}
        else:
            result=qualify(**source,
                saved314=json.loads(args.saved314.read_bytes()),
                cli_record=json.loads(args.cli_record.read_bytes()))
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:120]]}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 1
if __name__=="__main__":raise SystemExit(main())
