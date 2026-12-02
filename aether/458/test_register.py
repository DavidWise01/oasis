import base64, json, unittest
import register as q

class Test458(unittest.TestCase):
    def setUp(self):
        self.source = {**q.HOLD, "classification": q.PREVIOUS, "source_commitment": q.SOURCE_COMMITMENT}
        self.key = bytes(range(32))
        self.doc = json.dumps({"ed25519_public_key_b64":base64.b64encode(self.key).decode(),
                               "custodian_id":"independent-test",
                               "source_commitment":q.SOURCE_COMMITMENT}, sort_keys=True).encode()
        self.reg = {"anchor_url":"https://evidence.example.org/key.json",
                    "custodian_id":"independent-test",
                    "pinned_document_sha256":q.digest(self.doc),
                    "pinned_key_sha256":q.digest(self.key)}
    def test_missing_source(self):
        self.assertEqual(q.qualify({})["classification"],"AETHER457_SOURCE_UNQUALIFIED_HOLD")
    def test_missing_custodian(self):
        self.assertEqual(q.qualify(self.source)["classification"],"EXTERNAL_CUSTODIAN_NOT_REGISTERED_HOLD")
    def test_unobserved_document(self):
        self.assertEqual(q.qualify(self.source,self.reg)["classification"],"EXTERNAL_DOCUMENT_UNOBSERVED_HOLD")
    def test_valid_document_not_custody(self):
        r=q.qualify(self.source,self.reg,self.doc)
        self.assertEqual(r["classification"],"EXTERNAL_DOCUMENT_MATCHED_INDEPENDENCE_UNVERIFIED_HOLD")
        self.assertFalse(r["independent_custody_verified"])
        self.assertFalse(r["retention_challenge_verified"])
    def test_hash_fork(self):
        self.assertEqual(q.qualify(self.source,self.reg,b"wrong")["classification"],"EXTERNAL_DOCUMENT_DIGEST_FORK_HOLD")
    def test_key_fork(self):
        self.reg["pinned_key_sha256"]="b"*64
        self.assertEqual(q.qualify(self.source,self.reg,self.doc)["classification"],"PUBLIC_KEY_FINGERPRINT_FORK_HOLD")
    def test_id_fork(self):
        self.reg["custodian_id"]="other"
        self.assertEqual(q.qualify(self.source,self.reg,self.doc)["classification"],"CUSTODIAN_SOURCE_BINDING_FORK_HOLD")
    def test_github_rejected(self):
        self.reg["anchor_url"]="https://github.com/key.json"
        self.assertEqual(q.qualify(self.source,self.reg,self.doc)["classification"],"EXTERNAL_LOCATOR_UNQUALIFIED_HOLD")
    def test_http_rejected(self):
        self.assertFalse(q.validate_url("http://evidence.example.org/key.json"))
    def test_private_ip_rejected(self):
        self.assertFalse(q.validate_url("https://127.0.0.1/key.json"))
    def test_governance_fork(self):
        self.source["physical_act_allowed"]=True
        self.assertEqual(q.qualify(self.source)["classification"],"AETHER457_SOURCE_UNQUALIFIED_HOLD")

if __name__ == "__main__":
    unittest.main()
