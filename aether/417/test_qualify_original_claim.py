import copy, json, unittest
import qualify_original_claim as q

class OriginalClaim417(unittest.TestCase):
    def setUp(self):
        self.original = {**q.HOLD, "classification": "AETHER409_EXECUTION_NOT_ESTABLISHED_HOLD",
                         "reason": "REGISTERED_RUN_UNOBSERVED_HOLD", "trace": {}}
        self.phase415 = {**q.HOLD, "classification": "UPSTREAM_ARCHIVE_BYTES_QUALIFIED_HOLD",
                         "underlying_aether409_run_id": 409, "underlying_aether409_artifact_id": 808,
                         "triage_classification": "NON_CRYPTOGRAPHIC_EVIDENCE_BLOCKER_HOLD"}
        self.phase416 = {**q.HOLD, "classification": "ORIGINAL_AETHER409_BYTES_RECONCILED_HOLD",
                         "original_run_id": 409, "original_artifact_id": 808,
                         "original_report_classification": self.original["classification"],
                         "reported_triage_classification": self.phase415["triage_classification"]}
    def evaluate(self):
        raw = json.dumps(self.original).encode()
        self.phase415.setdefault("underlying_aether409_report_sha256", q.sha(raw))
        self.phase416.setdefault("original_report_sha256", q.sha(raw))
        self.phase416.setdefault("original_report_size", len(raw))
        return q.assess(raw, self.phase415, self.phase416)
    def test_matching_noncrypto(self):
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_CONSISTENCY_TESTED_HOLD")
    def test_all_noncrypto_classes(self):
        for category in sorted(q.NONCRYPTO):
            with self.subTest(category=category):
                self.setUp(); self.original["classification"] = category
                self.phase416["original_report_classification"] = category
                self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_CONSISTENCY_TESTED_HOLD")
    def test_original_json_mutated_after_hash(self):
        self.evaluate(); self.original["reason"] = "tampered"
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_phase415_wrong_hash(self):
        self.phase415["underlying_aether409_report_sha256"] = "f" * 64
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_phase416_wrong_hash(self):
        self.phase416["original_report_sha256"] = "f" * 64
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_wrong_byte_count(self):
        self.phase416["original_report_size"] = 2
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_wrong_run(self):
        self.phase416["original_run_id"] = 55
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_wrong_artifact(self):
        self.phase416["original_artifact_id"] = 55
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_unsupported_original_classification(self):
        self.original["classification"] = "UNKNOWN"
        self.phase416["original_report_classification"] = "UNKNOWN"
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_noncrypto_claims_crypto_failure(self):
        self.phase415["triage_classification"] = "CRYPTO_FAILURE_REPORTED_REQUIRES_LOG_REPLAY_HOLD"
        self.phase416["reported_triage_classification"] = self.phase415["triage_classification"]
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_triage_claim_fork(self):
        self.phase416["reported_triage_classification"] = "DIFFERENT"
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_success_three_way(self):
        self.original.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
                             original_correlation=q.SUCCESS, first_nonpassing_check=None)
        self.phase416["original_report_classification"] = self.original["classification"]
        self.phase415["triage_classification"] = "HOSTED_SUCCESS_REPORTED_NO_PATCH_HOLD"
        self.phase416["reported_triage_classification"] = self.phase415["triage_classification"]
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_CONSISTENCY_TESTED_HOLD")
    def test_failure_three_way(self):
        self.test_success_three_way(); self.setUp()
        self.original.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
                             original_correlation=q.FAILURE,
                             first_nonpassing_check="rekor_signed_checkpoint")
        self.phase416["original_report_classification"] = self.original["classification"]
        self.phase415["triage_classification"] = "CRYPTO_FAILURE_REPORTED_REQUIRES_LOG_REPLAY_HOLD"
        self.phase416["reported_triage_classification"] = self.phase415["triage_classification"]
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_CONSISTENCY_TESTED_HOLD")
    def test_success_report_with_failed_check(self):
        self.original.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
                             original_correlation=q.SUCCESS,
                             first_nonpassing_check="rekor_signed_checkpoint")
        self.phase416["original_report_classification"] = self.original["classification"]
        self.phase415["triage_classification"] = "HOSTED_SUCCESS_REPORTED_NO_PATCH_HOLD"
        self.phase416["reported_triage_classification"] = self.phase415["triage_classification"]
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_unidentified_failed_check(self):
        self.original.update(classification="REAL_GITHUB_THREE_WAY_CORRELATION_HOLD",
                             original_correlation=q.FAILURE, first_nonpassing_check="imaginary")
        self.phase416["original_report_classification"] = self.original["classification"]
        self.phase415["triage_classification"] = "CRYPTO_FAILURE_REPORTED_REQUIRES_LOG_REPLAY_HOLD"
        self.phase416["reported_triage_classification"] = self.phase415["triage_classification"]
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_authority_forgery(self):
        self.phase416["physical_act_allowed"] = True
        self.assertEqual(self.evaluate()["classification"], "ORIGINAL_CLAIM_QUARANTINE_HOLD")
    def test_no_physical_authority(self):
        r = self.evaluate()
        self.assertFalse(r["physical_act_allowed"])
        self.assertFalse(r["historical_finality_verified"])

if __name__ == "__main__":
    unittest.main()
