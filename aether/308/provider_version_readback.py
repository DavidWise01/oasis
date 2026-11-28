#!/usr/bin/env python3
"""AETHER-308-RS: version-pinned S3 GetObject and bounded account-identity correlation.

READ ONLY: one GET per explicit invocation. STS caller identity is never
treated as bucket ownership, and response bytes are not provider signatures.
"""
import argparse,base64,datetime,hashlib,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"297"),str(ROOT/"307")]
from owner_bound_ledger import validate_target,sign,live,q,digest,canon
from provider_highwater_reconciliation import validate_scope,timeparse
SCHEMA="AETHER-308/version-readback-v1"
LIMIT=65536
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_external_custody_verified":False,
      "provider_signed_receipt_verified":False,"independent_time_verified":False}
def sha(v):return digest(canon(v))
def hex64(x):return isinstance(x,str) and len(x)==64 and all(c in "0123456789abcdef" for c in x)
def validate_readback_config(config,scope):
    expected={"schema","scope_sha256","object_raw_sha256","object_length",
              "min_retention_until","expected_owner","expected_version",
              "expected_sts_caller_account","sts_identity_sha256"}
    if not isinstance(config,dict) or set(config)!=expected or config["schema"]!="AETHER-308/readback-config-v1":
        raise ValueError("CONFIG_SCHEMA_INVALID")
    validate_scope(scope)
    if config["scope_sha256"]!=sha(scope):raise ValueError("SCOPE_SHA_CHANGED")
    if (config["expected_owner"]!=scope["expected_owner"] or
        config["expected_version"]!=scope["version"]):
        raise ValueError("OBJECT_OWNER_OR_VERSION_CHANGED")
    if not all(hex64(config[k]) for k in ("object_raw_sha256","sts_identity_sha256")):
        raise ValueError("DIGEST_PIN_INVALID")
    if type(config["object_length"]) is not int or not 1<=config["object_length"]<=LIMIT:
        raise ValueError("OBJECT_LENGTH_INVALID")
    if (not isinstance(config["expected_sts_caller_account"],str)
        or len(config["expected_sts_caller_account"])!=12
        or not config["expected_sts_caller_account"].isascii()
        or not config["expected_sts_caller_account"].isdigit()):
        raise ValueError("STS_CALLER_PIN_INVALID")
    if timeparse(config["min_retention_until"])<timeparse(scope["minimum_retain_until"]):
        raise ValueError("RETENTION_BASELINE_WEAKENED")
def verify_identity(identity,config):
    if not isinstance(identity,dict) or sha(identity)!=config["sts_identity_sha256"]:
        raise ValueError("STS_EVIDENCE_PIN_MISMATCH")
    if (identity.get("service")!="sts" or identity.get("operation")!="IDENTITY"
        or identity.get("metadata",{}).get("account")!=config["expected_sts_caller_account"]):
        raise ValueError("STS_CALLER_IDENTITY_MISMATCH")
    if not hex64(identity.get("request_sha256")) or not hex64(identity.get("raw_body_sha256")):
        raise ValueError("STS_REQUEST_EVIDENCE_MISSING")
    try:raw=base64.b64decode(identity["raw_body_b64"],validate=True)
    except (KeyError,TypeError,ValueError) as exc:raise ValueError("STS_BODY_INVALID") from exc
    if len(raw)>LIMIT or digest(raw)!=identity["raw_body_sha256"]:
        raise ValueError("STS_BODY_DIGEST_INVALID")
def verify_reply(status,headers,raw,scope,config):
    if status!=200 or not isinstance(headers,dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in headers.items()):
        raise ValueError("S3_RESPONSE_INVALID")
    lower={k.lower():v for k,v in headers.items()}
    if (len(lower)!=len(headers) or len(lower)>64 or
        lower.get("x-amz-version-id")!=config["expected_version"] or
        lower.get("content-encoding","identity").lower()!="identity"):
        raise ValueError("VERSION_OR_ENCODING_CHANGED")
    if not isinstance(raw,bytes) or len(raw)!=config["object_length"] or digest(raw)!=config["object_raw_sha256"]:
        raise ValueError("VERSIONED_OBJECT_BYTES_CHANGED")
    if lower.get("content-length") is not None and lower["content-length"]!=str(len(raw)):
        raise ValueError("CONTENT_LENGTH_CONFLICT")
    mode=lower.get("x-amz-object-lock-mode")
    until=lower.get("x-amz-object-lock-retain-until-date")
    if mode not in ("COMPLIANCE","GOVERNANCE") or not until:
        raise ValueError("OBJECT_LOCK_HEADERS_MISSING")
    if timeparse(until)<timeparse(config["min_retention_until"]):
        raise ValueError("RETENTION_DEADLINE_WEAKENED")
    return {"schema":SCHEMA,"scope_sha256":sha(scope),
            "source_head_sha256":scope["source_head_sha256"],
            "expected_owner":scope["expected_owner"],
            "object_version":config["expected_version"],
            "object_sha256":digest(raw),"object_length":len(raw),
            "lock_mode":mode,"retain_until_claim":until,
            "aws_request_id":lower.get("x-amz-request-id",""),
            "raw_body_b64":base64.b64encode(raw).decode()}
def capture(scope,config,identity,access,secret,session,now,transport=live):
    validate_readback_config(config,scope)
    verify_identity(identity,config)
    host=validate_target(scope["region"],scope["bucket"],scope["key"],
                         scope["version"],scope["expected_owner"])
    path="/"+q(scope["bucket"])+"/"+"/".join(q(part) for part in scope["key"].split("/"))
    headers,query,request_hash=sign("GET",host,path,{"versionId":scope["version"]},
                                     scope["region"],scope["expected_owner"],
                                     access,secret,session,now)
    status,res_headers,raw=transport("GET",host,path+"?"+query,headers)
    result=verify_reply(status,res_headers,raw,scope,config)
    return {**HOLD,**result,"request_sha256":request_hash,
            "sts_identity_sha256":sha(identity),
            "reasons":["STS_CALLER_ACCOUNT_NOT_S3_BUCKET_OWNER_ATTESTATION",
                       "S3_TLS_METADATA_NOT_PROVIDER_SIGNED_EVIDENCE",
                       "OBJECT_VERSION_NOT_PROVEN_IMMUTABLE",
                       "NO_INDEPENDENT_ELAPSED_TIME"]}
def verify_two_windows(scope,config,identity,first,second):
    validate_readback_config(config,scope);verify_identity(identity,config)
    if not isinstance(first,dict) or not isinstance(second,dict):
        raise ValueError("WINDOWS_REQUIRED")
    known={"schema","scope_sha256","source_head_sha256","expected_owner","object_version",
           "object_sha256","object_length","lock_mode","retain_until_claim",
           "aws_request_id","raw_body_b64"}
    for item in (first,second):
        if set(item)!=known or item["schema"]!=SCHEMA or item["scope_sha256"]!=sha(scope):
            raise ValueError("WINDOW_SCHEMA_OR_SCOPE_CHANGED")
        raw=base64.b64decode(item["raw_body_b64"],validate=True)
        headers={"x-amz-version-id":item["object_version"],
                 "x-amz-object-lock-mode":item["lock_mode"],
                 "x-amz-object-lock-retain-until-date":item["retain_until_claim"]}
        verify_reply(200,headers,raw,scope,config)
        if item["source_head_sha256"]!=scope["source_head_sha256"] or item["expected_owner"]!=scope["expected_owner"]:
            raise ValueError("WINDOW_ANCESTRY_CHANGED")
    for attr in ("object_version","object_sha256","object_length","lock_mode","retain_until_claim"):
        if first[attr]!=second[attr]:raise ValueError("VERSIONED_OBJECT_WINDOW_CONFLICT:"+attr)
    return {**HOLD,"consistent_versioned_readback":True,
            "first_sha256":sha(first),"second_sha256":sha(second),
            "reasons":["SAME_VERSION_AND_DIGEST_NOT_TIME_AUTHORITY",
                       "STS_IDENTITY_NOT_INDEPENDENT_CUSTODY",
                       "NO_PROVIDER_SIGNED_RETENTION_RECEIPT"]}
def main():
    parser=argparse.ArgumentParser();subs=parser.add_subparsers(dest="mode",required=True)
    for mode in ("capture","compare"):
        p=subs.add_parser(mode)
        p.add_argument("--scope",type=Path,required=True)
        p.add_argument("--config",type=Path,required=True)
        p.add_argument("--identity",type=Path,required=True)
        if mode=="compare":
            p.add_argument("--first",type=Path,required=True)
            p.add_argument("--second",type=Path,required=True)
        else:p.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    try:
        files={n:json.loads(getattr(args,n).read_bytes()) for n in ("scope","config","identity")}
        if args.mode=="compare":
            result=verify_two_windows(files["scope"],files["config"],files["identity"],
                    json.loads(args.first.read_bytes()),json.loads(args.second.read_bytes()))
        else:
            now=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            result=capture(files["scope"],files["config"],files["identity"],
                           os.environ.get("AWS_ACCESS_KEY_ID",""),os.environ.get("AWS_SECRET_ACCESS_KEY",""),
                           os.environ.get("AWS_SESSION_TOKEN",""),now)
            preserved={k:result[k] for k in ("schema","scope_sha256","source_head_sha256",
                 "expected_owner","object_version","object_sha256","object_length",
                 "lock_mode","retain_until_claim","aws_request_id","raw_body_b64")}
            fd=os.open(args.out,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            with os.fdopen(fd,"wb") as out:
                out.write(canon(preserved));out.flush();os.fsync(out.fileno())
            result.pop("raw_body_b64",None)
    except (OSError,KeyError,ValueError,TypeError) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:100]]}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 1
if __name__=="__main__":raise SystemExit(main())
