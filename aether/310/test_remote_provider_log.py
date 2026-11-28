import base64,copy,json,sqlite3,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"309"))
from test_signed_provider_receipt import Phase309
from remote_provider_log import capture,audit,sha,canon,digest,LOG,ANCHOR

def pair():
    key=Ed25519PrivateKey.generate()
    pem=key.public_key().public_bytes(
       serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return key,pem
def signed(key,obj):
    obj=dict(obj)
    obj["signature_b64"]=base64.b64encode(key.sign(canon(obj))).decode()
    return obj

class RemoteProviderTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.db=Path(t.name)/"310.sqlite"
        fixture=Phase309();fixture.setUp()
        self.scope=fixture.scope;self.config=fixture.config;self.identity=fixture.identity
        self.first=fixture.first;self.second=fixture.second
        self.trust=fixture.trust;self.trust_pin=fixture.pin;self.receipt=fixture.receipt
        self.provider_sk,self.provider_pem=pair()
        self.anchor_sk,self.anchor_pem=pair()
        self.log=signed(self.provider_sk,{"schema":LOG,
             "service_controller_claim":"provider-log-310",
             "source_head_sha256":self.scope["source_head_sha256"],
             "object_version":self.scope["version"],
             "object_sha256":self.receipt["object_sha256"],
             "request_id_first":self.first["aws_request_id"],
             "request_id_second":self.second["aws_request_id"],
             "readback_sha256_first":sha(self.first),
             "readback_sha256_second":sha(self.second)})
        self.anchor=signed(self.anchor_sk,{"schema":ANCHOR,
             "custodian_controller_claim":"remote-anchor-310",
             "sequence":4,"head_sha256":"c"*64,
             "provider_log_sha256":sha(self.log),
             "custodian_receipt_sha256":sha(self.receipt)})
        self.plan={"schema":"AETHER-310/plan-v1",
             "receipt_url":"https://custody.example.org/aether310/receipt",
             "provider_log_url":"https://providerlog.example.net/aether310/log",
             "remote_anchor_url":"https://archive.example.com/aether310/anchor",
             "receipt_sha256":digest(canon(self.receipt)),
             "provider_log_sha256":digest(canon(self.log)),
             "remote_anchor_sha256":digest(canon(self.anchor)),
             "trust_sha256":self.trust_pin,
             "source_graph_sha256":self.trust["source_graph_sha256"],
             "provider_log_key_pem":self.provider_pem,
             "remote_anchor_key_pem":self.anchor_pem,
             "provider_log_key_sha256":digest(self.provider_pem.encode()),
             "remote_anchor_key_sha256":digest(self.anchor_pem.encode()),
             "expected_anchor_sequence":4,"expected_anchor_head_sha256":"c"*64}
        self.pin=sha(self.plan)
        self.responses={self.plan["receipt_url"]:canon(self.receipt),
             self.plan["provider_log_url"]:canon(self.log),
             self.plan["remote_anchor_url"]:canon(self.anchor)}
    def collector(self,url,allowed):
        self.assertIn(url.split("/")[2],allowed)
        raw=self.responses[url]
        core={"schema":"AETHER-264/https-acquisition-v1",
             "requested_url":url,"host":url.split("/")[2],
             "pinned_ip":"8.8.8.8","dns_address_count":1,
             "tls_hostname_validation":True,"status":200,"elapsed_ms":1,
             "raw_length":len(raw),"raw_sha256":digest(raw),
             "raw_b64":base64.b64encode(raw).decode()}
        return {**core,"observation_sha256":sha(core)}
    def capture(self,nonce="first-310-capture-nonce"):
        return capture(self.db,self.plan,self.pin,self.scope,self.config,self.identity,
          self.first,self.second,self.trust,self.trust_pin,self.receipt,nonce,self.collector)
    def audit(self,seq=None,head=None):
        return audit(self.db,self.plan,self.pin,self.scope,self.config,self.identity,
          self.first,self.second,self.trust,self.trust_pin,self.receipt,seq,head)
    def test_readback_signed_source_match(self):
        result=self.capture()
        self.assertTrue(result["remote_preimages_and_signed_claims_matched"])
        self.assertFalse(result["provider_log_authenticity_verified"])
    def test_recovery_chain(self):
        self.capture()
        self.assertNotIn("HISTORICAL_OBSERVATION_INVALID",self.audit()["reasons"])
    def test_second_window(self):
        self.capture();self.capture("second-310-capture-nonce")
        self.assertEqual(self.audit()["windows"],2)
    def test_replay_guard(self):
        self.capture()
        with self.assertRaisesRegex(ValueError,"CAPTURE_NONCE_REPLAY"):self.capture()
    def test_third_window_guard(self):
        self.capture();self.capture("second-310-capture-nonce")
        with self.assertRaisesRegex(ValueError,"TWO_WINDOWS_ONLY"):
            self.capture("third-310-capture-nonce")
    def test_remote_receipt_changed(self):
        self.responses[self.plan["receipt_url"]]=b"wrong"
        with self.assertRaisesRegex(ValueError,"REMOTE_BYTES_PIN_CHANGED:receipt"):
            self.capture()
    def test_remote_log_changed(self):
        self.responses[self.plan["provider_log_url"]]=b"wrong"
        with self.assertRaisesRegex(ValueError,"REMOTE_BYTES_PIN_CHANGED:provider_log"):
            self.capture()
    def test_remote_anchor_changed(self):
        self.responses[self.plan["remote_anchor_url"]]=b"wrong"
        with self.assertRaisesRegex(ValueError,"REMOTE_BYTES_PIN_CHANGED:remote_anchor"):
            self.capture()
    def test_forged_provider_log_signature(self):
        log=dict(self.log);log["signature_b64"]="AAAA"
        raw=canon(log);self.responses[self.plan["provider_log_url"]]=raw
        self.plan["provider_log_sha256"]=digest(raw);self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"INVALID_SIGNATURE:provider_log"):self.capture()
    def test_mismatched_request_id(self):
        log=dict(self.log);log["request_id_first"]="other-request-310"
        raw=canon(log);self.responses[self.plan["provider_log_url"]]=raw
        self.plan["provider_log_sha256"]=digest(raw);self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"PROVIDER_LOG_BINDING_CHANGED:request_id_first"):
            self.capture()
    def test_forged_anchor_signature(self):
        anchor=dict(self.anchor);anchor["signature_b64"]="AAAA"
        raw=canon(anchor);self.responses[self.plan["remote_anchor_url"]]=raw
        self.plan["remote_anchor_sha256"]=digest(raw);self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"INVALID_SIGNATURE:remote_anchor"):
            self.capture()
    def test_shared_service_host(self):
        self.plan["remote_anchor_url"]="https://custody.example.org/other"
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"SHARED_ENDPOINT_HOST"):self.capture()
    def test_shared_key_roles(self):
        self.plan["remote_anchor_key_pem"]=self.provider_pem
        self.plan["remote_anchor_key_sha256"]=digest(self.provider_pem.encode())
        self.pin=sha(self.plan)
        with self.assertRaisesRegex(ValueError,"SAME_KEY_MULTIPLE_ROLES"):self.capture()
    def test_plan_pin_mismatch(self):
        self.pin="f"*64
        with self.assertRaisesRegex(ValueError,"PLAN_PIN_OR_TRUST_CHANGED"):self.capture()
    def test_rollback_external_pin(self):
        self.capture()
        self.assertIn("EXTERNAL_ANCHOR_CHANGED",self.audit(1,"f"*64)["reasons"])
    def test_removed_external_anchor(self):
        head=self.capture()["head_sha256"]
        with sqlite3.connect(self.db) as db:db.execute("DELETE FROM window")
        self.assertIn("EXTERNAL_ANCHOR_REMOVED",self.audit(1,head)["reasons"])
    def test_record_corruption(self):
        self.capture()
        with sqlite3.connect(self.db) as db:db.execute("UPDATE window SET head=?",("f"*64,))
        self.assertIn("JOURNAL_HASH_INVALID",self.audit()["reasons"])
    def test_failed_remote_fetch_atomic(self):
        self.responses[self.plan["remote_anchor_url"]]=b"changed"
        with self.assertRaises(ValueError):self.capture()
        self.assertEqual(self.audit()["windows"],0)
    def test_hard_hold(self):
        self.capture()
        self.assertFalse(self.audit()["physical_act_allowed"])
        self.assertEqual(self.audit()["physical_qualification_percent"],0)

if __name__=="__main__":unittest.main()
