import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"332"))
from test_administrator_challenge import AdminChallenge332
from signed_challenge_issuance import check,qualify,sha,canon,digest
def sign(k,body):
    return {**body,"signature_b64":base64.b64encode(k.sign(canon(body))).decode()}
class SignedIssuer333(unittest.TestCase):
    def setUp(self):
        f=AdminChallenge332();f.setUp();self.f=f
        self.issuer=Ed25519PrivateKey.generate()
        pem=self.issuer.public_key().public_bytes(serialization.Encoding.PEM,
                      serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        self.prior={"schema":"AETHER-333/prior-highwater-v1",
                    "sequence":9,"challenge_id":"prior-challenge-0009",
                    "challenge_batch_sha256":"a"*64,
                    "source330_capture_sha256":sha(f.c330),
                    "observed_utc_claim":"2026-11-28T00:00:00Z"}
        self.plan={"schema":"AETHER-333/plan-v1",
                   "source332_plan_sha256":sha(f.plan),
                   "source332_response_sha256":sha(f.responses),
                   "source330_capture_sha256":sha(f.c330),
                   "issuer_key_pem":pem,
                   "issuer_key_sha256":digest(pem.encode()),
                   "issuer_identity_claim":f.plan["challenge_issuer_claim"],
                   "prior_checkpoint_sha256":sha(self.prior),
                   "expected_challenge_id":"issuer-challenge-0010",
                   "max_window_seconds":300}
        self.refresh()
    def refresh(self):
        self.pin=sha(self.plan)
        self.issue=sign(self.issuer,{
            "schema":"AETHER-333/signed-issuance-v1",
            "challenge_id":self.plan["expected_challenge_id"],
            "issuer_identity_claim":self.plan["issuer_identity_claim"],
            "source332_plan_sha256":sha(self.f.plan),
            "response_hashes_sha256":sha(self.f.responses["signed_responses"]),
            "challenge_batch_sha256":self.f.plan["challenge_batch_sha256"],
            "source330_capture_sha256":sha(self.f.c330),
            "prior_checkpoint_sha256":sha(self.prior),
            "prior_sequence":9,"sequence":10,
            "issued_utc_claim":"2026-11-28T01:00:00Z",
            "expires_utc_claim":"2026-11-28T01:04:00Z",
            "issuer_nonce_b64":base64.b64encode(b"i"*32).decode()})
    def alter_issue(self,**fields):
        body={k:v for k,v in self.issue.items() if k!="signature_b64"}
        body.update(fields);self.issue=sign(self.issuer,body)
    def check(self):
        f=self.f
        return check(self.plan,self.pin,f.plan,f.responses,f.c330,self.issue,self.prior)
    def full(self):
        f=self.f; g=f.f.f; h=g.f; j=h.f
        return qualify(self.plan,self.pin,f.plan,f.responses,f.p330,f.c330,
            self.prior,self.issue,f.p331,f.c331,h.plan,j.root,h.prior,h.receipts,
            h.external_pin,j.pin,j.p327,j.p325,j.p326,j.bundles,j.cap,
            j.witness,j.pub327,j.statements,j.pems)
    def test_signed_issuer_and_window(self):
        r=self.check()
        self.assertTrue(r["issuer_signature_matches_pinned_key"])
        self.assertEqual(r["challenge_sequence"],10)
    def test_governance_hold(self):
        r=self.check()
        self.assertFalse(r["physical_act_allowed"])
        self.assertFalse(r["challenge_freshness_independently_verified"])
    def test_full_frozen_332_chain(self):
        self.assertTrue(self.full()["frozen_332_chain_requalified"])
    def test_changed_signature(self):
        self.issue["signature_b64"]=base64.b64encode(b"x"*64).decode()
        with self.assertRaisesRegex(ValueError,"ISSUER_SIGNATURE_INVALID"):self.check()
    def test_changed_issuer_public_key(self):
        key=Ed25519PrivateKey.generate()
        self.plan["issuer_key_pem"]=key.public_key().public_bytes(
            serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"ISSUER_KEY_PIN_CHANGED"):self.check()
    def test_replayed_challenge_id(self):
        self.alter_issue(challenge_id=self.prior["challenge_id"])
        with self.assertRaisesRegex(ValueError,"ISSUER_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
    def test_missing_sequence_increment(self):
        self.alter_issue(sequence=9)
        with self.assertRaisesRegex(ValueError,"ISSUER_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
    def test_wrong_prior_pin_in_signed_issue(self):
        self.alter_issue(prior_checkpoint_sha256="f"*64)
        with self.assertRaisesRegex(ValueError,"ISSUER_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
    def test_forged_batch_hash(self):
        self.alter_issue(challenge_batch_sha256="f"*64)
        with self.assertRaisesRegex(ValueError,"ISSUER_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
    def test_changed_response_hash(self):
        self.alter_issue(response_hashes_sha256="f"*64)
        with self.assertRaisesRegex(ValueError,"ISSUER_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
    def test_excessive_expiry_window(self):
        self.alter_issue(expires_utc_claim="2026-11-28T01:20:00Z")
        with self.assertRaisesRegex(ValueError,"CHALLENGE_WINDOW_EXCESSIVE"):self.check()
    def test_issue_before_prior(self):
        self.alter_issue(issued_utc_claim="2026-11-27T23:59:00Z")
        with self.assertRaisesRegex(ValueError,"ISSUE_TIME_ORDER_CLAIMS_INVALID"):self.check()
    def test_expiry_before_issue(self):
        self.alter_issue(expires_utc_claim="2026-11-28T00:30:00Z")
        with self.assertRaisesRegex(ValueError,"ISSUE_TIME_ORDER_CLAIMS_INVALID"):self.check()
    def test_issuer_nonce_same_as_admin(self):
        self.alter_issue(issuer_nonce_b64=self.f.targets[0]["challenge_nonce_b64"])
        with self.assertRaisesRegex(ValueError,"ISSUER_NONCE_REUSED_OR_INVALID"):self.check()
    def test_precommitted_prior_tamper(self):
        self.prior["sequence"]=8
        with self.assertRaisesRegex(ValueError,"PRIOR_HIGHWATER_PIN_CHANGED"):self.check()
    def test_source332_response_tamper(self):
        self.f.responses["signed_responses"][0]["account"]="999999999999"
        with self.assertRaisesRegex(ValueError,"FROZEN_332_OR_330_CHANGED"):self.check()
    def test_source330_capture_tamper(self):
        self.f.c330["entries"][0]["version"]="stale"
        with self.assertRaisesRegex(ValueError,"FROZEN_332_OR_330_CHANGED"):self.check()
if __name__=="__main__":unittest.main()
