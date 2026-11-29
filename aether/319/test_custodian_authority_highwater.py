import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"318"))
from test_provider_retention_authorization import AETHER318Tests
from custodian_authority_highwater import qualify,sha,sha_bytes,canonical,HOLD
def make_key():
    sk=Ed25519PrivateKey.generate()
    pem=sk.public_key().public_bytes(serialization.Encoding.PEM,
                              serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return sk,pem
def sign(key,body):
    value=dict(body)
    value["signature_b64"]=base64.b64encode(key.sign(canonical(value))).decode()
    return value
class Custodian319(unittest.TestCase):
    def setUp(self):
        f=AETHER318Tests();f.setUp()
        self.source_plan=f.plan
        self.source_record=f.record()
        self.author_sk,authkey=make_key()
        self.anchor_sk,anchorkey=make_key()
        self.history_sk,histkey=make_key()
        self.plan={"schema":"AETHER-319/plan-v1",
            "source_318_plan_sha256":sha(self.source_plan),
            "source_318_record_sha256":sha(self.source_record),
            "source_317_highwater_sha256":self.source_plan["source_317_highwater_sha256"],
            "custodian_account":self.source_plan["custodian_account_claim"],
            "custodian_authorizer_key_pem":authkey,
            "custodian_authorizer_key_sha256":sha_bytes(authkey.encode()),
            "external_anchor_key_pem":anchorkey,
            "external_anchor_key_sha256":sha_bytes(anchorkey.encode()),
            "history_key_pem":histkey,
            "history_key_sha256":sha_bytes(histkey.encode()),
            "source_roots":{"operator":"root-operator-319","provider":"root-aws-319",
                "custodian":"root-custodian-319","anchor":"root-anchor-319",
                "history":"root-history-319"},
            "expected_anchor_sequence":2,"expected_anchor_version":"archive-version-319",
            "expected_retention_until":"2030-01-01T00:00:00Z"}
        self.resign()
    def resign(self):
        self.pin=sha(self.plan)
        self.authorization=sign(self.author_sk,{
            "schema":"AETHER-319/custodian-authorization-v1",
            "account":self.plan["custodian_account"],
            "controller_claim":"custodian-controller-319",
            "source_head_sha256":self.plan["source_317_highwater_sha256"],
            "plan_sha256":self.pin,
            "authorized_bucket_owner":self.source_plan["expected_bucket_owner"],
            "authorized_versions":[[o["bucket"],o["key"],o["version"]] for o in self.source_plan["objects"]],
            "authorization_nonce":"authorization-nonce-319"})
        self.anchor=sign(self.anchor_sk,{
            "schema":"AETHER-319/remote-anchor-v1","sequence":2,
            "version":"archive-version-319",
            "source_head_sha256":self.plan["source_317_highwater_sha256"],
            "source_record_sha256":sha(self.source_record),
            "plan_sha256":self.pin,"retention_mode_claim":"COMPLIANCE",
            "retain_until_claim":"2032-01-01T00:00:00Z",
            "signer_controller_claim":"anchor-controller-319",
            "nonce":"anchor-nonce-319"})
        self.history=sign(self.history_sk,{
            "schema":"AETHER-319/management-event-correlation-v1",
            "plan_sha256":self.pin,"source_record_sha256":sha(self.source_record),
            "trail_name":self.source_plan["trail_name"],
            "window_start":self.source_plan["history_start"],
            "window_end":self.source_plan["history_end"],
            "events":[{**event,"selector_state_claim":"unknown"}
                      for event in self.source_record["management_events"]],
            "source_controller_claim":"management-records-319"})
    def check(self):
        return qualify(self.plan,self.pin,self.source_plan,self.source_record,
                       self.authorization,self.anchor,self.history)
    def test_signatures_match_still_hold(self):
        r=self.check();self.assertTrue(r["anchor_signature_matched"])
        self.assertFalse(r["independent_custodian_authorization_verified"])
    def test_retention_still_native_claim_only(self):
        r=self.check();self.assertTrue(r["native_retention_claims_consistent"])
        self.assertFalse(r["remote_immutability_verified"])
    def test_qualifies_empty_recent_management_events_as_unknown(self):
        r=self.check();self.assertEqual(r["recorded_management_events"],0)
        self.assertFalse(r["continuous_historical_coverage_verified"])
    def test_authorization_signature_corrupt(self):
        self.authorization["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"AUTHORIZATION_SIGNATURE_INVALID"):self.check()
    def test_anchor_signature_corrupt(self):
        self.anchor["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"ANCHOR_SIGNATURE_INVALID"):self.check()
    def test_history_signature_corrupt(self):
        self.history["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"HISTORY_SIGNATURE_INVALID"):self.check()
    def test_authorized_version_substituted(self):
        self.authorization["authorized_versions"][0][2]="other-version"
        with self.assertRaisesRegex(ValueError,"AUTHORIZATION_BINDING_CHANGED|AUTHORIZATION_SIGNATURE_INVALID"):
            self.check()
    def test_anchor_highwater_substituted(self):
        self.anchor["source_head_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"ANCHOR_SIGNATURE_INVALID"):self.check()
    def test_anchor_sequence_replay(self):
        self.anchor=sign(self.anchor_sk,{**{k:v for k,v in self.anchor.items() if k!="signature_b64"},
                   "sequence":1})
        with self.assertRaisesRegex(ValueError,"ANCHOR_HIGHWATER_OR_SOURCE_CHANGED"):self.check()
    def test_anchor_retention_downgrade(self):
        self.anchor=sign(self.anchor_sk,{**{k:v for k,v in self.anchor.items() if k!="signature_b64"},
                   "retention_mode_claim":"GOVERNANCE"})
        with self.assertRaisesRegex(ValueError,"ANCHOR_RETENTION_WEAKENED"):self.check()
    def test_source_record_tamper(self):
        self.source_record["retention_rows"][0]["mode"]="GOVERNANCE"
        with self.assertRaisesRegex(ValueError,"SOURCE_DIGEST_CHANGED"):self.check()
    def test_source_plan_tamper(self):
        self.source_plan["objects"][0]["version"]="another"
        with self.assertRaisesRegex(ValueError,"SOURCE_DIGEST_CHANGED"):self.check()
    def test_key_pin_changed(self):
        self.plan["history_key_sha256"]="f"*64;self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"KEY_PIN_INVALID:history"):self.check()
    def test_key_reused_roles(self):
        self.plan["history_key_pem"]=self.plan["external_anchor_key_pem"]
        self.plan["history_key_sha256"]=sha_bytes(self.plan["history_key_pem"].encode())
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"REUSED_SIGNING_KEY"):self.check()
    def test_shared_root_claim(self):
        self.plan["source_roots"]["anchor"]="root-custodian-319"
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"DECLARED_SHARED_ANCESTRY"):self.check()
    def test_wrong_custodian_account(self):
        self.plan["custodian_account"]="000000000000";self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_ACCOUNT_CHANGED"):self.check()
    def test_history_source_substitution(self):
        self.history=sign(self.history_sk,{**{k:v for k,v in self.history.items() if k!="signature_b64"},
                   "trail_name":"other-trail"})
        with self.assertRaisesRegex(ValueError,"HISTORY_SOURCE_CHANGED"):self.check()
    def test_event_mismatch_detected(self):
        event={"event_id":"evt-319","event_name":"UpdateTrail",
               "event_time":"2026-11-26T00:00:00Z","event_sha256":"a"*64}
        self.source_record["management_events"].append(event)
        self.plan["source_318_record_sha256"]=sha(self.source_record)
        self.resign()
        self.history=sign(self.history_sk,{**{k:v for k,v in self.history.items() if k!="signature_b64"},
                   "events":[{**event,"selector_state_claim":"unknown","event_sha256":"b"*64}]})
        with self.assertRaisesRegex(ValueError,"HISTORY_EVENT_BINDING_CHANGED"):self.check()
    def test_no_physical_act(self):
        r=self.check();self.assertEqual(r["physical_qualification_percent"],0)
        self.assertFalse(r["physical_act_allowed"])
if __name__=="__main__":unittest.main()
