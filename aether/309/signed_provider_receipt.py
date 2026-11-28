#!/usr/bin/env python3
"""AETHER-309-RS: signed S3 readback receipt with source ancestry separation.

No source here grants independent custody, external signing key ownership,
authenticated provider time, or physical authorization. HOLD is immutable.
"""
import argparse,base64,hashlib,json,sqlite3,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"308"),str(ROOT/"292")]
from provider_version_readback import verify_two_windows,validate_readback_config,sha,canon
from attestation_audit import verify as ed_verify
SCHEMA="AETHER-309/signed-provider-receipt-v1"
ZERO="0"*64
HOLD={"verdict":"REJECT_OR_UNVERIFIED","operational_authority":"HOLD",
      "physical_act_allowed":False,"physical_qualification_percent":0,
      "independent_external_custody_verified":False,
      "independent_credential_ancestry_verified":False,
      "authenticated_elapsed_time_verified":False,
      "provider_signed_receipt_verified":False}
def hex64(v):return isinstance(v,str) and len(v)==64 and all(c in "0123456789abcdef" for c in v)
def signed_body(obj,public_key,signature_name="signature_b64"):
    body={k:v for k,v in obj.items() if k!=signature_name}
    if not ed_verify(public_key,body,obj[signature_name]):
        raise ValueError("CUSTODIAN_SIGNATURE_INVALID")
def ancestry_check(graph):
    if not isinstance(graph,dict) or set(graph)!={"provider_root","custodian_root","clock_root","parents"}:
        raise ValueError("ANCESTRY_SCHEMA_INVALID")
    parents=graph["parents"]
    if not isinstance(parents,dict) or len(parents)>256:raise ValueError("ANCESTRY_GRAPH_INVALID")
    def reach(root):
        marked=set();active=set()
        def walk(node):
            if not isinstance(node,str) or not node or node not in parents:
                raise ValueError("ANCESTRY_NODE_UNKNOWN")
            if node in active:raise ValueError("ANCESTRY_CYCLE")
            if node in marked:return
            marked.add(node);active.add(node)
            rel=parents[node]
            if not isinstance(rel,list) or len(rel)>16:raise ValueError("ANCESTRY_FANOUT_INVALID")
            for n in rel:walk(n)
            active.remove(node)
        walk(root);return marked
    sets=[reach(graph[x]) for x in ("provider_root","custodian_root","clock_root")]
    if any(sets[i]&sets[j] for i,j in ((0,1),(0,2),(1,2))):
        raise ValueError("DECLARED_SHARED_ANCESTRY")
def validate_scope(trust,pin):
    if not isinstance(trust,dict) or set(trust)!={"schema","custodian_id","custodian_public_key_pem",
       "provider_account","source_graph","source_graph_sha256","provider_request_id_first",
       "provider_request_id_second","receipt_nonce","previous_receipt_sha256"}:
        raise ValueError("TRUST_SCHEMA_INVALID")
    if trust["schema"]!="AETHER-309/trust-plan-v1" or not hex64(pin) or sha(trust)!=pin:
        raise ValueError("TRUST_PIN_INVALID")
    if not hex64(trust["source_graph_sha256"]) or sha(trust["source_graph"])!=trust["source_graph_sha256"]:
        raise ValueError("GRAPH_PIN_INVALID")
    ancestry_check(trust["source_graph"])
    if not isinstance(trust["provider_account"],str) or not(trust["provider_account"].isascii()
        and len(trust["provider_account"])==12 and trust["provider_account"].isdigit()):
        raise ValueError("PROVIDER_ACCOUNT_INVALID")
    for name in ("provider_request_id_first","provider_request_id_second","receipt_nonce"):
        if not isinstance(trust[name],str) or not 16<=len(trust[name])<=128:
            raise ValueError("NONCE_OR_REQUEST_ID_INVALID")
    if trust["provider_request_id_first"]==trust["provider_request_id_second"]:
        raise ValueError("REPEATED_PROVIDER_REQUEST_ID")
    if not hex64(trust["previous_receipt_sha256"]):
        raise ValueError("RECEIPT_PREDECESSOR_INVALID")
    if not isinstance(trust["custodian_id"],str) or not trust["custodian_id"]:
        raise ValueError("CUSTODIAN_ID_INVALID")
def check(scope,config,identity,first,second,trust,pin,receipt):
    validate_readback_config(config,scope)
    validate_scope(trust,pin)
    checked=verify_two_windows(scope,config,identity,first,second)
    if config["expected_sts_caller_account"]!=trust["provider_account"]:
        raise ValueError("STS_CALLER_ACCOUNT_CONFLICT")
    if (first["aws_request_id"]!=trust["provider_request_id_first"] or
        second["aws_request_id"]!=trust["provider_request_id_second"]):
        raise ValueError("AWS_REQUEST_ID_DIVERGENCE")
    fields={"schema","custodian_id","trust_plan_sha256","scope_sha256","sts_evidence_sha256",
       "first_readback_sha256","second_readback_sha256","object_sha256","object_version",
       "object_length","source_head_sha256","provider_request_id_first",
       "provider_request_id_second","source_graph_sha256","receipt_nonce",
       "previous_receipt_sha256","signature_b64"}
    if not isinstance(receipt,dict) or set(receipt)!=fields or receipt["schema"]!=SCHEMA:
        raise ValueError("RECEIPT_SCHEMA_INVALID")
    expected={"custodian_id":trust["custodian_id"],"trust_plan_sha256":pin,
       "scope_sha256":sha(scope),"sts_evidence_sha256":sha(identity),
       "first_readback_sha256":sha(first),"second_readback_sha256":sha(second),
       "object_sha256":config["object_raw_sha256"],"object_version":scope["version"],
       "object_length":config["object_length"],"source_head_sha256":scope["source_head_sha256"],
       "provider_request_id_first":first["aws_request_id"],
       "provider_request_id_second":second["aws_request_id"],
       "source_graph_sha256":trust["source_graph_sha256"],
       "receipt_nonce":trust["receipt_nonce"],
       "previous_receipt_sha256":trust["previous_receipt_sha256"]}
    for field,value in expected.items():
        if receipt[field]!=value:raise ValueError("RECEIPT_BINDING_INVALID:"+field)
    signed_body(receipt,trust["custodian_public_key_pem"])
    return {**HOLD,"receipt_signature_valid":True,
            "provenance_claims_disjoint":True,
            "receipt_sha256":sha(receipt),"first_readback_sha256":checked["first_sha256"],
            "second_readback_sha256":checked["second_sha256"],
            "reasons":["SIGNED_RECEIPT_NOT_PROVIDER_ORIGIN_PROOF",
                       "ANCESTRY_GRAPH_ONLY_DECLARED_NOT_INDEPENDENT",
                       "NO_AUTHENTICATED_TIME_INTERVAL",
                       "REMOTE_CUSTODY_NOT_RETRIEVED"]}
def init(path):
    conn=sqlite3.connect(str(path),timeout=10,isolation_level=None)
    try:
        conn.execute("PRAGMA journal_mode=WAL");conn.execute("PRAGMA synchronous=FULL")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS receipt(seq INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,previous_head TEXT NOT NULL,head TEXT UNIQUE NOT NULL,entry TEXT NOT NULL)")
        conn.commit()
    except Exception:conn.rollback();raise
    finally:conn.close()
def append(path,scope,config,identity,first,second,trust,pin,receipt):
    result=check(scope,config,identity,first,second,trust,pin,receipt)
    init(path)
    conn=sqlite3.connect(str(path),timeout=10,isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        previous=conn.execute("SELECT seq,head,entry FROM receipt ORDER BY seq DESC LIMIT 1").fetchone()
        if conn.execute("SELECT 1 FROM receipt WHERE nonce=?",(receipt["receipt_nonce"],)).fetchone():
            raise ValueError("RECEIPT_NONCE_REPLAY")
        prev_receipt=sha(json.loads(previous[2])["receipt"]) if previous else ZERO
        if receipt["previous_receipt_sha256"]!=prev_receipt:
            raise ValueError("RECEIPT_CHAIN_PREDECESSOR_INVALID")
        if previous and json.loads(previous[2])["trust_plan_sha256"]!=pin:
            raise ValueError("TRUST_PLAN_CHANGED")
        seq=previous[0]+1 if previous else 1
        prev_head=previous[1] if previous else ZERO
        entry={"schema":SCHEMA,"sequence":seq,"previous_head_sha256":prev_head,
               "trust_plan_sha256":pin,"receipt":receipt,
               "first_readback_sha256":sha(first),"second_readback_sha256":sha(second)}
        head=sha(entry)
        conn.execute("INSERT INTO receipt VALUES (?,?,?,?,?)",
                     (seq,receipt["receipt_nonce"],prev_head,head,canon(entry).decode()))
        conn.commit()
        return {**result,"sequence":seq,"ledger_head_sha256":head}
    except Exception:conn.rollback();raise
    finally:conn.close()
def audit(path,external_seq=None,external_head=None):
    db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,isolation_level=None)
    try:
        db.execute("PRAGMA query_only=ON");db.execute("BEGIN")
        rows=list(db.execute("SELECT seq,nonce,previous_head,head,entry FROM receipt ORDER BY seq"))
        db.commit()
    finally:db.close()
    previous=ZERO;prev_receipt=ZERO;errors=[];nonces=set();plan=None
    for i,(seq,nonce,prior,head,raw) in enumerate(rows,1):
        if i!=seq or prior!=previous or nonce in nonces:errors.append("CHAIN_OR_NONCE_REPLAY")
        nonces.add(nonce)
        try:
            entry=json.loads(raw)
            if canon(entry).decode()!=raw or sha(entry)!=head:
                errors.append("HISTORICAL_ENTRY_CHANGED")
            rec=entry["receipt"]
            if (entry["schema"]!=SCHEMA or entry["sequence"]!=seq or
                entry["previous_head_sha256"]!=prior or rec["receipt_nonce"]!=nonce or
                rec["previous_receipt_sha256"]!=prev_receipt):
                errors.append("HISTORICAL_CHAIN_MISMATCH")
            if (entry["trust_plan_sha256"]!=rec["trust_plan_sha256"] or
                entry["first_readback_sha256"]!=rec["first_readback_sha256"] or
                entry["second_readback_sha256"]!=rec["second_readback_sha256"]):
                errors.append("HISTORICAL_BINDING_MISMATCH")
            if plan is not None and plan!=entry["trust_plan_sha256"]:
                errors.append("HISTORICAL_TRUST_PLAN_CHANGED")
            plan=entry["trust_plan_sha256"];prev_receipt=sha(rec)
        except (KeyError,TypeError,ValueError):
            errors.append("HISTORICAL_RECORD_INVALID")
        previous=head
    if external_seq is not None or external_head is not None:
        if type(external_seq) is not int or external_seq<1 or not hex64(external_head):
            errors.append("EXTERNAL_PIN_INVALID")
        elif len(rows)<external_seq:errors.append("EXTERNAL_HIGHWATER_REMOVED")
        elif rows[external_seq-1][3]!=external_head:errors.append("EXTERNAL_HIGHWATER_CHANGED")
    errors+=["NO_EXTERNALLY_AUTHENTICATED_KEY_OWNERSHIP",
             "NO_PROVIDER_SIGNED_RETENTION_EVIDENCE",
             "LOCAL_CHAIN_AND_PIN_CAN_ROLL_BACK"]
    return {**HOLD,"rows":len(rows),"head_sha256":previous,"reasons":sorted(set(errors))}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="op",required=True)
    for mode in ("append","audit"):
        a=sub.add_parser(mode);a.add_argument("--db",type=Path,required=True)
        if mode=="append":
            for name in ("scope","config","identity","first","second","trust","receipt"):
                a.add_argument("--"+name,type=Path,required=True)
            a.add_argument("--trust-sha256",required=True)
        else:a.add_argument("--external-seq",type=int);a.add_argument("--external-head")
    a=p.parse_args()
    try:
        if a.op=="append":
            sources={n:json.loads(getattr(a,n).read_bytes()) for n in
                     ("scope","config","identity","first","second","trust","receipt")}
            result=append(a.db,*[sources[n] for n in ("scope","config","identity","first","second","trust")],
                          a.trust_sha256,sources["receipt"])
        else:result=audit(a.db,a.external_seq,a.external_head)
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:100]]}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 1
if __name__=="__main__":raise SystemExit(main())
