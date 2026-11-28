import base64,copy,json,sqlite3,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"308"))
from test_provider_version_readback import VersionedReadback
from signed_provider_receipt import check,append,audit,canon,sha,ZERO

class Phase309(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.db=Path(temp.name)/"aether309.sqlite"
        fixture=VersionedReadback()
        fixture.setUp()
        self.scope=fixture.scope
        self.config=fixture.config
        self.identity=fixture.identity
        self.first=fixture.frozen()
        fixture.headers["x-amz-request-id"]="mock-request-309-second"
        self.second=fixture.frozen()
        self.key=Ed25519PrivateKey.generate()
        pub=self.key.public_key().public_bytes(serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        self.graph={"provider_root":"provider","custodian_root":"custodian",
                    "clock_root":"clock","parents":{
                        "provider":["aws"],"aws":[],"custodian":["archive"],
                        "archive":[],"clock":["time"],"time":[]}}
        self.trust={"schema":"AETHER-309/trust-plan-v1","custodian_id":"custodian309",
                    "custodian_public_key_pem":pub,
                    "provider_account":"123456789012","source_graph":self.graph,
                    "source_graph_sha256":sha(self.graph),
                    "provider_request_id_first":self.first["aws_request_id"],
                    "provider_request_id_second":self.second["aws_request_id"],
                    "receipt_nonce":"custodian309-nonce-first",
                    "previous_receipt_sha256":ZERO}
        self.sign_receipt()
    def sign_receipt(self):
        self.pin=sha(self.trust)
        self.receipt={"schema":"AETHER-309/signed-provider-receipt-v1",
          "custodian_id":self.trust["custodian_id"],"trust_plan_sha256":self.pin,
          "scope_sha256":sha(self.scope),"sts_evidence_sha256":sha(self.identity),
          "first_readback_sha256":sha(self.first),
          "second_readback_sha256":sha(self.second),
          "object_sha256":self.config["object_raw_sha256"],
          "object_version":self.scope["version"],"object_length":self.config["object_length"],
          "source_head_sha256":self.scope["source_head_sha256"],
          "provider_request_id_first":self.first["aws_request_id"],
          "provider_request_id_second":self.second["aws_request_id"],
          "source_graph_sha256":self.trust["source_graph_sha256"],
          "receipt_nonce":self.trust["receipt_nonce"],
          "previous_receipt_sha256":self.trust["previous_receipt_sha256"]}
        self.receipt["signature_b64"]=base64.b64encode(self.key.sign(canon(self.receipt))).decode()
    def accepted(self):
        return append(self.db,self.scope,self.config,self.identity,self.first,
                      self.second,self.trust,self.pin,self.receipt)
    def test_valid_signed_receipt_held(self):
        result=self.accepted()
        self.assertTrue(result["receipt_signature_valid"])
        self.assertFalse(result["independent_external_custody_verified"])
    def test_audit_one_record(self):
        self.accepted()
        self.assertEqual(audit(self.db)["rows"],1)
    def test_repeated_nonce_blocked(self):
        self.accepted()
        with self.assertRaisesRegex(ValueError,"RECEIPT_NONCE_REPLAY"):self.accepted()
    def test_forged_custodian_signature(self):
        self.receipt["signature_b64"]="AAAA"
        with self.assertRaisesRegex(ValueError,"CUSTODIAN_SIGNATURE_INVALID"):self.accepted()
    def test_provider_request_id_first_changed(self):
        self.first["aws_request_id"]="changed-309-first"
        with self.assertRaisesRegex(ValueError,"AWS_REQUEST_ID_DIVERGENCE"):self.accepted()
    def test_provider_request_id_second_changed(self):
        self.second["aws_request_id"]="changed-309-second"
        with self.assertRaisesRegex(ValueError,"AWS_REQUEST_ID_DIVERGENCE"):self.accepted()
    def test_custodian_receipt_request_binding_changed(self):
        self.receipt["provider_request_id_second"]="other-request"
        with self.assertRaisesRegex(ValueError,"RECEIPT_BINDING_INVALID"):self.accepted()
    def test_s3_object_version_changed(self):
        self.second["object_version"]="different-version"
        with self.assertRaisesRegex(ValueError,"VERSION_OR_ENCODING_CHANGED"):self.accepted()
    def test_s3_object_bytes_changed(self):
        self.second["raw_body_b64"]=base64.b64encode(b"substitution").decode()
        with self.assertRaisesRegex(ValueError,"VERSIONED_OBJECT_BYTES_CHANGED"):self.accepted()
    def test_sts_calling_account_conflict(self):
        self.trust["provider_account"]="999999999999";self.sign_receipt()
        with self.assertRaisesRegex(ValueError,"STS_CALLER_ACCOUNT_CONFLICT"):self.accepted()
    def test_shared_source_ancestry(self):
        self.graph["parents"]["custodian"]=["aws"]
        self.trust["source_graph_sha256"]=sha(self.graph)
        self.sign_receipt()
        with self.assertRaisesRegex(ValueError,"DECLARED_SHARED_ANCESTRY"):self.accepted()
    def test_ancestry_cycle(self):
        self.graph["parents"]["aws"]=["provider"]
        self.trust["source_graph_sha256"]=sha(self.graph)
        self.sign_receipt()
        with self.assertRaisesRegex(ValueError,"ANCESTRY_CYCLE"):self.accepted()
    def test_ancestry_graph_pin(self):
        self.trust["source_graph_sha256"]="f"*64;self.sign_receipt()
        with self.assertRaisesRegex(ValueError,"GRAPH_PIN_INVALID"):self.accepted()
    def test_trust_pin_conflict(self):
        self.pin="f"*64
        with self.assertRaisesRegex(ValueError,"TRUST_PIN_INVALID"):self.accepted()
    def test_different_aws_requests_required(self):
        self.trust["provider_request_id_second"]=self.first["aws_request_id"]
        self.sign_receipt()
        with self.assertRaisesRegex(ValueError,"REPEATED_PROVIDER_REQUEST_ID"):self.accepted()
    def test_highwater_pin_detects_rewrite(self):
        self.accepted()
        self.assertIn("EXTERNAL_HIGHWATER_CHANGED",audit(self.db,1,"f"*64)["reasons"])
    def test_highwater_pin_detects_delete(self):
        result=self.accepted()
        with sqlite3.connect(self.db) as db:db.execute("DELETE FROM receipt")
        self.assertIn("EXTERNAL_HIGHWATER_REMOVED",
                      audit(self.db,1,result["ledger_head_sha256"])["reasons"])
    def test_hash_tamper_detected(self):
        self.accepted()
        with sqlite3.connect(self.db) as db:db.execute("UPDATE receipt SET head=?",("f"*64,))
        self.assertIn("HISTORICAL_ENTRY_CHANGED",audit(self.db)["reasons"])
    def test_no_physical_act(self):
        self.assertFalse(self.accepted()["physical_act_allowed"])

if __name__=="__main__":unittest.main()
