#!/usr/bin/env python3
"""AETHER-306-RS: opt-in HTTPS challenge/witness/highwater exact-byte acquisition.

This is a bounded verification and local evidence journal, never proof of
independently administered roots, custody, or accurate time. Always HOLD.
"""
import argparse,hashlib,json,sqlite3,sys
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"264"),str(ROOT/"294"),str(ROOT/"305")]
from acquisition import acquire,validate_url
from live_provider_capture import observation
from witness_challenge import validate_plan,validate_packet,canon,sha,ZERO,signed,hex64
SCHEMA="AETHER-306/remote-witness-acquisition-v1"
HIGHWATER="AETHER-306/highwater-receipt-v1"
HOLD={"verdict":"REJECT_OR_UNVERIFIED","operational_authority":"HOLD",
      "physical_act_allowed":False,"physical_qualification_percent":0,
      "independent_controller_ownership_verified":False,
      "independent_witness_custody_verified":False,
      "independent_highwater_custody_verified":False,
      "authenticated_elapsed_time_verified":False}
def host(url):
    if not isinstance(url,str):raise ValueError("ENDPOINT_URL_INVALID")
    name=urlsplit(url).hostname
    if not name:raise ValueError("ENDPOINT_HOST_MISSING")
    return validate_url(url,[name])[0]
def digest(raw):return hashlib.sha256(raw).hexdigest()
def validate_config(config,pin,plan,packet):
    fields={"schema","controller_url","witness_url","highwater_url",
            "plan_sha256","packet_sha256","highwater_key","highwater_key_sha256",
            "highwater_receipt_sha256","expected_witness_seq","expected_witness_head"}
    if not isinstance(config,dict) or set(config)!=fields or config["schema"]!="AETHER-306/config-v1":
        raise ValueError("CONFIG_SCHEMA_INVALID")
    if not hex64(pin) or sha(config)!=pin or config["plan_sha256"]!=sha(plan) or config["packet_sha256"]!=sha(packet):
        raise ValueError("CONFIG_OR_SOURCE_PIN_INVALID")
    for k in ("highwater_key_sha256","highwater_receipt_sha256","expected_witness_head"):
        if not hex64(config[k]):raise ValueError("SOURCE_DIGEST_INVALID")
    if type(config["expected_witness_seq"]) is not int or config["expected_witness_seq"]<1:
        raise ValueError("EXPECTED_WITNESS_SEQUENCE_INVALID")
    key=config["highwater_key"]
    if not isinstance(key,dict) or set(key)!={"controller_id","public_key_pem"} or sha(key)!=config["highwater_key_sha256"]:
        raise ValueError("HIGHWATER_KEY_PIN_INVALID")
    validate_plan(plan,config["plan_sha256"])
    # The packet is verified independently with the original AETHER-305 protocol.
    validate_packet(packet,plan,packet["challenge"]["previous_challenge_sha256"],set())
    allhosts=[host(config[k]) for k in ("controller_url","witness_url","highwater_url")]
    if len(set(allhosts))!=3:raise ValueError("SHARED_HOST_ANCESTRY_RISK")
def check_highwater(raw,config,packet):
    if digest(raw)!=config["highwater_receipt_sha256"]:raise ValueError("REMOTE_HIGHWATER_RAW_CHANGED")
    try:claim=json.loads(raw)
    except (UnicodeError,ValueError) as exc:raise ValueError("HIGHWATER_JSON_INVALID") from exc
    fields={"schema","controller_id","witness_sequence","witness_head_sha256",
            "packet_sha256","challenge_nonce","source_head_sha256",
            "receipt_nonce","signature_b64"}
    if not isinstance(claim,dict) or set(claim)!=fields or canon(claim)!=raw or claim["schema"]!=HIGHWATER:
        raise ValueError("HIGHWATER_SCHEMA_INVALID")
    expected={"controller_id":config["highwater_key"]["controller_id"],
              "witness_sequence":config["expected_witness_seq"],
              "witness_head_sha256":config["expected_witness_head"],
              "packet_sha256":sha(packet),
              "challenge_nonce":packet["challenge"]["nonce"],
              "source_head_sha256":packet["challenge"]["source_head_sha256"]}
    for k,v in expected.items():
        if claim[k]!=v:raise ValueError("HIGHWATER_BINDING_CONFLICT:"+k)
    if not isinstance(claim["receipt_nonce"],str) or not 16<=len(claim["receipt_nonce"])<=128:
        raise ValueError("HIGHWATER_NONCE_INVALID")
    signed(claim,"signature_b64",config["highwater_key"]["public_key_pem"])
    return claim
def fetch(url,collector):
    raw,obs=observation(collector(url,[host(url)]),url)
    if not raw:raise ValueError("EMPTY_REMOTE_RESPONSE")
    return raw,obs
def check_component(raw,expected,kind):
    if raw!=canon(expected):raise ValueError("REMOTE_PREIMAGE_CHANGED:"+kind)
    return digest(raw)
def init(path):
    db=sqlite3.connect(str(path),timeout=10,isolation_level=None)
    try:
        db.execute("PRAGMA journal_mode=WAL");db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS readback(seq INTEGER PRIMARY KEY,nonce TEXT UNIQUE NOT NULL,previous_head TEXT NOT NULL,head TEXT UNIQUE NOT NULL,config_pin TEXT NOT NULL,manifest TEXT NOT NULL)")
        db.commit()
    except Exception:db.rollback();raise
    finally:db.close()
def capture(path,config,pin,plan,packet,nonce,collector=acquire):
    validate_config(config,pin,plan,packet)
    if not isinstance(nonce,str) or not 16<=len(nonce)<=128:
        raise ValueError("WINDOW_NONCE_INVALID")
    init(path)
    db=sqlite3.connect(str(path),isolation_level=None,timeout=10)
    try:
        db.execute("PRAGMA busy_timeout=10000");db.execute("BEGIN IMMEDIATE")
        previous=db.execute("SELECT seq,head,config_pin FROM readback ORDER BY seq DESC LIMIT 1").fetchone()
        seq=previous[0]+1 if previous else 1
        if seq>2:raise ValueError("TWO_OBSERVATION_WINDOWS_ONLY")
        if previous and previous[2]!=pin:raise ValueError("CONFIG_CHANGED_BETWEEN_WINDOWS")
        if db.execute("SELECT 1 FROM readback WHERE nonce=?",(nonce,)).fetchone():
            raise ValueError("WINDOW_NONCE_REPLAY")
        records={}
        for kind,field,obj in (("controller","controller_url",packet["controller_response"]),
                               ("witness","witness_url",packet["witness_response"])):
            raw,obs=fetch(config[field],collector)
            records[kind]={"observation":obs,"raw_sha256":check_component(raw,obj,kind)}
        raw,obs=fetch(config["highwater_url"],collector)
        highwater=check_highwater(raw,config,packet)
        records["highwater"]={"observation":obs,"raw_sha256":digest(raw)}
        manifest={"schema":SCHEMA,"seq":seq,"nonce":nonce,"previous_head_sha256":previous[1] if previous else ZERO,
                  "config_sha256":pin,"plan_sha256":sha(plan),"packet_sha256":sha(packet),
                  "highwater_receipt_nonce":highwater["receipt_nonce"],"records":records}
        head=sha(manifest)
        db.execute("INSERT INTO readback VALUES (?,?,?,?,?,?)",
                   (seq,nonce,manifest["previous_head_sha256"],head,pin,canon(manifest).decode()))
        db.commit()
        return {**HOLD,"window_sequence":seq,"head_sha256":head,
                "remote_preimages_and_signatures_matched":True,
                "reasons":["OPERATOR_PINNED_HIGHWATER_KEY_NOT_INDEPENDENT_CUSTODY",
                           "REMOTE_HOSTNAMES_NOT_INDEPENDENT_OPERATORS",
                           "NO_TRUSTED_TIME_INTERVAL"]}
    except Exception:db.rollback();raise
    finally:db.close()
def audit(path,config,pin,plan,packet,external_seq=None,external_head=None):
    validate_config(config,pin,plan,packet)
    db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,isolation_level=None)
    try:
        db.execute("PRAGMA query_only=ON");db.execute("BEGIN")
        rows=db.execute("SELECT seq,nonce,previous_head,head,config_pin,manifest FROM readback ORDER BY seq").fetchall()
        db.commit()
    finally:db.close()
    faults=[];prior=ZERO;seen=set()
    for index,(seq,nonce,parent,head,pinrow,raw) in enumerate(rows,1):
        if seq!=index or parent!=prior or nonce in seen:faults.append("JOURNAL_CHAIN_INVALID")
        seen.add(nonce)
        try:
            m=json.loads(raw)
            if canon(m).decode()!=raw or sha(m)!=head:
                faults.append("JOURNAL_HASH_INVALID")
            if (m["schema"]!=SCHEMA or m["seq"]!=seq or m["nonce"]!=nonce or
                m["previous_head_sha256"]!=parent or m["config_sha256"]!=pinrow
                or pinrow!=pin or m["plan_sha256"]!=sha(plan) or m["packet_sha256"]!=sha(packet)):
                faults.append("JOURNAL_HEADER_INVALID")
            if set(m["records"])!={"controller","witness","highwater"}:raise ValueError("RECORD_SET_INVALID")
            for kind,field,obj in (("controller","controller_url",packet["controller_response"]),
                                   ("witness","witness_url",packet["witness_response"])):
                rawbody,_=observation(m["records"][kind]["observation"],config[field])
                if check_component(rawbody,obj,kind)!=m["records"][kind]["raw_sha256"]:
                    faults.append("RETAINED_BODY_HASH_INVALID")
            rawbody,_=observation(m["records"]["highwater"]["observation"],config["highwater_url"])
            receipt=check_highwater(rawbody,config,packet)
            if digest(rawbody)!=m["records"]["highwater"]["raw_sha256"] or receipt["receipt_nonce"]!=m["highwater_receipt_nonce"]:
                faults.append("RETAINED_HIGHWATER_INVALID")
        except (ValueError,KeyError,TypeError,UnicodeError):
            faults.append("RETAINED_OBSERVATION_INVALID")
        prior=head
    if len(rows)>2:faults.append("TOO_MANY_WINDOWS")
    if external_seq is not None or external_head is not None:
        if type(external_seq) is not int or external_seq<1 or not hex64(external_head):
            faults.append("EXTERNAL_ANCHOR_FORMAT_INVALID")
        elif len(rows)<external_seq:faults.append("EXTERNAL_ANCHOR_REMOVED")
        elif rows[external_seq-1][3]!=external_head:faults.append("EXTERNAL_ANCHOR_CHANGED")
    faults+=["INDEPENDENT_OPERATOR_CONTROL_NOT_ATTESTED",
             "SIGNED_REMOTE_HIGHWATER_NOT_EXTERNAL_IMMUTABLE_CUSTODY",
             "EXTERNAL_ANCHOR_MUST_BE_OUT_OF_BAND",
             "NO_VERIFIED_ELAPSED_TIME"]
    return {**HOLD,"windows":len(rows),"head_sha256":prior,"reasons":sorted(set(faults))}
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="op",required=True)
    for name in ("capture","audit"):
        s=sub.add_parser(name)
        for field in ("db","config","plan","packet"):s.add_argument("--"+field,type=Path,required=True)
        s.add_argument("--config-sha256",required=True)
        if name=="capture":s.add_argument("--nonce",required=True)
        else:s.add_argument("--external-seq",type=int);s.add_argument("--external-head")
    a=p.parse_args()
    try:
        files={key:json.loads(getattr(a,key).read_bytes()) for key in ("config","plan","packet")}
        if a.op=="capture":
            result=capture(a.db,files["config"],a.config_sha256,files["plan"],files["packet"],a.nonce)
        else:
            result=audit(a.db,files["config"],a.config_sha256,files["plan"],files["packet"],a.external_seq,a.external_head)
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error) as err:
        result={**HOLD,"reasons":["REJECTED:"+type(err).__name__+":"+str(err)[:120]]}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 1
if __name__=="__main__":raise SystemExit(main())
