import base64
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import admission as a

class Test455(unittest.TestCase):
    def setUp(self):
        self.source = {**a.HOLD,"classification":a.EXPECTED,
                       "historical_445_amended":False,
                       "historical_445_original_444_id_present":False,
                       **{k:"a"*64 for k in a.SOURCE_FIELDS}}
        self.key = Ed25519PrivateKey.generate()
        self.pub = base64.b64encode(self.key.public_key().public_bytes(
             encoding=serialization.Encoding.Raw,format=serialization.PublicFormat.Raw)).decode()
        self.digest = a.sha(a.canonical({k:self.source[k] for k in a.SOURCE_FIELDS}))
        self.payload = {"domain":"external.example","key_id":"w1","nonce":"n"*32,
                        "source_commitment":self.digest,"statement":a.STATEMENT}
        self.registry = {"domain":"external.example","key_id":"w1","ed25519_public_key_b64":self.pub}
        self.challenge = {"nonce":"n"*32,"issuer":"external","independently_recorded":True}
    def witness(self):
        return {"payload":self.payload, "signature_b64":base64.b64encode(self.key.sign(a.canonical(self.payload))).decode()}
    def test_source_unqualified(self):
        self.assertEqual(a.qualify({})["classification"],"RECONCILIATION_SOURCE_NOT_QUALIFIED_HOLD")
    def test_missing_witness(self):
        self.assertEqual(a.qualify(self.source)["classification"],"EXTERNAL_WITNESS_UNOBSERVED_HOLD")
    def test_bad_source_hash(self):
        self.source["original_444_zip_sha256"]="broken"
        self.assertEqual(a.qualify(self.source)["classification"],"SOURCE_DIGESTS_INVALID_HOLD")
    def test_history_fork(self):
        self.source["historical_445_amended"]=True
        self.assertEqual(a.qualify(self.source)["classification"],"HISTORICAL_PROVENANCE_FORK_HOLD")
    def test_bad_commitment(self):
        self.payload["source_commitment"]="b"*64
        self.assertEqual(a.qualify(self.source,self.witness(),self.registry,self.challenge)["classification"],"WITNESS_SOURCE_COMMITMENT_FORK_HOLD")
    def test_invalid_signature(self):
        w=self.witness();w["signature_b64"]=base64.b64encode(bytes(64)).decode()
        self.assertEqual(a.qualify(self.source,w,self.registry,self.challenge)["classification"],"WITNESS_SIGNATURE_INVALID_HOLD")
    def test_key_registry_fork(self):
        self.registry["key_id"]="other"
        self.assertEqual(a.qualify(self.source,self.witness(),self.registry,self.challenge)["classification"],"WITNESS_KEY_NOT_ANCHORED_HOLD")
    def test_unattested_challenge(self):
        self.challenge["independently_recorded"]=False
        self.assertEqual(a.qualify(self.source,self.witness(),self.registry,self.challenge)["classification"],"WITNESS_CHALLENGE_NOT_EXTERNALLY_ATTESTED_HOLD")
    def test_valid_signature_not_custody(self):
        r=a.qualify(self.source,self.witness(),self.registry,self.challenge)
        self.assertEqual(r["classification"],"WITNESS_SIGNATURE_VALID_RETENTION_UNVERIFIED_HOLD")
        self.assertFalse(r["independent_custody_verified"])
        self.assertEqual(r["operational_authority"],"HOLD")
    def test_github_not_external_domain(self):
        self.payload["domain"]="github.com";self.registry["domain"]="github.com"
        self.assertEqual(a.qualify(self.source,self.witness(),self.registry,self.challenge)["classification"],"WITNESS_DOMAIN_UNQUALIFIED_HOLD")

if __name__=="__main__":unittest.main()
