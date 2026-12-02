import base64,json,unittest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import intake as q
class Test460(unittest.TestCase):
 def setUp(self):
    self.prior={**q.HOLD,"classification":q.SOURCE_CLASS,"source_commitment":q.COMMITMENT}
    self.key=Ed25519PrivateKey.generate()
    pub=self.key.public_key().public_bytes(encoding=serialization.Encoding.Raw,format=serialization.PublicFormat.Raw)
    self.anchor=q.encoded({"custodian_id":"TEST_ONLY","public_key_sha256":q.sha(pub)})
    self.retention=q.encoded({"custodian_id":"TEST_ONLY","source_commitment":q.COMMITMENT})
    self.package={"custodian_id":"TEST_ONLY","external_anchor_url":"https://witness.example.org/key",
     "anchor_document_sha256":q.sha(self.anchor),"public_key_sha256":q.sha(pub),
     "ed25519_public_key_b64":base64.b64encode(pub).decode(),"source_commitment":q.COMMITMENT,
     "challenge_nonce":"a"*64,"retention_receipt_sha256":q.sha(self.retention)}
    signed={"source_commitment":q.COMMITMENT,"challenge_nonce":"a"*64,"retention_receipt_sha256":q.sha(self.retention)}
    self.package["response_signature_b64"]=base64.b64encode(self.key.sign(q.encoded(signed))).decode()
 def verify(self):
    return q.validate(self.prior,self.package,self.anchor,self.retention)
 def test_missing_prior(self):
    self.assertEqual(q.validate({})["classification"],"AETHER459_RECEIPT_NOT_QUALIFIED_HOLD")
 def test_prior_preserved(self):
    old=self.prior.copy();q.validate(self.prior);self.assertEqual(self.prior,old)
 def test_actual_missing_custodian(self):
    self.assertEqual(q.validate(self.prior)["classification"],"EXTERNAL_CUSTODIAN_EVIDENCE_NOT_SUBMITTED_HOLD")
 def test_governance_fork(self):
    self.prior["physical_act_allowed"]=True
    self.assertEqual(q.validate(self.prior)["classification"],"AETHER459_GOVERNANCE_FORK_HOLD")
 def test_source_fork(self):
    self.package["source_commitment"]="b"*64
    self.assertEqual(self.verify()["classification"],"EXTERNAL_SOURCE_COMMITMENT_FORK_HOLD")
 def test_missing_external_bytes(self):
    self.assertEqual(q.validate(self.prior,self.package)["classification"],"EXTERNAL_ANCHOR_OR_RETENTION_UNOBSERVED_HOLD")
 def test_wrong_retention_hash(self):
    self.assertEqual(q.validate(self.prior,self.package,self.anchor,b"bad")["classification"],"EXTERNAL_BYTES_HASH_FORK_HOLD")
 def test_invalid_signature(self):
    self.package["response_signature_b64"]=base64.b64encode(bytes(64)).decode()
    self.assertEqual(self.verify()["classification"],"EXTERNAL_SIGNATURE_OR_CONTENT_INVALID_HOLD")
 def test_github_not_external(self):
    self.package["external_anchor_url"]="https://github.com/owner/key"
    self.assertEqual(self.verify()["classification"],"ANCHOR_URL_UNQUALIFIED_HOLD")
 def test_consistency_not_independent(self):
    r=self.verify()
    self.assertEqual(r["classification"],"EXTERNAL_MATERIAL_SELF_CONSISTENT_INDEPENDENCE_UNVERIFIED_HOLD")
    self.assertFalse(r["independent_custody_verified"])
    self.assertFalse(r["external_endpoint_retrieval_verified"])
    self.assertEqual(r["distinct_custody_domains"],1)
 def test_bad_schema(self):
    self.package["extra"]="claim"
    self.assertEqual(self.verify()["classification"],"EXTERNAL_SUBMISSION_SCHEMA_FORK_HOLD")
if __name__=="__main__":unittest.main()
