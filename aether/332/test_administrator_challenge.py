import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"331"))
from test_organizational_control_ancestry import AccountControl331
from administrator_challenge import verify_saved,qualify,sha,canon,digest
def sign(private,body):
    return {**body,"signature_b64":base64.b64encode(private.sign(canon(body))).decode()}
class AdminChallenge332(unittest.TestCase):
    def setUp(self):
        f=AccountControl331();f.setUp()
        self.f=f
        self.p331=f.plan
        self.c331=f.recorded()
        self.p330=f.p330
        self.c330=f.c330
        self.private=[];self.targets=[]
        for i,prior in enumerate(self.p331["targets"]):
            key=Ed25519PrivateKey.generate()
            pub=key.public_key().public_bytes(serialization.Encoding.PEM,
                     serialization.PublicFormat.SubjectPublicKeyInfo).decode()
            self.private.append(key)
            self.targets.append({"account":prior["account"],
                "organization_id":prior["organization_id"],
                "controller_claim":prior["management_account_id"],
                "public_key_pem":pub,"public_key_sha256":digest(pub.encode()),
                "challenge_nonce_b64":base64.b64encode(bytes([i+4])*32).decode(),
                "highwater_sha256":sha(self.c330),
                "issuer_claim":"challenge-issuer-332-claim"})
        self.plan={"schema":"AETHER-332/plan-v1",
            "source331_plan_sha256":sha(self.p331),
            "source331_record_sha256":sha(self.c331),
            "source330_plan_sha256":sha(self.p330),
            "source330_capture_sha256":sha(self.c330),
            "challenge_issuer_claim":"challenge-issuer-332-claim",
            "targets":self.targets}
        self.refresh()
    def refresh(self):
        self.plan["challenge_batch_sha256"]=sha([
            {"account":t["account"],"nonce_b64":t["challenge_nonce_b64"],
             "highwater_sha256":t["highwater_sha256"]} for t in self.targets])
        self.pin=sha(self.plan)
        self.responses={"schema":"AETHER-332/admin-challenge-v1",
                        "plan_sha256":self.pin,"signed_responses":[]}
        for i,t in enumerate(self.targets):
            self.responses["signed_responses"].append(sign(self.private[i],{
                "schema":"AETHER-332/signed-response-v1",
                "plan_sha256":self.pin,"account":t["account"],
                "organization_id":t["organization_id"],
                "controller_claim":t["controller_claim"],
                "issuer_claim":t["issuer_claim"],
                "challenge_nonce_b64":t["challenge_nonce_b64"],
                "highwater_sha256":t["highwater_sha256"],
                "challenge_batch_sha256":self.plan["challenge_batch_sha256"]}))
    def check(self):
        return verify_saved(self.plan,self.pin,self.p331,self.c331,
                            self.p330,self.c330,self.responses)
    def full(self):
        g=self.f.f;h=g.f;j=h.f
        return qualify(self.plan,self.pin,self.p331,self.c331,self.p330,self.c330,
            self.responses,h.plan,j.root,h.prior,h.receipts,h.external_pin,j.pin,
            j.p327,j.p325,j.p326,j.bundles,j.cap,j.witness,j.pub327,j.statements,j.pems)
    def test_two_distinct_signatures_match(self):
        self.assertTrue(self.check()["two_challenge_signatures_match"])
    def test_no_independence_promoted(self):
        r=self.check()
        self.assertFalse(r["administrators_independently_verified"])
        self.assertFalse(r["freshness_independently_verified"])
        self.assertFalse(r["physical_act_allowed"])
    def test_full_frozen_331_chain(self):
        self.assertTrue(self.full()["frozen_331_chain_requalified"])
    def test_reused_administrator_key(self):
        self.targets[1]["public_key_pem"]=self.targets[0]["public_key_pem"]
        self.targets[1]["public_key_sha256"]=self.targets[0]["public_key_sha256"]
        self.refresh()
        with self.assertRaisesRegex(ValueError,"ADMIN_KEY_REUSED"):self.check()
    def test_challenge_nonce_replay(self):
        self.targets[1]["challenge_nonce_b64"]=self.targets[0]["challenge_nonce_b64"]
        self.refresh()
        with self.assertRaisesRegex(ValueError,"CHALLENGE_NONCE_REUSED"):self.check()
    def test_nonce_length_rejected(self):
        self.targets[0]["challenge_nonce_b64"]=base64.b64encode(b"short").decode()
        self.refresh()
        with self.assertRaisesRegex(ValueError,"CHALLENGE_NONCE_NOT_256_BITS"):self.check()
    def test_changed_challenge_without_resign(self):
        self.responses["signed_responses"][0]["challenge_nonce_b64"]=base64.b64encode(b"z"*32).decode()
        with self.assertRaisesRegex(ValueError,"SIGNED_RESPONSE_BINDING_CHANGED:0"):self.check()
    def test_changed_controller_claim_without_resign(self):
        self.responses["signed_responses"][0]["controller_claim"]="fake"
        with self.assertRaisesRegex(ValueError,"SIGNED_RESPONSE_BINDING_CHANGED:0"):self.check()
    def test_changed_signature(self):
        self.responses["signed_responses"][1]["signature_b64"]=base64.b64encode(b"x"*64).decode()
        with self.assertRaisesRegex(ValueError,"ADMIN_SIGNATURE_INVALID:1"):self.check()
    def test_signature_swapped_across_controllers(self):
        rows=self.responses["signed_responses"]
        rows[0]["signature_b64"],rows[1]["signature_b64"]=rows[1]["signature_b64"],rows[0]["signature_b64"]
        with self.assertRaisesRegex(ValueError,"ADMIN_SIGNATURE_INVALID:0"):self.check()
    def test_response_replayed_from_another_plan(self):
        self.responses["plan_sha256"]="a"*64
        with self.assertRaisesRegex(ValueError,"CAPTURE_PLAN_CHANGED"):self.check()
    def test_source_331_changed(self):
        self.c331["observations"][0]["member_status"]="SUSPENDED"
        with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source331_record_sha256"):self.check()
    def test_source_330_changed(self):
        self.c330["entries"][0]["version"]="old"
        with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source330_capture_sha256"):self.check()
    def test_highwater_claim_changed(self):
        self.targets[1]["highwater_sha256"]="0"*64
        self.refresh()
        with self.assertRaisesRegex(ValueError,"HIGHWATER_CAPTURE_CHANGED"):self.check()
    def test_management_account_substitution(self):
        self.targets[0]["controller_claim"]="333333333334"
        self.refresh()
        with self.assertRaisesRegex(ValueError,"ADMIN_ANCESTRY_MISMATCH"):self.check()
    def test_issuer_claim_substitution(self):
        self.targets[0]["issuer_claim"]="attacker"
        self.refresh()
        with self.assertRaisesRegex(ValueError,"ISSUER_MISMATCH"):self.check()
    def test_response_count_missing(self):
        self.responses["signed_responses"].pop()
        with self.assertRaisesRegex(ValueError,"TWO_SIGNED_RESPONSES_REQUIRED"):self.check()
if __name__=="__main__":unittest.main()
