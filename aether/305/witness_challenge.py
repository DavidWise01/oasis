#!/usr/bin/env python3
"""AETHER-305-RS: offline controller challenge/response with witnessed handoff.

All roots are caller-pinned. Signatures do not by themselves establish external
custody, independent operators, provider identity, or trusted elapsed time.
"""
import argparse,hashlib,json,sqlite3,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"292"))
from attestation_audit import verify as edverify
SCHEMA="AETHER-305/controller-witness-v1"
ZERO="0"*64
HOLD={"verdict":"REJECT_OR_UNVERIFIED","operational_authority":"HOLD",
      "physical_act_allowed":False,"physical_qualification_percent":0,
      "independent_controller_ownership_verified":False,
      "independent_witness_custody_verified":False,
      "external_highwater_verified":False}
def canon(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def sha(v):return hashlib.sha256(canon(v)).hexdigest()
def hex64(v):return isinstance(v,str) and len(v)==64 and all(c in "0123456789abcdef" for c in v)
def strict(obj,keys,msg):
    if not isinstance(obj,dict) or set(obj)!=keys:raise ValueError(msg)
def signed(body,field,key):
    unsigned={k:v for k,v in body.items() if k!=field}
    if not isinstance(body.get(field),str) or not edverify(key,unsigned,body[field]):
        raise ValueError("SIGNATURE_INVALID:"+field)
def validate_plan(plan,pin):
    strict(plan,{"schema","controller_id","witness_id","controller_pem","witness_pem",
                 "source_head_sha256","receipt_head_sha256","ancestry_claims"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-305/plan-v1" or not hex64(pin) or sha(plan)!=pin:
        raise ValueError("PLAN_PIN_INVALID")
    if not all(hex64(plan[k]) for k in ("source_head_sha256","receipt_head_sha256")):
        raise ValueError("SUBJECT_HASH_INVALID")
    if not all(isinstance(plan[k],str) and len(plan[k])>=5 for k in
               ("controller_id","witness_id","controller_pem","witness_pem")):
        raise ValueError("KEYS_OR_IDENTITIES_INVALID")
    if plan["controller_id"]==plan["witness_id"] or plan["controller_pem"]==plan["witness_pem"]:
        raise ValueError("SHARED_SIGNER")
    roots=plan["ancestry_claims"]
    strict(roots,{"controller_claim","witness_claim","source_claim"},"ANCESTRY_SCHEMA_INVALID")
    if not all(isinstance(v,str) and v for v in roots.values()) or len(set(roots.values()))!=3:
        raise ValueError("DECLARED_SHARED_ANCESTRY")
def validate_packet(packet,plan,expected_previous,used):
    strict(packet,{"schema","challenge","controller_response","witness_response"},"PACKET_SCHEMA_INVALID")
    if packet["schema"]!=SCHEMA:raise ValueError("PACKET_VERSION_INVALID")
    challenge=packet["challenge"]
    strict(challenge,{"schema","nonce","source_head_sha256","receipt_head_sha256",
                      "previous_challenge_sha256"},"CHALLENGE_SCHEMA_INVALID")
    if challenge["schema"]!="AETHER-305/challenge-v1":raise ValueError("CHALLENGE_VERSION_INVALID")
    nonce=challenge["nonce"]
    if not isinstance(nonce,str) or not 24<=len(nonce)<=128 or nonce in used:
        raise ValueError("CHALLENGE_NONCE_REPLAY_OR_INVALID")
    if challenge["source_head_sha256"]!=plan["source_head_sha256"] or challenge["receipt_head_sha256"]!=plan["receipt_head_sha256"]:
        raise ValueError("CHALLENGE_SUBJECT_CHANGED")
    if challenge["previous_challenge_sha256"]!=expected_previous:
        raise ValueError("CHALLENGE_PREDECESSOR_INVALID")
    cr=packet["controller_response"]
    strict(cr,{"schema","controller_id","challenge_sha256","signature_b64"},"CONTROLLER_RESPONSE_INVALID")
    if cr["schema"]!="AETHER-305/controller-response-v1" or cr["controller_id"]!=plan["controller_id"] or cr["challenge_sha256"]!=sha(challenge):
        raise ValueError("CONTROLLER_BINDING_INVALID")
    signed(cr,"signature_b64",plan["controller_pem"])
    wr=packet["witness_response"]
    strict(wr,{"schema","witness_id","challenge_sha256","controller_response_sha256",
               "source_head_sha256","signature_b64"},"WITNESS_RESPONSE_INVALID")
    if (wr["schema"]!="AETHER-305/witness-response-v1" or wr["witness_id"]!=plan["witness_id"]
        or wr["challenge_sha256"]!=sha(challenge)
        or wr["controller_response_sha256"]!=sha(cr)
        or wr["source_head_sha256"]!=plan["source_head_sha256"]):
        raise ValueError("WITNESS_BINDING_INVALID")
    signed(wr,"signature_b64",plan["witness_pem"])
    return sha(challenge)
def open_db(path):
    db=sqlite3.connect(str(path),timeout=10,isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL");db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA busy_timeout=10000")
    return db
def init(path):
    db=open_db(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS witness (seq INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,previous_head TEXT NOT NULL,head TEXT UNIQUE NOT NULL,plan_pin TEXT NOT NULL,packet_json TEXT NOT NULL)")
        db.commit()
    except Exception:db.rollback();raise
    finally:db.close()
def append(path,plan,pin,packet):
    validate_plan(plan,pin)
    init(path);db=open_db(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        rows=db.execute("SELECT seq,nonce,head,packet_json,plan_pin FROM witness ORDER BY seq").fetchall()
        if any(row[4]!=pin for row in rows):raise ValueError("PLAN_CHANGED")
        nonces={row[1] for row in rows}
        previous_challenge=sha(json.loads(rows[-1][3])["challenge"]) if rows else ZERO
        challenge_hash=validate_packet(packet,plan,previous_challenge,nonces)
        previous_head=rows[-1][2] if rows else ZERO
        seq=len(rows)+1
        manifest={"schema":SCHEMA,"seq":seq,"nonce":packet["challenge"]["nonce"],
                  "previous_head_sha256":previous_head,"plan_pin_sha256":pin,
                  "packet_sha256":sha(packet)}
        head=sha(manifest)
        db.execute("INSERT INTO witness VALUES (?,?,?,?,?,?)",
                   (seq,packet["challenge"]["nonce"],previous_head,head,pin,canon(packet).decode()))
        db.commit()
        return {**HOLD,"witness_sequence":seq,"head_sha256":head,
                "controller_signature_verified":True,"witness_signature_verified":True,
                "reasons":["CALLER_PINNED_KEYS_NOT_INDEPENDENT_OWNERSHIP",
                           "WITNESS_SIGNING_NOT_EXTERNAL_CUSTODY_PROOF"]}
    except Exception:db.rollback();raise
    finally:db.close()
def audit(path,plan,pin,external_seq=None,external_head=None):
    validate_plan(plan,pin)
    db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,isolation_level=None)
    try:
        db.execute("PRAGMA query_only=ON");db.execute("BEGIN")
        rows=db.execute("SELECT seq,nonce,previous_head,head,plan_pin,packet_json FROM witness ORDER BY seq").fetchall()
        db.commit()
    finally:db.close()
    faults=[];previous_head=ZERO;previous_challenge=ZERO;nonces=set()
    for index,(seq,nonce,parent,head,plan_pin,raw) in enumerate(rows,1):
        if index!=seq or parent!=previous_head or plan_pin!=pin:
            faults.append("LEDGER_HEADER_INVALID")
        try:
            packet=json.loads(raw)
            if canon(packet).decode()!=raw:raise ValueError("PACKET_NONCANONICAL")
            challenge_head=validate_packet(packet,plan,previous_challenge,nonces)
            if nonce!=packet["challenge"]["nonce"]:faults.append("ROW_NONCE_MISMATCH")
            manifest={"schema":SCHEMA,"seq":seq,"nonce":nonce,
                      "previous_head_sha256":parent,"plan_pin_sha256":plan_pin,
                      "packet_sha256":sha(packet)}
            if sha(manifest)!=head:faults.append("LEDGER_HEAD_CHANGED")
            previous_challenge=challenge_head
        except (ValueError,KeyError,TypeError,UnicodeError):
            faults.append("RETAINED_CHALLENGE_OR_SIGNATURE_INVALID")
        nonces.add(nonce);previous_head=head
    if external_seq is not None or external_head is not None:
        if type(external_seq) is not int or external_seq<1 or not hex64(external_head):
            faults.append("EXTERNAL_ANCHOR_FORMAT_INVALID")
        elif len(rows)<external_seq:faults.append("EXTERNAL_ANCHOR_REMOVED")
        elif rows[external_seq-1][3]!=external_head:faults.append("EXTERNAL_ANCHOR_CHANGED")
    faults+=["NO_INDEPENDENT_WITNESS_KEY_CONTROLLER_EVIDENCE",
             "NO_REMOTELY_RETRIEVED_CUSTODY_ACKNOWLEDGMENT",
             "LOCAL_LEDGER_AND_PIN_ROLLBACK_POSSIBLE"]
    return {**HOLD,"witness_rows":len(rows),"head_sha256":previous_head,
            "reasons":sorted(set(faults))}
def main():
    parser=argparse.ArgumentParser()
    subs=parser.add_subparsers(dest="op",required=True)
    for name in ("append","audit"):
        p=subs.add_parser(name)
        p.add_argument("--db",type=Path,required=True)
        p.add_argument("--plan",type=Path,required=True)
        p.add_argument("--pin",required=True)
        if name=="append":p.add_argument("--packet",type=Path,required=True)
        else:
            p.add_argument("--external-seq",type=int);p.add_argument("--external-head")
    args=parser.parse_args()
    try:
        plan=json.loads(args.plan.read_bytes())
        if args.op=="append":
            result=append(args.db,plan,args.pin,json.loads(args.packet.read_bytes()))
        else:result=audit(args.db,plan,args.pin,args.external_seq,args.external_head)
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error) as exc:
        result={**HOLD,"reasons":["REJECTED:"+type(exc).__name__+":"+str(exc)[:120]]}
    print(json.dumps(result,indent=2,sort_keys=True))
    return 1
if __name__=="__main__":raise SystemExit(main())
