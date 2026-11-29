import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"333"))
from test_signed_challenge_issuance import SignedIssuer333
from preissuance_transport import check,sha,canon
def pub(k):return k.public_key().public_bytes(serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo).decode()
def sign(k,body):
    return {**body,"signature_b64":base64.b64encode(k.sign(canon(body))).decode()}
class Preissuance334(unittest.TestCase):
    def setUp(self):
        f=SignedIssuer333();f.setUp();self.f=f
        self.transkeys=[Ed25519PrivateKey.generate() for _ in range(2)]
        keys=[pub(k) for k in self.transkeys]
        self.plan={"schema":"AETHER-334/plan-v1",
            "source333_plan_sha256":sha(f.plan),"source333_issue_sha256":sha(f.issue),
            "source332_plan_sha256":sha(f.f.plan),
            "source332_responses_sha256":sha(f.f.responses),
            "source330_capture_sha256":sha(f.f.c330),
            "prior_checkpoint_sha256":sha(f.prior),
            "registration_key_pem":f.plan["issuer_key_pem"],
            "registration_key_sha256":sha(f.plan["issuer_key_pem"]),
            "transport_key_pems":keys,"transport_key_sha256s":[sha(k) for k in keys],
            "expected_registration_sequence":10,"expected_receipt_sequences":[11,12]}
        self.pin=sha(self.plan)
        self.registration=sign(f.issuer,{
            "schema":"AETHER-334/signed-registration-v1",
            "challenge_id":f.issue["challenge_id"],
            "issuer_nonce_b64":f.issue["issuer_nonce_b64"],
            "challenge_batch_sha256":f.f.plan["challenge_batch_sha256"],
            "source330_capture_sha256":sha(f.f.c330),
            "prior_checkpoint_sha256":sha(f.prior),
            "issued_utc_claim":f.issue["issued_utc_claim"],
            "expires_utc_claim":f.issue["expires_utc_claim"],
            "sequence":10,"registration_utc_claim":"2026-11-28T01:01:00Z",
            "response_hashes_sha256":sha(f.f.responses["signed_responses"])})
        self.transport=[];previous=sha(self.registration)
        for i in range(2):
            row=sign(self.transkeys[i],{
                "schema":"AETHER-334/signed-transport-v1",
                "challenge_id":f.issue["challenge_id"],
                "account":f.f.targets[i]["account"],
                "response_sha256":sha(f.f.responses["signed_responses"][i]),
                "registration_sha256":sha(self.registration),
                "previous_transport_sha256":previous,
                "transport_sequence":11+i,
                "observed_utc_claim":f"2026-11-28T01:0{i+2}:00Z",
                "storage_version_claim":"immutable-version-334-"+str(i)})
            self.transport.append(row);previous=sha(row)
    def check(self):
        f=self.f
        return check(self.plan,self.pin,f.plan,f.issue,f.f.plan,
                     f.f.responses,f.f.c330,f.prior,self.registration,self.transport)
    def resign_registration(self,**changes):
        body={k:v for k,v in self.registration.items() if k!="signature_b64"}
        body.update(changes);self.registration=sign(self.f.issuer,body)
    def resign_transport(self,i,**changes):
        body={k:v for k,v in self.transport[i].items() if k!="signature_b64"}
        body.update(changes);self.transport[i]=sign(self.transkeys[i],body)
    def test_signed_registration_and_transport(self):
        r=self.check();self.assertTrue(r["pre_issuance_and_transport_claims_correlate"])
    def test_governance_remains_hold(self):
        r=self.check()
        self.assertFalse(r["trusted_chronology_verified"])
        self.assertFalse(r["physical_act_allowed"])
    def test_registration_signature_corrupt(self):
        self.registration["signature_b64"]=base64.b64encode(b"x"*64).decode()
        with self.assertRaisesRegex(ValueError,"REGISTRATION_SIGNATURE_INVALID"):self.check()
    def test_registration_before_issue(self):
        self.resign_registration(registration_utc_claim="2026-11-28T00:59:00Z")
        with self.assertRaisesRegex(ValueError,"REGISTRATION_OUTSIDE_WINDOW"):self.check()
    def test_registration_after_expiry(self):
        self.resign_registration(registration_utc_claim="2026-11-28T01:05:00Z")
        with self.assertRaisesRegex(ValueError,"REGISTRATION_OUTSIDE_WINDOW"):self.check()
    def test_replay_id(self):
        self.resign_registration(challenge_id="old-issue-000000")
        with self.assertRaisesRegex(ValueError,"REGISTRATION_ANCESTRY_CHANGED"):self.check()
    def test_response_digest_substituted(self):
        self.resign_registration(response_hashes_sha256="f"*64)
        with self.assertRaisesRegex(ValueError,"REGISTRATION_ANCESTRY_CHANGED"):self.check()
    def test_transport_body_edited(self):
        self.transport[1]["account"]="000000000000"
        with self.assertRaisesRegex(ValueError,"TRANSPORT_1_SIGNATURE_INVALID"):self.check()
    def test_transport_swapped(self):
        self.transport.reverse()
        with self.assertRaisesRegex(ValueError,"TRANSPORT_0_SIGNATURE_INVALID"):self.check()
    def test_transport_expired(self):
        self.resign_transport(1,observed_utc_claim="2026-11-28T01:05:00Z")
        with self.assertRaisesRegex(ValueError,"TRANSPORT_ORDER_OR_EXPIRY_CLAIM_CHANGED"):self.check()
    def test_transport_backwards(self):
        self.resign_transport(1,observed_utc_claim="2026-11-28T01:01:00Z")
        with self.assertRaisesRegex(ValueError,"TRANSPORT_ORDER_OR_EXPIRY_CLAIM_CHANGED"):self.check()
    def test_transport_predecessor_fork(self):
        self.resign_transport(1,previous_transport_sha256="f"*64)
        with self.assertRaisesRegex(ValueError,"TRANSPORT_ANCESTRY_OR_REPLAY_CHANGED:1"):self.check()
    def test_transport_no_version(self):
        self.resign_transport(0,storage_version_claim="null")
        with self.assertRaisesRegex(ValueError,"VERSIONED_STORAGE_CLAIM_MISSING"):self.check()
    def test_transporter_key_reused(self):
        self.plan["transport_key_pems"][1]=self.plan["transport_key_pems"][0]
        self.plan["transport_key_sha256s"][1]=self.plan["transport_key_sha256s"][0]
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"TRANSPORT_KEYS_REUSED_OR_REPINNED"):self.check()
    def test_registration_key_reused_as_transporter(self):
        self.plan["transport_key_pems"][0]=self.plan["registration_key_pem"]
        self.plan["transport_key_sha256s"][0]=sha(self.plan["registration_key_pem"])
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"TRANSPORT_KEYS_REUSED_OR_REPINNED"):self.check()
    def test_source_response_changed(self):
        self.f.f.responses["signed_responses"][0]["account"]="tampered"
        with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source332_responses_sha256"):self.check()
    def test_prior_checkpoint_changed(self):
        self.f.prior["sequence"]=2
        with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:prior_checkpoint_sha256"):self.check()
if __name__=="__main__":unittest.main()
