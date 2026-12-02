import unittest
import custody as c

class Test450(unittest.TestCase):
    def prior(self):
        return {**c.HOLD,"distinct_custody_domains":1,
                "independent_original_444_custody":False,"classification":c.MATCH,
                **{k:"a"*64 for k in c.KEYS}}
    def test_actual_failure(self):
        r=c.assess({"classification":"SOURCE_BYTES_OR_IDENTITIES_QUARANTINED_HOLD"})
        self.assertEqual(r["classification"],"AETHER449_SOURCE_UNQUALIFIED_HOLD")
    def test_missing(self):
        self.assertEqual(c.assess(None)["classification"],"AETHER449_RECEIPT_UNOBSERVED_HOLD")
    def test_forged(self):
        p=self.prior();p["physical_act_allowed"]=True
        self.assertEqual(c.assess(p)["classification"],"SOURCE_GOVERNANCE_FORK_HOLD")
    def test_digest_invalid(self):
        p=self.prior();p["original_444_zip_sha256"]="broken"
        self.assertEqual(c.assess(p)["classification"],"ORIGINAL_BYTES_DIGEST_INCOMPLETE_HOLD")
    def test_missing_external(self):
        self.assertEqual(c.assess(self.prior())["classification"],"INDEPENDENT_WITNESS_UNOBSERVED_HOLD")
    def test_commit_mismatch(self):
        self.assertEqual(c.assess(self.prior(),{"source_digest_commitment":"b"*64})["classification"],"EXTERNAL_COMMITMENT_MISMATCH_HOLD")
    def test_challenge_missing(self):
        p=self.prior();h=c.assess(p)["source_digest_commitment"]
        self.assertEqual(c.assess(p,{"source_digest_commitment":h})["classification"],"FRESH_CHALLENGE_UNOBSERVED_HOLD")
    def test_challenge_format(self):
        p=self.prior();h=c.assess(p)["source_digest_commitment"]
        self.assertEqual(c.assess(p,{"source_digest_commitment":h},{"nonce_sha256":"bad"})["classification"],"CHALLENGE_FORMAT_INVALID_HOLD")
    def test_untrusted_claim(self):
        p=self.prior();h=c.assess(p)["source_digest_commitment"]
        r=c.assess(p,{"source_digest_commitment":h,"independent":True},{"nonce_sha256":"c"*64,"passed":True})
        self.assertEqual(r["classification"],"EXTERNAL_WITNESS_CRYPTOGRAPHIC_VALIDATION_REQUIRED_HOLD")
        self.assertFalse(r["independent_custody_verified"])

if __name__=="__main__":unittest.main()
