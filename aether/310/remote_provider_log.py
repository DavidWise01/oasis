#!/usr/bin/env python3
"""AETHER-310-RS: bounded receipt/log/anchor acquisition and ancestry gating.

Read-only public HTTPS retrieval. Signed provider-log claims do not prove AWS
authorship, independently held keys, provider immutability or elapsed time.
"""
import argparse,base64,hashlib,json,sqlite3,sys
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"264"),str(ROOT/"294"),str(ROOT/"309"),str(ROOT/"292")]
from acquisition import acquire,validate_url
from live_provider_capture import observation
from signed_provider_receipt import check as check309,canon,sha,hex64
from attestation_audit import verify as ed_verify
SCHEMA="AETHER-310/remote-provider-log-v1"
LOG="AETHER-310/signed-provider-log-v1"
ANCHOR="AETHER-310/signed-custody-anchor-v1"
ZERO="0"*64
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
      "physical_qualification_percent":0,"provider_log_authenticity_verified":False,
      "independent_signing_key_custody_verified":False,
      "independent_highwater_custody_verified":False,
      "authenticated_elapsed_time_verified":False}
def digest(raw):return hashlib.sha256(raw).hexdigest()
def host(url):
    if not isinstance(url,str):raise ValueError("URL_INVALID")
    domain=urlsplit(url).hostname
    if not domain:raise ValueError("URL_HOST_MISSING")
    return validate_url(url,[domain])[0]
def canonical_remote(raw,expected_digest,kind):
    if len(raw)>65536 or digest(raw)!=expected_digest:
        raise ValueError("REMOTE_BYTES_PIN_CHANGED:"+kind)
    try:obj=json.loads(raw)
    except (UnicodeError,ValueError) as exc:raise ValueError("REMOTE_JSON_INVALID:"+kind) from exc
    if not isinstance(obj,dict) or canon(obj)!=raw:raise ValueError("REMOTE_NONCANONICAL:"+kind)
    return obj
def verify_signature(obj,key,kind):
    if not isinstance(obj.get("signature_b64"),str):raise ValueError("SIGNATURE_MISSING:"+kind)
    unsigned={k:v for k,v in obj.items() if k!="signature_b64"}
    if not ed_verify(key,unsigned,obj["signature_b64"]):
        raise ValueError("INVALID_SIGNATURE:"+kind)
def validate_plan(plan,pin,trust,receipt):
    fields={"schema","receipt_url","provider_log_url","remote_anchor_url",
            "receipt_sha256","provider_log_sha256","remote_anchor_sha256",
            "trust_sha256","source_graph_sha256","provider_log_key_pem",
            "remote_anchor_key_pem","provider_log_key_sha256","remote_anchor_key_sha256",
            "expected_anchor_sequence","expected_anchor_head_sha256"}
    if not isinstance(plan,dict) or set(plan)!=fields or plan["schema"]!="AETHER-310/plan-v1":
        raise ValueError("PLAN_SCHEMA_INVALID")
    if not hex64(pin) or sha(plan)!=pin or plan["trust_sha256"]!=sha(trust):
        raise ValueError("PLAN_PIN_OR_TRUST_CHANGED")
    if plan["source_graph_sha256"]!=trust["source_graph_sha256"]:
        raise ValueError("SOURCE_GRAPH_CHANGED")
    for key in ("receipt_sha256","provider_log_sha256","remote_anchor_sha256",
                "provider_log_key_sha256","remote_anchor_key_sha256","expected_anchor_head_sha256"):
        if not hex64(plan[key]):raise ValueError("DIGEST_PIN_INVALID:"+key)
    if (digest(canon(receipt))!=plan["receipt_sha256"] or
        digest(plan["provider_log_key_pem"].encode())!=plan["provider_log_key_sha256"] or
        digest(plan["remote_anchor_key_pem"].encode())!=plan["remote_anchor_key_sha256"]):
        raise ValueError("RECEIPT_OR_SIGNING_KEY_PIN_CHANGED")
    if type(plan["expected_anchor_sequence"]) is not int or plan["expected_anchor_sequence"]<1:
        raise ValueError("ANCHOR_SEQUENCE_INVALID")
    hosts=[host(plan[k]) for k in ("receipt_url","provider_log_url","remote_anchor_url")]
    if len(set(hosts))!=3:raise ValueError("SHARED_ENDPOINT_HOST")
    if len({plan["provider_log_key_pem"],plan["remote_anchor_key_pem"],
            trust["custodian_public_key_pem"]})!=3:
        raise ValueError("SAME_KEY_MULTIPLE_ROLES")
def compare_log(log,plan,receipt,scope,first,second):
    fields={"schema","service_controller_claim","source_head_sha256","object_version",
            "object_sha256","request_id_first","request_id_second",
            "readback_sha256_first","readback_sha256_second","signature_b64"}
    if set(log)!=fields or log["schema"]!=LOG:raise ValueError("PROVIDER_LOG_SCHEMA_INVALID")
    expected={"source_head_sha256":scope["source_head_sha256"],
              "object_version":scope["version"],"object_sha256":receipt["object_sha256"],
              "request_id_first":first["aws_request_id"],
              "request_id_second":second["aws_request_id"],
              "readback_sha256_first":sha(first),"readback_sha256_second":sha(second)}
    for k,v in expected.items():
        if log.get(k)!=v:raise ValueError("PROVIDER_LOG_BINDING_CHANGED:"+k)
    if not isinstance(log["service_controller_claim"],str) or not log["service_controller_claim"]:
        raise ValueError("PROVIDER_LOG_CONTROLLER_MISSING")
    verify_signature(log,plan["provider_log_key_pem"],"provider_log")
def compare_anchor(anchor,plan,log,receipt):
    fields={"schema","custodian_controller_claim","sequence","head_sha256",
            "provider_log_sha256","custodian_receipt_sha256","signature_b64"}
    if set(anchor)!=fields or anchor["schema"]!=ANCHOR:
        raise ValueError("REMOTE_ANCHOR_SCHEMA_INVALID")
    expected={"sequence":plan["expected_anchor_sequence"],
              "head_sha256":plan["expected_anchor_head_sha256"],
              "provider_log_sha256":sha(log),"custodian_receipt_sha256":sha(receipt)}
    for k,v in expected.items():
        if anchor.get(k)!=v:raise ValueError("ANCHOR_BINDING_CHANGED:"+k)
    if not isinstance(anchor["custodian_controller_claim"],str) or not anchor["custodian_controller_claim"]:
        raise ValueError("ANCHOR_CUSTODIAN_MISSING")
    verify_signature(anchor,plan["remote_anchor_key_pem"],"remote_anchor")
def validate_offline(plan,pin,scope,config,identity,first,second,trust,trust_pin,receipt,log,anchor):
    validate_plan(plan,pin,trust,receipt)
    check309(scope,config,identity,first,second,trust,trust_pin,receipt)
    if trust_pin!=plan["trust_sha256"]:raise ValueError("TRUST_PIN_CHANGED")
    compare_log(log,plan,receipt,scope,first,second)
    compare_anchor(anchor,plan,log,receipt)
    return {**HOLD,"signed_claims_consistent":True,
            "reasons":["SIGNED_PROVIDER_LOG_NOT_AWS_NATIVE_AUDIT_PROOF",
                       "THREE_HOSTS_NOT_INDEPENDENT_CONTROLLERS",
                       "REMOTE_ANCHOR_KEY_NOT_EXTERNALLY_ESTABLISHED"]}
def fetch(url,collector):
    raw,obs=observation(collector(url,[host(url)]),url)
    if not raw:raise ValueError("EMPTY_RESPONSE")
    return raw,obs
def open_db(path):
    db=sqlite3.connect(str(path),timeout=10,isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL");db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA busy_timeout=10000")
    return db
def init(path):
    db=open_db(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS window(seq INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,previous_head TEXT NOT NULL,head TEXT UNIQUE NOT NULL,plan_sha256 TEXT NOT NULL,manifest TEXT NOT NULL)")
        db.commit()
    except Exception:db.rollback();raise
    finally:db.close()
def capture(path,plan,pin,scope,config,identity,first,second,trust,trust_pin,receipt,nonce,collector=acquire):
    validate_plan(plan,pin,trust,receipt)
    if not isinstance(nonce,str) or not 16<=len(nonce)<=128:raise ValueError("CAPTURE_NONCE_INVALID")
    init(path);db=open_db(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        prior=db.execute("SELECT seq,head,plan_sha256 FROM window ORDER BY seq DESC LIMIT 1").fetchone()
        seq=prior[0]+1 if prior else 1
        if seq>2:raise ValueError("TWO_WINDOWS_ONLY")
        if prior and prior[2]!=pin:raise ValueError("PLAN_CHANGED")
        if db.execute("SELECT 1 FROM window WHERE nonce=?",(nonce,)).fetchone():
            raise ValueError("CAPTURE_NONCE_REPLAY")
        observations={};objects={}
        for kind,field,digest_field in (("receipt","receipt_url","receipt_sha256"),
                                        ("provider_log","provider_log_url","provider_log_sha256"),
                                        ("remote_anchor","remote_anchor_url","remote_anchor_sha256")):
            raw,obs=fetch(plan[field],collector)
            objects[kind]=canonical_remote(raw,plan[digest_field],kind)
            observations[kind]=obs
        if objects["receipt"]!=receipt:raise ValueError("CUSTODIAN_RECEIPT_SUBSTITUTED")
        validate_offline(plan,pin,scope,config,identity,first,second,trust,trust_pin,
                         receipt,objects["provider_log"],objects["remote_anchor"])
        manifest={"schema":SCHEMA,"sequence":seq,"nonce":nonce,
                  "previous_head_sha256":prior[1] if prior else ZERO,
                  "plan_sha256":pin,"receipt_sha256":sha(objects["receipt"]),
                  "provider_log_sha256":sha(objects["provider_log"]),
                  "remote_anchor_sha256":sha(objects["remote_anchor"]),
                  "observations":observations}
        head=sha(manifest)
        db.execute("INSERT INTO window VALUES (?,?,?,?,?,?)",
                   (seq,nonce,manifest["previous_head_sha256"],head,pin,canon(manifest).decode()))
        db.commit()
        return {**HOLD,"window_sequence":seq,"head_sha256":head,
                "remote_preimages_and_signed_claims_matched":True,
                "reasons":["NO_INDEPENDENT_PROOF_OF_PROVIDER_LOG_AUTHORSHIP",
                           "NO_INDEPENDENT_KEY_CUSTODY_ATTESTATION",
                           "NO_PROVIDER_NATIVE_IMMUTABILITY_PROOF"]}
    except Exception:db.rollback();raise
    finally:db.close()
def audit(path,plan,pin,scope,config,identity,first,second,trust,trust_pin,receipt,
          external_seq=None,external_head=None):
    validate_plan(plan,pin,trust,receipt)
    db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,isolation_level=None)
    try:
        db.execute("PRAGMA query_only=ON");db.execute("BEGIN")
        rows=db.execute("SELECT seq,nonce,previous_head,head,plan_sha256,manifest FROM window ORDER BY seq").fetchall()
        db.commit()
    finally:db.close()
    faults=[];parent=ZERO;seen=set()
    for index,(seq,nonce,previous,head,plan_pin,raw) in enumerate(rows,1):
        if seq!=index or previous!=parent or nonce in seen:faults.append("JOURNAL_CHAIN_INVALID")
        seen.add(nonce)
        try:
            m=json.loads(raw)
            if canon(m).decode()!=raw or sha(m)!=head or m["schema"]!=SCHEMA:
                faults.append("JOURNAL_HASH_INVALID")
            if (m["sequence"]!=seq or m["nonce"]!=nonce or
                m["previous_head_sha256"]!=previous or plan_pin!=pin or m["plan_sha256"]!=pin):
                faults.append("JOURNAL_BINDING_INVALID")
            if set(m["observations"])!={"receipt","provider_log","remote_anchor"}:
                raise ValueError("JOURNAL_OBSERVATIONS_MISSING")
            recovered={}
            for kind,field,digest_field in (("receipt","receipt_url","receipt_sha256"),
                                             ("provider_log","provider_log_url","provider_log_sha256"),
                                             ("remote_anchor","remote_anchor_url","remote_anchor_sha256")):
                rawbody,_=observation(m["observations"][kind],plan[field])
                recovered[kind]=canonical_remote(rawbody,plan[digest_field],kind)
                if sha(recovered[kind])!=m[kind+"_sha256"]:
                    faults.append("OBSERVED_BODY_MANIFEST_MISMATCH")
            if recovered["receipt"]!=receipt:raise ValueError("RECEIPT_CHANGED")
            validate_offline(plan,pin,scope,config,identity,first,second,trust,trust_pin,
                             receipt,recovered["provider_log"],recovered["remote_anchor"])
        except (ValueError,TypeError,KeyError,UnicodeError):
            faults.append("HISTORICAL_OBSERVATION_INVALID")
        parent=head
    if len(rows)>2:faults.append("TOO_MANY_WINDOWS")
    if external_seq is not None or external_head is not None:
        if type(external_seq) is not int or external_seq<1 or not hex64(external_head):
            faults.append("EXTERNAL_ANCHOR_FORMAT_INVALID")
        elif len(rows)<external_seq:faults.append("EXTERNAL_ANCHOR_REMOVED")
        elif rows[external_seq-1][3]!=external_head:faults.append("EXTERNAL_ANCHOR_CHANGED")
    faults+=["PROVIDER_LOG_AUTHORITY_UNVERIFIED",
             "SEPARATE_HOSTS_ARE_NOT_SEPARATE_OWNERS",
             "LOCAL_LOG_AND_PIN_CAN_ROLL_BACK",
             "INDEPENDENT_ELAPSED_TIME_UNVERIFIED"]
    return {**HOLD,"windows":len(rows),"head_sha256":parent,"reasons":sorted(set(faults))}
def main():
    p=argparse.ArgumentParser();subs=p.add_subparsers(dest="action",required=True)
    for name in ("capture","audit"):
        parser=subs.add_parser(name)
        parser.add_argument("--db",type=Path,required=True)
        for field in ("plan","scope","config","identity","first","second","trust","receipt"):
            parser.add_argument("--"+field,type=Path,required=True)
        parser.add_argument("--plan-sha256",required=True)
        parser.add_argument("--trust-sha256",required=True)
        if name=="capture":parser.add_argument("--nonce",required=True)
        else:parser.add_argument("--external-seq",type=int);parser.add_argument("--external-head")
    args=p.parse_args()
    try:
        data={field:json.loads(getattr(args,field).read_bytes()) for field in
              ("plan","scope","config","identity","first","second","trust","receipt")}
        prefix=(args.db,data["plan"],args.plan_sha256,*[data[k] for k in
             ("scope","config","identity","first","second","trust")],args.trust_sha256,data["receipt"])
        result=(capture(*prefix,args.nonce) if args.action=="capture" else audit(*prefix,args.external_seq,args.external_head))
    except (ValueError,KeyError,TypeError,OSError,sqlite3.Error) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:100]]}
    print(json.dumps(result,indent=2,sort_keys=True))
    return 1
if __name__=="__main__":raise SystemExit(main())
