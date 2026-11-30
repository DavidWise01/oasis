import base64
import unittest
from public_record import assess, canonical, sha, verify

RAW = b"AETHER-386 synthetic external record\x00\xff"


class PublicRecord386(unittest.TestCase):
    def setUp(self):
        self.plan = {"schema": "AETHER-386/acquisition-plan-v1", "checkpoint_sha256": sha(RAW),
                     "event_utc_claim": "2026-11-20T10:00:00Z",
                     "source_urls": ["https://record1.example.org/checkpoint", "https://record2.example.org/checkpoint"],
                     "max_bytes": 1024}
        self.pin = sha(canonical(self.plan))
        self.record_pin = sha(RAW)
        self.captures = [{"schema": "AETHER-386/capture-v1", "source_url": url,
                          "raw_b64": base64.b64encode(RAW).decode(), "raw_sha256": sha(RAW),
                          "recorded_utc_claim": "2026-11-10T10:00:00Z",
                          "retrieved_utc_claim": "2026-11-30T10:00:00Z",
                          "transport_claim": "OFFLINE_EXPORT", "record_identifier": f"synthetic-record-{i}"}
                         for i, url in enumerate(self.plan["source_urls"])]

    def check(self):
        return verify(self.plan, self.pin, self.captures, self.record_pin)

    def reject(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            self.check()

    def repin(self):
        self.pin = sha(canonical(self.plan))

    def test_nominal_hold(self):
        result = self.check()
        self.assertEqual(result["matching_captured_byte_digests"], 2)
        self.assertFalse(result["signature_verified"])
        self.assertFalse(result["independent_custody_verified"])

    def test_bad_plan_pin(self):
        self.pin = "f" * 64
        self.reject("PLAN_PIN_CHANGED")

    def test_missing_capture(self):
        self.captures.pop()
        self.reject("CAPTURE_COUNT")

    def test_duplicate_source(self):
        self.captures[1]["source_url"] = self.captures[0]["source_url"]
        self.reject("SOURCE_CONFLICT")

    def test_wrong_body(self):
        self.captures[0]["raw_b64"] = base64.b64encode(b"changed").decode()
        self.reject("CAPTURE_DIGEST_CHANGED")

    def test_wrong_capture_digest(self):
        self.captures[0]["raw_sha256"] = "f" * 64
        self.reject("CAPTURE_DIGEST_CHANGED")

    def test_wrong_outside_pin(self):
        self.record_pin = "f" * 64
        self.reject("CAPTURE_DIGEST_CHANGED")

    def test_noncanonical_base64(self):
        self.captures[0]["raw_b64"] = "!!!!"
        self.reject("BASE64_INVALID")

    def test_bad_url(self):
        self.plan["source_urls"][0] = "http://record1.example.org/checkpoint"
        self.repin()
        self.reject("SOURCE_URL")

    def test_bad_url_credentials(self):
        self.plan["source_urls"][0] = "https://u:p@record1.example.org/checkpoint"
        self.repin()
        self.reject("SOURCE_URL")

    def test_bad_transport_label(self):
        self.captures[0]["transport_claim"] = "VERIFIED"
        self.reject("TRANSPORT_CLAIM")

    def test_bad_record_id(self):
        self.captures[0]["record_identifier"] = "x"
        self.reject("RECORD_IDENTIFIER")

    def test_claimed_post_event(self):
        self.captures[0]["recorded_utc_claim"] = "2026-11-21T10:00:00Z"
        self.reject("CLAIMED_TIME_CONFLICT")

    def test_claimed_observed_before_record(self):
        self.captures[0]["retrieved_utc_claim"] = "2026-11-01T10:00:00Z"
        self.reject("CLAIMED_TIME_CONFLICT")

    def test_invalid_date(self):
        self.captures[0]["recorded_utc_claim"] = "2026-02-30T10:00:00Z"
        self.reject("UTC_INVALID")

    def test_boolean_limit(self):
        self.plan["max_bytes"] = True
        self.repin()
        self.reject("BYTE_LIMIT")

    def test_short_byte_limit(self):
        self.plan["max_bytes"] = 4
        self.repin()
        self.reject("BYTE_BOUND")

    def test_full_repin_with_controlled_pins(self):
        replacement = b"controller's alternative history"
        self.plan["checkpoint_sha256"] = sha(replacement)
        self.record_pin = sha(replacement)
        for item in self.captures:
            item["raw_b64"] = base64.b64encode(replacement).decode()
            item["raw_sha256"] = sha(replacement)
        self.repin()
        self.assertEqual(self.check()["classification"], "REPRODUCIBLE_PUBLIC_CLAIMS_HOLD")
        self.assertFalse(self.check()["historical_finality_verified"])

    def test_quarantine(self):
        result = assess({}, self.pin, self.captures, self.record_pin)
        self.assertEqual(result["classification"], "QUARANTINE_HOLD")
        self.assertFalse(result["physical_act_allowed"])


if __name__ == "__main__":
    unittest.main()
