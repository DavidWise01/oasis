import base64,copy,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from signed_capture import verify,assess,canonical,digest
class SignedCapture371(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,
   serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.history="a"*64
  self.checkpoint={"schema":"AETHER-371/signed-checkpoint-v1","log_id":"synthetic-log",
    "sequence":10,"history_sha256":self.history,
    "issued_utc_claim":"2026-11-30T13:00:00Z"}
  self.sign()
  self.trust={"schema":"AETHER-371/trust-plan-v1","service_key_pem":pem,
   "service_key_sha256":digest(pem.encode()),"checkpoint_sha256":digest(canonical(self.checkpoint)),
   "log_id":"synthetic-log","minimum_sequence":9}
  self.trust_pin=digest(canonical(self.trust))
  self.acq_plan={"schema":"AETHER-370/acquisition-plan-v1","source_id":"mirror-a",
   "url":"https://example.org/checkpoint","host":"example.org",
   "expected_body_sha256":digest(canonical(self.checkpoint)),
   "source_key_sha256":"b"*64,"max_bytes":4096,"timeout_seconds":5}
  self.acq_pin=digest(canonical(self.acq_plan))
  self.capture()
 def sign(self):
  self.checkpoint["signature_b64"]=base64.b64encode(
    self.key.sign(canonical({k:v for k,v in self.checkpoint.items() if k!="signature_b64"}))).decode()
 def capture(self):
  data=canonical(self.checkpoint)
  self.record={"schema":"AETHER-370/capture-v1","source_id":"mirror-a",
   "url":"https://example.org/checkpoint","source_key_sha256":"b"*64,
   "status":"PRESENT","error_code":None,"http_status":200,
   "content_sha256":digest(data),"body_b64":base64.b64encode(data).decode(),
   "retrieved_utc_claim":"2026-11-30T13:05:00Z",
   "transport_tls_policy":"SYSTEM_CA_HTTPS",
   "operational_authority":"HOLD","physical_act_allowed":False,
   "physical_qualification_percent":0,"independent_custody_verified":False,
   "trusted_timestamp_verified":False,"historical_finality_verified":False}
 def run_check(self):
  return verify(self.acq_plan,self.acq_pin,self.record,self.trust,self.trust_pin,self.history)
 def reject(self,reason):
  with self.assertRaisesRegex(ValueError,reason):self.run_check()
 def repin(self):
  self.trust["checkpoint_sha256"]=digest(canonical(self.checkpoint))
  self.trust_pin=digest(canonical(self.trust))
  self.acq_plan["expected_body_sha256"]=digest(canonical(self.checkpoint))
  self.acq_pin=digest(canonical(self.acq_plan))
  self.capture()
 def test_valid_synthetic_hold(self):
  a=self.run_check();self.assertTrue(a["signature_valid_against_caller_pinned_key"])
  self.assertFalse(a["independent_custody_verified"])
 def test_bad_capture_bytes(self):
  self.record["body_b64"]=base64.b64encode(b'altered').decode();self.reject("CAPTURE_HASH_MISMATCH")
 def test_unverified_transport(self):
  self.record["transport_tls_policy"]="INJECTED_TRANSPORT";self.reject("UNATTESTED_TRANSPORT")
 def test_missing_capture(self):
  self.record["status"]="REMOTE_UNAVAILABLE";self.reject("CAPTURE_SCHEMA|FAILURE_SCHEMA")
 def test_changed_trust_pin(self):
  self.trust_pin="f"*64;self.reject("TRUST_PLAN_PIN_CHANGED")
 def test_changed_acq_pin(self):
  self.acq_pin="f"*64;self.reject("PLAN_PIN_CHANGED")
 def test_bad_service_key_pin(self):
  self.trust["service_key_sha256"]="f"*64;self.trust_pin=digest(canonical(self.trust))
  self.reject("SERVICE_KEY_PIN_CHANGED")
 def test_forged_signature(self):
  self.checkpoint["signature_b64"]=base64.b64encode(b'x'*64).decode()
  self.repin();self.reject("SIGNATURE_INVALID")
 def test_bad_signature_base64(self):
  self.checkpoint["signature_b64"]="!!";self.repin();self.reject("SIGNATURE_INVALID")
 def test_changed_log_id(self):
  self.checkpoint["log_id"]="other";self.sign();self.repin();self.reject("LOG_ID_MISMATCH")
 def test_history_mismatch(self):
  self.checkpoint["history_sha256"]="f"*64;self.sign();self.repin();self.reject("HISTORY_MISMATCH")
 def test_sequence_rollback(self):
  self.checkpoint["sequence"]=8;self.sign();self.repin();self.reject("SEQUENCE_ROLLBACK")
 def test_boolean_sequence(self):
  self.checkpoint["sequence"]=True;self.sign();self.repin();self.reject("SEQUENCE_ROLLBACK")
 def test_bad_issued_format(self):
  self.checkpoint["issued_utc_claim"]="now";self.sign();self.repin();self.reject("ISSUED_TIME_FORMAT")
 def test_noncanonical_json(self):
  raw=b' '+canonical(self.checkpoint)
  self.record["body_b64"]=base64.b64encode(raw).decode()
  self.record["content_sha256"]=self.acq_plan["expected_body_sha256"]=digest(raw)
  self.acq_pin=digest(canonical(self.acq_plan))
  self.reject("NONCANONICAL_CAPTURE")
 def test_checkpoint_pin_mismatch(self):
  self.trust["checkpoint_sha256"]="e"*64;self.trust_pin=digest(canonical(self.trust))
  self.reject("CHECKPOINT_PIN_CHANGED")
 def test_extra_checkpoint_field(self):
  self.checkpoint["unexpected"]="x";self.repin();self.reject("CHECKPOINT_SCHEMA")
 def test_full_repin_counterexample(self):
  self.history="c"*64
  self.checkpoint["history_sha256"]=self.history
  self.key=Ed25519PrivateKey.generate()
  pem=self.key.public_key().public_bytes(serialization.Encoding.PEM,
   serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.trust["service_key_pem"]=pem
  self.trust["service_key_sha256"]=digest(pem.encode())
  self.sign();self.repin()
  a=self.run_check();self.assertTrue(a["checkpoint_pin_matches"])
  self.assertFalse(a["historical_finality_verified"])
 def test_classification_hold(self):
  self.assertEqual(self.run_check()["operational_authority"],"HOLD")
 def test_quarantine(self):
  result=assess(self.acq_plan,self.acq_pin,{},self.trust,self.trust_pin,self.history)
  self.assertEqual(result["classification"],"QUARANTINE_HOLD")
if __name__=="__main__":unittest.main()
