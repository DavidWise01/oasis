import base64
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import retention as r

class Test456(unittest.TestCase):
    def setUp(self):
        self.source={**r.HOLD,"source_commitment":r.EXPECTED_SOURCE,"classification":r.EXPECTED_CLASS}
        self.private=Ed25519PrivateKey.generate()
        public=self.private.public_key().public_bytes(encoding=serialization.Encoding.Raw,
                                                     format=serialization.PublicFormat.Raw)
        self.registry={"key_id":"independent-witness-1","domain":"witness.example",
                       "anchor_url":"https://witness.example/keys/1",
                       "public_key_b64":base64.b64encode(public).decode()}
        self.payload={"source_commitment":r.EXPECTED_SOURCE,"nonce":"N"*32,
                      "retained_bytes_sha256":"a"*64,"retained_at":"2026-12-02T12:00:00Z",
                      "witness_domain":"witness.example","key_id":"independent-witness-1",
                      "scope":"commitment-only"}
        self.challenge={"nonce":"N"*32,"issuer":"external","independently_recorded":True}
    def witness(self):
        return {"payload":self.payload,
                "signature_b64":base64.b64encode(self.private.sign(r.canonical(self.payload))).decode()}
    def test_source_absent(self):
        self.assertEqual(r.qualify({})["classification"],"HOSTED_455_SOURCE_NOT_QUALIFIED_HOLD")
    def test_no_external(self):
        self.assertEqual(r.qualify(self.source)["classification"],"EXTERNAL_RETENTION_AND_CHALLENGE_UNOBSERVED_HOLD")
    def test_source_commitment_fork(self):
        self.source["source_commitment"]="b"*64
        self.assertEqual(r.qualify(self.source)["classification"],"HOSTED_455_SOURCE_COMMITMENT_FORK_HOLD")
    def test_governance_fork(self):
        self.source["physical_act_allowed"]=True
        self.assertEqual(r.qualify(self.source)["classification"],"HOSTED_455_GOVERNANCE_FORK_HOLD")
    def test_signature_invalid(self):
        witness=self.witness();witness["signature_b64"]=base64.b64encode(bytes(64)).decode()
        self.assertEqual(r.qualify(self.source,self.registry,witness,self.challenge)["classification"],"RETENTION_SIGNATURE_INVALID_HOLD")
    def test_fake_github_domain(self):
        self.payload["witness_domain"]="github.com";self.registry["domain"]="github.com"
        self.assertEqual(r.qualify(self.source,self.registry,self.witness(),self.challenge)["classification"],"WITNESS_DOMAIN_UNQUALIFIED_HOLD")
    def test_wrong_nonce(self):
        self.challenge["nonce"]="B"*32
        self.assertEqual(r.qualify(self.source,self.registry,self.witness(),self.challenge)["classification"],"FRESH_CHALLENGE_NOT_QUALIFIED_HOLD")
    def test_anchor_missing(self):
        self.registry["anchor_url"]=""
        self.assertEqual(r.qualify(self.source,self.registry,self.witness(),self.challenge)["classification"],"PUBLIC_KEY_ANCHOR_UNQUALIFIED_HOLD")
    def test_retained_bytes_invalid(self):
        self.payload["retained_bytes_sha256"]="bad"
        self.assertEqual(r.qualify(self.source,self.registry,self.witness(),self.challenge)["classification"],"RETENTION_SOURCE_IDENTITY_FORK_HOLD")
    def test_signed_commitment_never_custody(self):
        v=r.qualify(self.source,self.registry,self.witness(),self.challenge)
        self.assertEqual(v["classification"],"SIGNATURE_VERIFIED_EXTERNAL_ANCHOR_UNVERIFIED_HOLD")
        self.assertTrue(v["signature_verified"])
        self.assertFalse(v["independent_custody_verified"])
        self.assertEqual(v["operational_authority"],"HOLD")

if __name__=="__main__":unittest.main()
