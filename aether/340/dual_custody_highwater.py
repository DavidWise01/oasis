#!/usr/bin/env python3
"""AETHER-340-RS: dual-custodian signed prior/new high-water claims.

Checks cryptographic and structural consistency, not independence of key
custody, timestamp authentication, legal ownership or AWS key provenance.
"""
import argparse,base64,json,re,sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"339"))
from rotated_key_custody import verify as verify339,qualify as qualify339,sha,rawsha,time
HOLD={"operational_authority":"HOLD","physical_act_allowed":False,
 "physical_qualification_percent":0,"two_custodian_signatures_consistent":False,
 "prior_highwater_receipts_consistent":False,"independent_custody_verified":False,
 "independent_administrator_verified":False,
 "aws_key_origin_independently_authenticated":False,
 "externally_authenticated_time_verified":False,
 "beneficial_controller_separation_verified":False}
def fail(s):raise ValueError(s)
def strict(v,keys,s):
    if not isinstance(v,dict) or set(v)!=set(keys):fail(s)
def decode(x):
    try:return base64.b64decode(x,validate=True)
    except (TypeError,ValueError) as e:raise ValueError("BASE64_INVALID") from e
def public_key(pem):
    try:pub=serialization.load_pem_public_key(pem.encode())
    except (TypeError,ValueError,AttributeError) as e:raise ValueError("PUBLIC_KEY_INVALID") from e
    if not isinstance(pub,Ed25519PublicKey):fail("PUBLIC_KEY_NOT_ED25519")
    return pub
def signed_receipt(receipt,pem):
    strict(receipt,{"schema","custodian_id","controller_claim","domain_claim",
        "sequence","previous_receipt_sha256","prior339_sha256",
        "checkpoint339_sha256","capture338_sha256","rotation_manifest_sha256",
        "observed_utc_claim","nonce_b64","signature_b64"},"RECEIPT_SCHEMA_INVALID")
    if receipt["schema"]!="AETHER-340/signed-custody-receipt-v1":fail("RECEIPT_VERSION_INVALID")
    if len(decode(receipt["nonce_b64"]))!=32:fail("NONCE_LENGTH_INVALID")
    signature=decode(receipt["signature_b64"])
    if len(signature)!=64:fail("SIGNATURE_LENGTH_INVALID")
    body={k:v for k,v in receipt.items() if k!="signature_b64"}
    from rotated_key_custody import canon
    try:public_key(pem).verify(signature,canon(body))
    except InvalidSignature as e:raise ValueError("RECEIPT_SIGNATURE_INVALID") from e
def verify(plan,pin,p339,p338,c338,manifest,prior,checkpoint,receipts,external_pin):
    strict(plan,{"schema","source339_plan_sha256","source338_plan_sha256",
        "source338_capture_sha256","rotation_manifest_sha256",
        "prior339_sha256","checkpoint339_sha256","custodians",
        "minimum_receipt_sequence"},"PLAN_SCHEMA_INVALID")
    if plan["schema"]!="AETHER-340/plan-v1" or sha(plan)!=pin:fail("PLAN_PIN_CHANGED")
    for name,obj in (("source339_plan_sha256",p339),
        ("source338_plan_sha256",p338),("source338_capture_sha256",c338),
        ("rotation_manifest_sha256",manifest),("prior339_sha256",prior),
        ("checkpoint339_sha256",checkpoint)):
        if plan[name]!=sha(obj):fail("FROZEN_SOURCE_CHANGED:"+name)
    if external_pin!=sha(prior):fail("EXTERNAL_PRIOR_CHANGED")
    earlier=verify339(p339,sha(p339),p338,c338,manifest,prior,checkpoint,external_pin)
    if earlier["rotation_windows_consistent"] is not True:fail("SOURCE339_REJECTED")
    participants=plan["custodians"]
    if not isinstance(participants,list) or len(participants)!=2 or not isinstance(receipts,list) or len(receipts)!=2:
        fail("TWO_CUSTODIANS_REQUIRED")
    ids=set();keys=set();controllers=set();domains=set();nonces=set()
    for i,(t,r) in enumerate(zip(participants,receipts)):
        strict(t,{"custodian_id","controller_claim","domain_claim",
                  "public_key_pem","public_key_sha256"},"CUSTODIAN_SCHEMA_INVALID")
        for name in ("custodian_id","controller_claim","domain_claim"):
            if not isinstance(t[name],str) or not re.fullmatch(r"[A-Za-z0-9._:-]{4,128}",t[name]):
                fail("CUSTODIAN_ID_INVALID")
        if (not isinstance(t["public_key_pem"],str) or
            rawsha(t["public_key_pem"].encode())!=t["public_key_sha256"]):
            fail("CUSTODIAN_KEY_PIN_CHANGED")
        public_key(t["public_key_pem"])
        for value,seen,reason in ((t["custodian_id"],ids,"CUSTODIAN_ID_REUSED"),
            (t["controller_claim"],controllers,"CONTROLLER_CLAIM_REUSED"),
            (t["domain_claim"],domains,"DOMAIN_CLAIM_REUSED"),
            (t["public_key_sha256"],keys,"CUSTODIAN_KEY_REUSED")):
            if value in seen:fail(reason)
            seen.add(value)
        if t["public_key_sha256"]==p339["witness_public_key_sha256"]:
            fail("SOURCE339_WITNESS_KEY_REUSED")
        signed_receipt(r,t["public_key_pem"])
        if (r["custodian_id"],r["controller_claim"],r["domain_claim"])!=(
            t["custodian_id"],t["controller_claim"],t["domain_claim"]):
            fail("CUSTODIAN_CLAIM_CHANGED")
        if (r["prior339_sha256"]!=sha(prior) or
            r["checkpoint339_sha256"]!=sha(checkpoint) or
            r["capture338_sha256"]!=sha(c338) or
            r["rotation_manifest_sha256"]!=sha(manifest)):
            fail("RECEIPT_SOURCE_BINDING_CHANGED")
        if (type(r["sequence"]) is not int or
            r["sequence"]!=plan["minimum_receipt_sequence"]+i or
            r["sequence"]<=checkpoint["sequence"]):
            fail("CUSTODY_SEQUENCE_ROLLBACK_OR_GAP")
        expected_previous=sha(prior) if i==0 else sha(receipts[i-1])
        if r["previous_receipt_sha256"]!=expected_previous:fail("RECEIPT_PREDECESSOR_CHANGED")
        nonce=decode(r["nonce_b64"])
        if nonce in nonces:fail("NONCE_REPLAY")
        nonces.add(nonce)
        if time(r["observed_utc_claim"])<time(checkpoint["highwater_utc_claim"]):
            fail("CUSTODY_TIME_CLAIM_BACKWARD")
        if i and time(r["observed_utc_claim"])<time(receipts[i-1]["observed_utc_claim"]):
            fail("CUSTODIAN_TIME_CLAIM_BACKWARD")
    return {**HOLD,"two_custodian_signatures_consistent":True,
        "prior_highwater_receipts_consistent":True,
        "custody_receipt_head_sha256":sha(receipts[-1]),
        "reasons":["TWO_DECLARED_CONTROLLERS_MAY_HAVE_ONE_BENEFICIAL_OWNER",
            "SEPARATE_SIGNING_KEYS_DO_NOT_PROVE_INDEPENDENT_PRIVATE_KEY_CUSTODY",
            "SAVED_SIGNATURES_AND_TIMES_ARE_NOT_INDEPENDENT_PROVIDER_ATTESTATIONS",
            "EXTERNAL_PRIOR_PIN_MAY_BE_SUPPLIED_BY_THE_SAME_CONTROLLER"]}
def qualify(plan,pin,p339,p338,c338,manifest,prior,checkpoint,receipts,external_pin,
            bundle,archive,p337):
    source=qualify339(p339,sha(p339),p338,c338,manifest,prior,checkpoint,
                      external_pin,bundle,archive,p337)
    if source["frozen_338_requalified"] is not True:fail("FROZEN_339_CHAIN_FAILED")
    result=verify(plan,pin,p339,p338,c338,manifest,prior,checkpoint,receipts,external_pin)
    return {**result,"frozen_339_requalified":True}
def main():
    p=argparse.ArgumentParser()
    for name in ("plan340","plan339","plan338","capture338","rotation339",
                 "prior339","checkpoint339","receipts340","bundle312","archive336","plan337"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--external-prior-sha256",required=True)
    a=p.parse_args()
    try:
        def read(n):return json.loads(getattr(a,n.replace("-","_")).read_bytes())
        x=[read(n) for n in ("plan340","plan339","plan338","capture338","rotation339",
                 "prior339","checkpoint339","receipts340")]
        out=qualify(*x[:1],a.plan_sha256,*x[1:],a.external_prior_sha256,
                    read("bundle312"),read("archive336"),read("plan337"))
    except (OSError,ValueError,TypeError,KeyError,ImportError) as e:
        out={**HOLD,"reasons":["REJECTED:"+type(e).__name__+":"+str(e)[:160]]}
    print(json.dumps(out,indent=2,sort_keys=True));return 1
if __name__=="__main__":raise SystemExit(main())
