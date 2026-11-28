#!/usr/bin/env python3
"""AETHER-307-RS: reconcile S3 owner-bound readback with signed witness highwater.

Provider responses authenticated by TLS plus SigV4 client requests are NOT
provider-signed immutable-custody proofs. All decisions remain HOLD.
"""
import argparse,base64,datetime,hashlib,json,sqlite3,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"297"),str(ROOT/"306")]
from owner_bound_ledger import validate_target,canon,digest,metadata
from remote_witness_acquisition import check_highwater,validate_config as validate_306
SCHEMA="AETHER-307/provider-highwater-v1"
ZERO="0"*64
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"independent_external_custody_verified":False,
      "provider_signed_storage_receipt_verified":False,
      "authenticated_elapsed_time_verified":False}
def sha(v):return hashlib.sha256(canon(v)).hexdigest()
def hex64(v):return isinstance(v,str) and len(v)==64 and all(c in "0123456789abcdef" for c in v)
def timeparse(value):
    if not isinstance(value,str) or not value.endswith("Z"):raise ValueError("RETENTION_TIME_NOT_UTC")
    try:dt=datetime.datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError as exc:raise ValueError("RETENTION_TIME_INVALID") from exc
    return dt
def strict_map(value,fields,reason):
    if not isinstance(value,dict) or set(value)!=fields:raise ValueError(reason)
def validate_scope(scope):
    strict_map(scope,{"schema","region","bucket","key","version","expected_owner",
                      "source_head_sha256","witness_head_sha256","witness_seq",
                      "highwater_raw_sha256","minimum_retain_until"},"SCOPE_SCHEMA_INVALID")
    if scope["schema"]!="AETHER-307/provider-scope-v1":raise ValueError("SCOPE_VERSION_INVALID")
    validate_target(scope["region"],scope["bucket"],scope["key"],scope["version"],scope["expected_owner"])
    for field in ("source_head_sha256","witness_head_sha256","highwater_raw_sha256"):
        if not hex64(scope[field]):raise ValueError("SCOPE_DIGEST_INVALID:"+field)
    if type(scope["witness_seq"]) is not int or scope["witness_seq"]<1:raise ValueError("WITNESS_SEQUENCE_INVALID")
    timeparse(scope["minimum_retain_until"])
def verify_snapshot(evidence,scope):
    if not isinstance(evidence,dict) or evidence.get("schema")!="AETHER-297/owner-bound-evidence-v1":
        raise ValueError("PROVIDER_EVIDENCE_SCHEMA_INVALID")
    for field,expected in (("region",scope["region"]),("bucket",scope["bucket"]),
                           ("version",scope["version"]),("expected_bucket_owner",scope["expected_owner"])):
        if evidence.get(field)!=expected:raise ValueError("PROVIDER_SCOPE_DIVERGENCE:"+field)
    if evidence.get("key_sha256")!=digest(scope["key"].encode()):
        raise ValueError("PROVIDER_KEY_SUBSTITUTED")
    recs=evidence.get("records")
    if not isinstance(recs,list) or len(recs)!=4:raise ValueError("PROVIDER_RECORD_SET_INVALID")
    bykind={}
    host="s3."+scope["region"]+".amazonaws.com"
    for record in recs:
        if not isinstance(record,dict):raise ValueError("PROVIDER_RECORD_INVALID")
        kind=record.get("operation")
        if kind not in ("VERSIONING","LOCK_CONFIGURATION","HEAD","RETENTION") or kind in bykind:
            raise ValueError("DUPLICATE_OR_MISSING_PROVIDER_KIND")
        if record.get("host")!=host or record.get("response_status")!=200:
            raise ValueError("PROVIDER_HOST_OR_STATUS_DIVERGENCE")
        if record.get("method")!=("HEAD" if kind=="HEAD" else "GET"):
            raise ValueError("PROVIDER_METHOD_DIVERGENCE")
        if not all(hex64(record.get(k)) for k in ("path_sha256","request_sha256","response_raw_sha256")):
            raise ValueError("PROVIDER_RECORD_DIGEST_INVALID")
        raw=base64.b64decode(record["response_raw_b64"],validate=True)
        if len(raw)>65536 or digest(raw)!=record["response_raw_sha256"]:
            raise ValueError("PROVIDER_RAW_BODY_SUBSTITUTED")
        heads=record.get("response_headers")
        if not isinstance(heads,dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in heads.items()):
            raise ValueError("PROVIDER_HEADERS_INVALID")
        if set(heads)-{"date","content-type","content-length","x-amz-request-id",
                       "x-amz-id-2","x-amz-version-id","x-amz-object-lock-mode",
                       "x-amz-object-lock-retain-until-date"}:
            raise ValueError("UNSAFE_RESPONSE_HEADER")
        parsed=metadata(kind,heads,raw,scope["version"])
        if record.get("parsed")!=parsed:raise ValueError("PROVIDER_METADATA_SUBSTITUTED")
        bykind[kind]=parsed
    if set(bykind)!={"VERSIONING","LOCK_CONFIGURATION","HEAD","RETENTION"}:
        raise ValueError("PROVIDER_OPERATION_MISSING")
    head,ret=bykind["HEAD"],bykind["RETENTION"]
    if head["mode"]!=ret["mode"] or head["until"]!=ret["until"]:
        raise ValueError("PROVIDER_RETENTION_CONFLICT")
    if timeparse(head["until"])<timeparse(scope["minimum_retain_until"]):
        raise ValueError("RETENTION_BELOW_MINIMUM")
    return {"object_version":scope["version"],"mode":head["mode"],
            "retained_until_claim":head["until"],"provider_snapshot_sha256":sha(evidence)}
def verify_highwater(raw,config,packet,scope):
    if digest(raw)!=scope["highwater_raw_sha256"]:
        raise ValueError("HIGHWATER_RAW_PIN_CONFLICT")
    if config["expected_witness_head"]!=scope["witness_head_sha256"] or config["expected_witness_seq"]!=scope["witness_seq"]:
        raise ValueError("HIGHWATER_WITNESS_HEAD_CONFLICT")
    if packet["challenge"]["source_head_sha256"]!=scope["source_head_sha256"]:
        raise ValueError("HIGHWATER_SOURCE_HEAD_CONFLICT")
    result=check_highwater(raw,config,packet)
    return {"highwater_sha256":digest(raw),"witness_seq":result["witness_sequence"],
            "witness_head_sha256":result["witness_head_sha256"]}
def qualify(scope,provider_first,provider_second,highwater_raw,config,packet):
    validate_scope(scope)
    first=verify_snapshot(provider_first,scope)
    second=verify_snapshot(provider_second,scope)
    if first["mode"]!=second["mode"] or first["retained_until_claim"]!=second["retained_until_claim"]:
        raise ValueError("PROVIDER_VERSION_CHANGED_BETWEEN_WINDOWS")
    highwater=verify_highwater(highwater_raw,config,packet,scope)
    return {"schema":SCHEMA,"scope_sha256":sha(scope),
            "provider_snapshot_first_sha256":first["provider_snapshot_sha256"],
            "provider_snapshot_second_sha256":second["provider_snapshot_sha256"],
            "remote_highwater_sha256":highwater["highwater_sha256"],
            "expected_owner":scope["expected_owner"],"version":scope["version"],
            "retained_until_claim":first["retained_until_claim"],
            "witness_seq":highwater["witness_seq"],
            "witness_head_sha256":highwater["witness_head_sha256"]}
def init(path):
    db=sqlite3.connect(str(path),isolation_level=None,timeout=10)
    try:
        db.execute("PRAGMA journal_mode=WAL");db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS qualification (seq INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,previous_head TEXT NOT NULL,head TEXT UNIQUE NOT NULL,record TEXT NOT NULL)")
        db.commit()
    except Exception:db.rollback();raise
    finally:db.close()
def record(path,scope,first,second,raw,config,packet,nonce):
    if not isinstance(nonce,str) or not 16<=len(nonce)<=128:raise ValueError("FRESH_NONCE_REQUIRED")
    qualification=qualify(scope,first,second,raw,config,packet)
    init(path)
    db=sqlite3.connect(str(path),isolation_level=None,timeout=10)
    try:
        db.execute("PRAGMA busy_timeout=10000");db.execute("BEGIN IMMEDIATE")
        prev=db.execute("SELECT seq,head,record FROM qualification ORDER BY seq DESC LIMIT 1").fetchone()
        if db.execute("SELECT 1 FROM qualification WHERE nonce=?",(nonce,)).fetchone():
            raise ValueError("NONCE_REPLAY")
        if prev:
            old=json.loads(prev[2])["qualification"]
            if (old["scope_sha256"]!=qualification["scope_sha256"] or
                old["witness_seq"]>qualification["witness_seq"] or
                old["retained_until_claim"]>qualification["retained_until_claim"]):
                raise ValueError("HISTORICAL_ROLLBACK_OR_REPLACEMENT")
        seq=prev[0]+1 if prev else 1
        parent=prev[1] if prev else ZERO
        entry={"schema":SCHEMA,"sequence":seq,"nonce":nonce,
               "previous_head_sha256":parent,"qualification":qualification}
        head=sha(entry)
        db.execute("INSERT INTO qualification VALUES (?,?,?,?,?)",
                   (seq,nonce,parent,head,canon(entry).decode()))
        db.commit()
        return {**HOLD,"sequence":seq,"head_sha256":head,
                "metadata_consistent":True,
                "reasons":["PROVIDER_TLS_READBACK_NOT_PROVIDER_SIGNED_RECEIPT",
                           "SELF_PINNED_WITNESS_NOT_INDEPENDENT_CUSTODY",
                           "TWO_READBACKS_NOT_AUTHENTICATED_ELAPSED_TIME"]}
    except Exception:db.rollback();raise
    finally:db.close()
def audit(path,external_seq=None,external_head=None):
    db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,isolation_level=None)
    try:
        db.execute("PRAGMA query_only=ON");db.execute("BEGIN")
        rows=db.execute("SELECT seq,nonce,previous_head,head,record FROM qualification ORDER BY seq").fetchall()
        db.commit()
    finally:db.close()
    faults=[];prev=ZERO;nonces=set();older=None
    for index,(seq,nonce,parent,head,raw) in enumerate(rows,1):
        if index!=seq or parent!=prev or nonce in nonces:faults.append("CHAIN_GAP_OR_REPLAY")
        nonces.add(nonce)
        try:
            entry=json.loads(raw)
            if canon(entry).decode()!=raw or sha(entry)!=head:
                faults.append("MANIFEST_CHANGED")
            if entry["schema"]!=SCHEMA or entry["sequence"]!=seq or entry["nonce"]!=nonce or entry["previous_head_sha256"]!=parent:
                faults.append("ROW_HEADER_CHANGED")
            q=entry["qualification"]
            if older and (q["scope_sha256"]!=older["scope_sha256"] or
                          q["witness_seq"]<older["witness_seq"] or
                          q["retained_until_claim"]<older["retained_until_claim"]):
                faults.append("PROVIDER_OR_WITNESS_ROLLBACK")
            older=q
        except (KeyError,ValueError,TypeError):
            faults.append("RETAINED_QUALIFICATION_INVALID")
        prev=head
    if external_seq is not None or external_head is not None:
        if type(external_seq) is not int or external_seq<1 or not hex64(external_head):
            faults.append("EXTERNAL_PIN_INVALID")
        elif len(rows)<external_seq:faults.append("EXTERNAL_HIGHWATER_REMOVED")
        elif rows[external_seq-1][3]!=external_head:faults.append("EXTERNAL_HIGHWATER_REWRITTEN")
    faults+=["PROVIDER_AUTHORITY_NOT_INDEPENDENTLY_ATTESTED",
             "OBJECT_LOCK_RETENTION_NOT_PROVEN_BY_TLS_METADATA",
             "OPERATOR_CONTROLLED_PIN_CAN_ROLL_BACK"]
    return {**HOLD,"records":len(rows),"head_sha256":prev,"reasons":sorted(set(faults))}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="op",required=True)
    x=sub.add_parser("record")
    for field in ("db","scope","provider-first","provider-second","config","packet","highwater"):
        x.add_argument("--"+field,type=Path,required=True)
    x.add_argument("--nonce",required=True)
    a=sub.add_parser("audit");a.add_argument("--db",type=Path,required=True)
    a.add_argument("--external-seq",type=int);a.add_argument("--external-head")
    args=p.parse_args()
    try:
        if args.op=="record":
            data={k:json.loads(getattr(args,k.replace("-","_")).read_bytes()) for k in
                  ("scope","provider-first","provider-second","config","packet")}
            result=record(args.db,data["scope"],data["provider-first"],data["provider-second"],
                          args.highwater.read_bytes(),data["config"],data["packet"],args.nonce)
        else:result=audit(args.db,args.external_seq,args.external_head)
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error) as ex:
        result={**HOLD,"reasons":["REJECTED:"+type(ex).__name__+":"+str(ex)[:100]]}
    print(json.dumps(result,indent=2,sort_keys=True))
    return 1
if __name__=="__main__":raise SystemExit(main())
