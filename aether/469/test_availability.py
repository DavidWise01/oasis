"""AETHER-469 adversarial source-availability regression."""
import hashlib
import unittest
from availability import Original, Observation, Checkpoint, Verdict, classify

ORIGINAL_BYTES = b"original-archive-465-fixture"
PIN = hashlib.sha256(ORIGINAL_BYTES).hexdigest()
O = Original(15633242795, PIN)

def observe(status="ok", data=ORIGINAL_BYTES, ident=O.artifact_id, replacement=False):
    return Observation(status, ident, data, replacement)

class AvailabilityQualification(unittest.TestCase):
    def check(self, status, expected, **kw):
        r = classify(O, observe(status, **kw))
        self.assertEqual(r["classification"], expected.value)
        self.assertEqual(r["authority"], "HOLD")
        self.assertEqual(r["accepted_witnesses"], 0)
        self.assertFalse(r["recovery_authorized"])
        self.assertFalse(r["original_reissued"])

    def test_original_available_remains_hold(self):
        self.check("ok", Verdict.AVAILABLE_HOLD)
    def test_expired(self):
        self.check("expired", Verdict.EXPIRED_HOLD)
    def test_deleted(self):
        self.check("deleted", Verdict.DISAPPEARED_HOLD)
    def test_missing(self):
        self.check("missing", Verdict.DISAPPEARED_HOLD)
    def test_transient_unavailable(self):
        self.check("unavailable", Verdict.UNAVAILABLE_HOLD)
    def test_absent_bytes(self):
        self.check("ok", Verdict.UNAVAILABLE_HOLD, data=None)
    def test_mutated_zip(self):
        self.check("ok", Verdict.MUTATED_HOLD, data=b"changed")
    def test_substituted_identity(self):
        self.check("ok", Verdict.SUBSTITUTED_HOLD, ident=999)
    def test_reissued_claim(self):
        self.check("ok", Verdict.SUBSTITUTED_HOLD, replacement=True)
    def test_unknown_status_rejects(self):
        with self.assertRaises(ValueError):
            classify(O, observe("unknown"))
    def test_bad_commitment_rejects(self):
        with self.assertRaises(ValueError):
            Original(1, "bad")
    def test_unverified_checkpoint(self):
        r = classify(O, observe(), Checkpoint(PIN, "external", False))
        self.assertEqual(r["external_checkpoint"], Verdict.CHECKPOINT_HOLD.value)
    def test_checkpoint_digest_fork(self):
        other = hashlib.sha256(b"other").hexdigest()
        r = classify(O, observe(), Checkpoint(other, "external", True))
        self.assertEqual(r["external_checkpoint"], Verdict.CHECKPOINT_HOLD.value)
    def test_verified_checkpoint_matches_but_not_authority(self):
        r = classify(O, observe(), Checkpoint(PIN, "external", True))
        self.assertEqual(r["external_checkpoint"], Verdict.CHECKPOINT_MATCH_HOLD.value)
        self.assertEqual(r["authority"], "HOLD")
    def test_expiration_not_repaired_by_checkpoint(self):
        r = classify(O, observe("expired"), Checkpoint(PIN, "external", True))
        self.assertEqual(r["classification"], Verdict.EXPIRED_HOLD.value)
        self.assertFalse(r["recovery_authorized"])

if __name__ == "__main__":
    unittest.main()
