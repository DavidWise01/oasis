import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"315"))
from test_native_cli_validation import NativeCLI315
from external_cli_custody import (qualify,check_receipt,historical_coverage,
                                 acquire_receipt,sha,canonical,raw_hash)
class ExternalCustody316(unittest.TestCase):
    def setUp(self):
        fx=NativeCLI315();fx.setUp()
        self.plan=fx.plan;self.bundle=fx.bundle;self.evidence=fx.evidence
        self.saved314=fx.saved314;self.cli=fx.record()
        self.key=Ed25519PrivateKey.generate()
        pub=self.key.public_key().public_bytes(
            serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        self.history={"schema":"AETHER-316/selector-periods-v1",
            "trail_arn":self.plan["validate_logs_trail_arn"],"region":self.plan["region"],
            "interval_start":self.plan["validate_logs_start"],"interval_end":self.plan["validate_logs_end"],
            "periods":[{"start":self.plan["validate_logs_start"],"end":"2026-11-28T16:30:00Z",
                 "logging_claim":True,"s3_getobject_claim":True,
                 "config_sha256":"a"*64,"provenance_type":"aws_cloudtrail_configuration_event"},
                {"start":"2026-11-28T16:30:00Z","end":self.plan["validate_logs_end"],
                 "logging_claim":True,"s3_getobject_claim":True,
                 "config_sha256":"b"*64,"provenance_type":"local_snapshot"}]}
        self.trust={"schema":"AETHER-316/trust-v1",
              "receipt_url":"https://external-archive.example.org/receipts/aether316",
              "custodian_id":"custody316","custodian_public_key_pem":pub,
              "custodian_key_sha256":raw_hash(pub.encode()),
              "cli_record_sha256":sha(self.cli),"source_plan_sha256":sha(self.plan),
              "history_sha256":sha(self.history),"expected_head_sha256":"c"*64,
              "expected_sequence":1,
              "declared_source_roots":{"provider":"aws316","custodian":"archive316",
                    "clock":"clock316","owned_corpus":"git316"}}
        self.sign()
    def sign(self):
        self.pin=sha(self.trust)
        self.receipt={"schema":"AETHER-316/custody-ack-v1",
           "controller_id":"custody316","trust_plan_sha256":self.pin,
           "cli_record_sha256":sha(self.cli),"source_plan_sha256":sha(self.plan),
           "historical_config_sha256":sha(self.history),
           "cli_stdout_sha256":self.cli["stdout_sha256"],
           "cli_stderr_sha256":self.cli["stderr_sha256"],
           "sequence":1,"head_sha256":"c"*64,
           "receipt_nonce":"signed-custody-316-one"}
        self.receipt["signature_b64"]=base64.b64encode(
            self.key.sign(canonical(self.receipt))).decode()
    def check(self):
        return qualify(self.trust,self.pin,self.plan,self.bundle,self.evidence,
                      self.saved314,self.cli,self.history,self.receipt)
    def test_complete_signed_checkpoint_remains_hold(self):
        result=self.check()
        self.assertTrue(result["custodian_signature_matched"])
        self.assertFalse(result["independent_custody_verified"])
    def test_all_offline_records_parity(self):
        self.assertTrue(self.check()["local_crypto_and_object_parity"])
    def test_no_physical_act(self):
        self.assertFalse(self.check()["physical_act_allowed"])
    def test_declared_periods_contiguous(self):
        self.assertTrue(historical_coverage(self.history,self.plan)["declarations_contiguous"])
    def test_coverage_gap_declared(self):
        self.history["periods"][0]["s3_getobject_claim"]=False
        self.trust["history_sha256"]=sha(self.history);self.sign()
        result=self.check()
        self.assertFalse(result["selector_coverage_complete_as_declared"])
        self.assertEqual(result["declared_coverage_gap_periods"],[0])
    def test_period_gap_rejected(self):
        self.history["periods"][1]["start"]="2026-11-28T17:00:00Z"
        with self.assertRaisesRegex(ValueError,"HISTORY_GAP_OVERLAP_OR_ORDER"):
            historical_coverage(self.history,self.plan)
    def test_period_overlap_rejected(self):
        self.history["periods"][1]["start"]="2026-11-28T16:00:00Z"
        with self.assertRaisesRegex(ValueError,"HISTORY_GAP_OVERLAP_OR_ORDER"):
            historical_coverage(self.history,self.plan)
    def test_final_period_gap_rejected(self):
        self.history["periods"][1]["end"]="2026-11-28T17:00:00Z"
        with self.assertRaisesRegex(ValueError,"HISTORY_FINAL_GAP"):
            historical_coverage(self.history,self.plan)
    def test_false_boolean_rejected(self):
        self.history["periods"][0]["logging_claim"]="true"
        with self.assertRaisesRegex(ValueError,"HISTORY_SELECTOR_BOOLEAN_REQUIRED"):
            historical_coverage(self.history,self.plan)
    def test_receipt_signature_forged(self):
        self.receipt["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_SIGNATURE_INVALID"):self.check()
    def test_receipt_stdout_mismatch(self):
        self.receipt["cli_stdout_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"RECEIPT_BINDING_CHANGED:cli_stdout_sha256"):self.check()
    def test_receipt_highwater_mismatch(self):
        self.receipt["head_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"RECEIPT_BINDING_CHANGED:head_sha256"):self.check()
    def test_cli_source_changed(self):
        self.cli["stdout_sha256"]="f"*64
        with self.assertRaisesRegex(ValueError,"RECEIPT_BINDING_CHANGED:cli_record_sha256"):self.check()
    def test_plan_changed(self):
        self.plan["validate_logs_end"]="2026-11-28T19:00:00Z"
        with self.assertRaisesRegex(ValueError,"RECEIPT_BINDING_CHANGED:source_plan_sha256"):self.check()
    def test_declared_shared_roots(self):
        self.trust["declared_source_roots"]["custodian"]="aws316"
        self.pin=sha(self.trust)
        with self.assertRaisesRegex(ValueError,"DECLARED_SHARED_ANCESTRY"):self.check()
    def test_custodian_key_pin(self):
        self.trust["custodian_key_sha256"]="f"*64;self.pin=sha(self.trust)
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_KEY_PIN_INVALID"):self.check()
    def test_trust_pin_changed(self):
        self.pin="f"*64
        with self.assertRaisesRegex(ValueError,"TRUST_PIN_INVALID"):self.check()
    def test_remote_receipt_exact_bytes(self):
        raw=canonical(self.receipt);url=self.trust["receipt_url"]
        def collector(uri,hosts):
            self.assertEqual(uri,url)
            data={"schema":"AETHER-264/https-acquisition-v1","requested_url":url,
                  "host":"external-archive.example.org","pinned_ip":"8.8.8.8",
                  "dns_address_count":1,"tls_hostname_validation":True,
                  "status":200,"elapsed_ms":1,"raw_length":len(raw),
                  "raw_sha256":raw_hash(raw),"raw_b64":base64.b64encode(raw).decode()}
            return {**data,"observation_sha256":sha(data)}
        result=acquire_receipt(self.trust,self.pin,self.plan,self.bundle,
                 self.evidence,self.saved314,self.cli,self.history,collector)
        self.assertTrue(result["remote_receipt_fetched"])
        self.assertFalse(result["independent_custody_verified"])
    def test_invalid_historical_provenance(self):
        self.history["periods"][0]["provenance_type"]="magic"
        with self.assertRaisesRegex(ValueError,"HISTORY_PROVENANCE_UNKNOWN"):
            historical_coverage(self.history,self.plan)
if __name__=="__main__":unittest.main()
