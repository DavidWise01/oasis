import base64,json,sqlite3,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"305"))
from test_witness_challenge import Tests as PriorFixture
from remote_witness_acquisition import capture,audit,canon,sha,digest,validate_config,HIGHWATER

class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.db=Path(t.name)/"remote.sqlite"
        self.prior=PriorFixture(methodName="test_first_signed_acceptance")
        self.prior.setUp()
        self.plan=self.prior.plan
        self.packet=self.prior.packet()
        key=Ed25519PrivateKey.generate()
        self.highwater_key={"controller_id":"remote-highwater-306",
            "public_key_pem":key.public_key().public_bytes(
                serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()}
        self.claim={"schema":HIGHWATER,"controller_id":"remote-highwater-306",
            "witness_sequence":1,"witness_head_sha256":"c"*64,"packet_sha256":sha(self.packet),
            "challenge_nonce":self.packet["challenge"]["nonce"],
            "source_head_sha256":self.plan["source_head_sha256"],
            "receipt_nonce":"remote-highwater-nonce-306"}
        self.claim["signature_b64"]=base64.b64encode(key.sign(canon(self.claim))).decode()
        self.receipt_bytes=canon(self.claim)
        self.config={"schema":"AETHER-306/config-v1",
          "controller_url":"https://controller.example.org/response306",
          "witness_url":"https://witness.example.net/response306",
          "highwater_url":"https://archive.example.com/highwater306",
          "plan_sha256":sha(self.plan),"packet_sha256":sha(self.packet),
          "highwater_key":self.highwater_key,"highwater_key_sha256":sha(self.highwater_key),
          "highwater_receipt_sha256":digest(self.receipt_bytes),
          "expected_witness_seq":1,"expected_witness_head":"c"*64}
        self.pin=sha(self.config)
        self.responses={self.config["controller_url"]:canon(self.packet["controller_response"]),
                        self.config["witness_url"]:canon(self.packet["witness_response"]),
                        self.config["highwater_url"]:self.receipt_bytes}
    def collector(self,url,allowed):
        raw=self.responses[url]
        self.assertIn(url.split("/")[2],allowed)
        core={"schema":"AETHER-264/https-acquisition-v1",
              "requested_url":url,"host":url.split("/")[2],"pinned_ip":"8.8.8.8",
              "dns_address_count":1,"tls_hostname_validation":True,"status":200,
              "elapsed_ms":1,"raw_length":len(raw),"raw_sha256":digest(raw),
              "raw_b64":base64.b64encode(raw).decode()}
        return {**core,"observation_sha256":sha(core)}
    def capture(self,nonce="window-one-nonce-306"):
        return capture(self.db,self.config,self.pin,self.plan,self.packet,nonce,self.collector)
    def audit(self,seq=None,head=None):
        return audit(self.db,self.config,self.pin,self.plan,self.packet,seq,head)
    def test_signed_three_source_readback(self):
        result=self.capture()
        self.assertTrue(result["remote_preimages_and_signatures_matched"])
        self.assertFalse(result["independent_highwater_custody_verified"])
    def test_audit_one_window(self):
        self.capture()
        self.assertNotIn("RETAINED_OBSERVATION_INVALID",self.audit()["reasons"])
    def test_two_windows(self):
        self.capture();self.capture("window-two-nonce-306")
        self.assertEqual(self.audit()["windows"],2)
    def test_replay_rejected(self):
        self.capture()
        with self.assertRaisesRegex(ValueError,"WINDOW_NONCE_REPLAY"):self.capture()
    def test_third_window_rejected(self):
        self.capture();self.capture("window-two-nonce-306")
        with self.assertRaisesRegex(ValueError,"TWO_OBSERVATION_WINDOWS_ONLY"):
            self.capture("window-three-nonce-306")
    def test_controller_bytes_tampered(self):
        self.responses[self.config["controller_url"]]=b"forged"
        with self.assertRaisesRegex(ValueError,"REMOTE_PREIMAGE_CHANGED:controller"):self.capture()
    def test_witness_bytes_tampered(self):
        self.responses[self.config["witness_url"]]=b"forged"
        with self.assertRaisesRegex(ValueError,"REMOTE_PREIMAGE_CHANGED:witness"):self.capture()
    def test_highwater_digest_tampered(self):
        self.responses[self.config["highwater_url"]]=b"forged"
        with self.assertRaisesRegex(ValueError,"REMOTE_HIGHWATER_RAW_CHANGED"):self.capture()
    def test_highwater_signature_tampered(self):
        claim=dict(self.claim);claim["signature_b64"]="AAAA"
        raw=canon(claim)
        self.responses[self.config["highwater_url"]]=raw
        self.config["highwater_receipt_sha256"]=digest(raw);self.pin=sha(self.config)
        with self.assertRaisesRegex(ValueError,"SIGNATURE_INVALID"):self.capture()
    def test_source_packet_substituted(self):
        self.packet["challenge"]["nonce"]="altered-unique-challenge-nonce"
        with self.assertRaisesRegex(ValueError,"CONFIG_OR_SOURCE_PIN_INVALID"):self.capture()
    def test_unsafe_shared_hosts_rejected(self):
        self.config["witness_url"]="https://controller.example.org/other"
        self.pin=sha(self.config)
        with self.assertRaisesRegex(ValueError,"SHARED_HOST_ANCESTRY_RISK"):self.capture()
    def test_changed_highwater_key_pin(self):
        self.config["highwater_key_sha256"]="f"*64;self.pin=sha(self.config)
        with self.assertRaisesRegex(ValueError,"HIGHWATER_KEY_PIN_INVALID"):self.capture()
    def test_atomic_failure(self):
        self.responses[self.config["highwater_url"]]=b"corrupt"
        with self.assertRaises(ValueError):self.capture()
        self.assertEqual(self.audit()["windows"],0)
    def test_changed_journal_head(self):
        self.capture()
        with sqlite3.connect(self.db) as db:db.execute("UPDATE readback SET head=?",("f"*64,))
        self.assertIn("JOURNAL_HASH_INVALID",self.audit()["reasons"])
    def test_external_checkpoint_mismatch(self):
        self.capture()
        self.assertIn("EXTERNAL_ANCHOR_CHANGED",self.audit(1,"f"*64)["reasons"])
    def test_removed_checkpoint_detected(self):
        head=self.capture()["head_sha256"]
        with sqlite3.connect(self.db) as db:db.execute("DELETE FROM readback")
        self.assertIn("EXTERNAL_ANCHOR_REMOVED",self.audit(1,head)["reasons"])
    def test_changed_second_window_config(self):
        self.capture()
        self.config["expected_witness_head"]="d"*64;self.pin=sha(self.config)
        with self.assertRaisesRegex(ValueError,"CONFIG_CHANGED_BETWEEN_WINDOWS"):
            self.capture("window-two-nonce-306")
    def test_no_physical_act(self):
        self.capture();self.assertFalse(self.audit()["physical_act_allowed"])
if __name__=="__main__":unittest.main()
