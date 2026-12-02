import base64, unittest
from datetime import datetime,timedelta,timezone
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import challenge as a

class Test459(unittest.TestCase):
    def setUp(self):
        self.source={**a.HOLD,"classification":a.EXPECTED,"source_commitment":a.SOURCE_COMMITMENT}
        self.secret=Ed25519PrivateKey.generate()
        public=self.secret.public_key().public_bytes(encoding=serialization.Encoding.Raw,format=serialization.PublicFormat.Raw)
        import hashlib
        self.registry={"public_key_b64":base64.b64encode(public).decode(),"key_fingerprint":hashlib.sha256(public).hexdigest()}
        self.challenge={"nonce":"a"*64,"source_commitment":a.SOURCE_COMMITMENT,
                        "issued_at":"2026-12-02T12:00:00Z","expires_at":"2026-12-02T12:05:00Z","issuer":"external"}
    def response(self):
        return {"payload":self.challenge,"signature_b64":base64.b64encode(self.secret.sign(a.canonical(self.challenge))).decode()}
    def test_unqualified_source(self):
        self.assertEqual(a.qualify({})["classification"],"AETHER458_SOURCE_UNQUALIFIED_HOLD")
    def test_current_historical_state(self):
        self.assertEqual(a.qualify(self.source)["classification"],"EXTERNAL_CUSTODIAN_STILL_UNREGISTERED_HOLD")
    def test_governance_fork(self):
        self.source["physical_act_allowed"]=True
        self.assertEqual(a.qualify(self.source)["classification"],"AETHER458_GOVERNANCE_FORK_HOLD")
    def test_source_commitment_fork(self):
        self.source["source_commitment"]="b"*64
        self.assertEqual(a.qualify(self.source)["classification"],"AETHER458_SOURCE_COMMITMENT_FORK_HOLD")
    def test_missing_challenge(self):
        self.assertEqual(a.qualify(self.source,self.registry)["classification"],"FRESH_CHALLENGE_NOT_ISSUED_HOLD")
    def test_invalid_nonce(self):
        self.challenge["nonce"]="short"
        self.assertEqual(a.qualify(self.source,self.registry,self.challenge)["classification"],"CHALLENGE_SOURCE_FORK_HOLD")
    def test_invalid_window(self):
        self.challenge["expires_at"]="2026-12-03T12:00:00Z"
        self.assertEqual(a.qualify(self.source,self.registry,self.challenge)["classification"],"CHALLENGE_TIME_WINDOW_INVALID_HOLD")
    def test_missing_response(self):
        self.assertEqual(a.qualify(self.source,self.registry,self.challenge)["classification"],"CHALLENGE_RESPONSE_UNOBSERVED_HOLD")
    def test_invalid_signature(self):
        r=self.response();r["signature_b64"]=base64.b64encode(bytes(64)).decode()
        self.assertEqual(a.qualify(self.source,self.registry,self.challenge,r)["classification"],"CHALLENGE_RESPONSE_SIGNATURE_INVALID_HOLD")
    def test_valid_signature_not_retention(self):
        r=a.qualify(self.source,self.registry,self.challenge,self.response())
        self.assertEqual(r["classification"],"CHALLENGE_SIGNATURE_VALID_RETENTION_UNOBSERVED_HOLD")
        self.assertFalse(r["independent_custody_verified"])
    def test_retention_claim_not_verified(self):
        r=a.qualify(self.source,self.registry,self.challenge,self.response(),{"claim":"retained"})
        self.assertEqual(r["classification"],"RETENTION_PROOF_REQUIRES_INDEPENDENT_VALIDATION_HOLD")
        self.assertFalse(r["external_retention_verified"])
    def test_source_not_modified(self):
        original=self.source.copy()
        a.qualify(self.source)
        self.assertEqual(original,self.source)

if __name__=="__main__":unittest.main()
