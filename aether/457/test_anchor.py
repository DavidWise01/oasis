import base64, unittest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import anchor as q

class Test457(unittest.TestCase):
    def setUp(self):
        self.src={**q.HOLD,"classification":q.SOURCE_CLASS,"source_commitment":q.SOURCE_COMMITMENT}
        self.secret=Ed25519PrivateKey.generate()
        pub=self.secret.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,format=serialization.PublicFormat.Raw)
        self.anchor={"anchor_url":"https://custodian.example/keys/k1","key_id":"k1",
                     "public_key_b64":base64.b64encode(pub).decode(),
                     "public_key_sha256":q.digest(pub)}
        self.payload={"source_commitment":q.SOURCE_COMMITMENT,"key_id":"k1",
                      "nonce":"x"*48,"retained_digest":"a"*64,
                      "retained_at":"2026-12-02T13:00:00Z"}
        self.challenge={"nonce":"x"*48}
    def statement(self):
        return {"payload":self.payload,"signature_b64":
                base64.b64encode(self.secret.sign(q.canonical(self.payload))).decode()}
    def check(self):
        return q.inspect(self.src,self.anchor,self.statement(),self.challenge)
    def test_missing_source(self):
        self.assertEqual(q.inspect({})["classification"],"AETHER456_RECEIPT_UNQUALIFIED_HOLD")
    def test_no_anchor(self):
        self.assertEqual(q.inspect(self.src)["classification"],"INDEPENDENT_ANCHOR_UNOBSERVED_HOLD")
    def test_bad_source(self):
        self.src["source_commitment"]="b"*64
        self.assertEqual(self.check()["classification"],"AETHER456_SOURCE_COMMITMENT_FORK_HOLD")
    def test_bad_governance(self):
        self.src["physical_act_allowed"]=True
        self.assertEqual(self.check()["classification"],"AETHER456_GOVERNANCE_FORK_HOLD")
    def test_anchor_url(self):
        self.anchor["anchor_url"]="http://custodian.example/keys"
        self.assertEqual(self.check()["classification"],"KEY_ANCHOR_LOCATOR_UNQUALIFIED_HOLD")
    def test_github_as_anchor(self):
        self.anchor["anchor_url"]="https://github.com/org/keys"
        self.assertEqual(self.check()["classification"],"KEY_ANCHOR_LOCATOR_UNQUALIFIED_HOLD")
    def test_key_fingerprint(self):
        self.anchor["public_key_sha256"]="a"*64
        self.assertEqual(self.check()["classification"],"PUBLIC_KEY_FINGERPRINT_MISMATCH_HOLD")
    def test_challenge_fork(self):
        self.challenge["nonce"]="y"*48
        self.assertEqual(self.check()["classification"],"CHALLENGE_BINDING_FORK_HOLD")
    def test_signature_invalid(self):
        s=self.statement();s["signature_b64"]=base64.b64encode(bytes(64)).decode()
        self.assertEqual(q.inspect(self.src,self.anchor,s,self.challenge)["classification"],"EXTERNAL_SIGNATURE_OR_SCHEMA_INVALID_HOLD")
    def test_verified_signature_not_independent_custody(self):
        result=self.check()
        self.assertEqual(result["classification"],"SIGNATURE_VALID_ANCHOR_CUSTODY_UNVERIFIED_HOLD")
        self.assertTrue(result["signature_verified"])
        self.assertFalse(result["independent_custody_verified"])
        self.assertFalse(result["independent_anchor_retrieval_verified"])
        self.assertEqual(result["distinct_custody_domains"],1)

if __name__=="__main__":unittest.main()
