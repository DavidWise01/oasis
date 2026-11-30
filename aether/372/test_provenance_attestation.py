import base64,copy,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from provenance_attestation import qualify,assess,sha,rawsha,canon,HOLD
def pem(key):
 return key.public_key().public_bytes(serialization.Encoding.PEM,
  serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class Provenance372(unittest.TestCase):
 def setUp(self):
  self.log=Ed25519PrivateKey.generate()
  self.issuer=Ed25519PrivateKey.generate()
  self.capture="a"*64
  self.assertion={"schema":"AETHER-372/provenance-assertion-v1",
    "log_id":"synthetic-372","log_key_sha256":rawsha(pem(self.log).encode()),
    "capture_sha256":self.capture,"issued_utc_claim":"2026-11-30T14:00:00Z",
    "issuer_claim":"synthetic-provenance"}
  self.transport={"schema":"AETHER-372/transport-claim-v1",
    "source_host":"log.example.org","capture_sha256":self.capture,
    "tls_status_claim":"SYSTEM_CA_VALIDATED","connection_id":"synthetic-connection",
    "transport_utc_claim":"2026-11-30T14:00:00Z"}
  self.sign()
  self.plan={"schema":"AETHER-372/provenance-plan-v1",
    "log_id":"synthetic-372","log_key_pem":pem(self.log),
    "log_key_sha256":rawsha(pem(self.log).encode()),
    "provenance_key_pem":pem(self.issuer),
    "provenance_key_sha256":rawsha(pem(self.issuer).encode()),
    "assertion_sha256":sha(self.assertion),"transport_sha256":sha(self.transport),
    "capture_sha256":self.capture,"source_host":"log.example.org",
    "trust_root_claim":"synthetic-local-pin"}
  self.pin=sha(self.plan);self.external=sha(self.assertion)
 def sign(self):
  for obj in (self.assertion,self.transport):
   body={k:v for k,v in obj.items() if k!="signature_b64"}
   obj["signature_b64"]=base64.b64encode(self.issuer.sign(canon(body))).decode()
 def rebind(self):
  self.plan["assertion_sha256"]=sha(self.assertion)
  self.plan["transport_sha256"]=sha(self.transport)
  self.external=sha(self.assertion)
  self.pin=sha(self.plan)
 def check(self):return qualify(self.plan,self.pin,self.assertion,self.transport,self.external)
 def reject(self,code):
  with self.assertRaisesRegex(ValueError,code):self.check()
 def test_valid_synthetic_still_hold(self):
  a=self.check();self.assertTrue(a["synthetic_key_provenance_signature_valid"])
  self.assertFalse(a["transport_attestation_authenticated"])
  self.assertFalse(a["independent_key_provenance_authenticated"])
  self.assertEqual(a["operational_authority"],"HOLD")
 def test_assertion_mutated(self):
  self.assertion["capture_sha256"]="f"*64;self.reject("EXTERNAL_ASSERTION_PIN_CHANGED")
 def test_transport_mutated(self):
  self.transport["connection_id"]="attacker-replay";self.reject("TRANSPORT_PIN_CHANGED")
 def test_external_anchor_changed(self):
  self.external="f"*64;self.reject("EXTERNAL_ASSERTION_PIN_CHANGED")
 def test_plan_pin_changed(self):
  self.pin="f"*64;self.reject("PLAN_PIN_CHANGED")
 def test_log_key_pin_changed(self):
  self.plan["log_key_sha256"]="f"*64;self.pin=sha(self.plan);self.reject("KEY_PIN_CHANGED")
 def test_provenance_key_pin_changed(self):
  self.plan["provenance_key_sha256"]="f"*64;self.pin=sha(self.plan);self.reject("KEY_PIN_CHANGED")
 def test_reused_signing_key(self):
  self.plan["provenance_key_pem"]=self.plan["log_key_pem"]
  self.plan["provenance_key_sha256"]=self.plan["log_key_sha256"]
  self.pin=sha(self.plan);self.reject("REUSED_KEY")
 def test_forged_assertion_signature(self):
  self.assertion["signature_b64"]=base64.b64encode(b'x'*64).decode()
  self.rebind();self.reject("SIGNATURE_INVALID")
 def test_forged_transport_signature(self):
  self.transport["signature_b64"]=base64.b64encode(b'x'*64).decode()
  self.rebind();self.reject("SIGNATURE_INVALID")
 def test_assertion_log_binding(self):
  self.assertion["log_id"]="other-log";self.sign();self.rebind();self.reject("ASSERTION_BINDING_CHANGED")
 def test_assertion_capture_binding(self):
  self.assertion["capture_sha256"]="f"*64;self.sign();self.rebind();self.reject("ASSERTION_BINDING_CHANGED")
 def test_transport_host_binding(self):
  self.transport["source_host"]="other.example.org";self.sign();self.rebind()
  self.reject("TRANSPORT_BINDING_CHANGED")
 def test_transport_capture_binding(self):
  self.transport["capture_sha256"]="f"*64;self.sign();self.rebind()
  self.reject("TRANSPORT_BINDING_CHANGED")
 def test_transport_status_claim(self):
  self.transport["tls_status_claim"]="UNVERIFIED";self.sign();self.rebind()
  self.reject("TRANSPORT_BINDING_CHANGED")
 def test_time_claim_format(self):
  self.assertion["issued_utc_claim"]="yesterday";self.sign();self.rebind()
  self.reject("TIME_CLAIM_FORMAT")
 def test_transport_time_format(self):
  self.transport["transport_utc_claim"]="yesterday";self.sign();self.rebind()
  self.reject("TRANSPORT_TIME_FORMAT")
 def test_short_connection_id(self):
  self.transport["connection_id"]="abc";self.sign();self.rebind()
  self.reject("CONNECTION_ID")
 def test_missing_transport_field(self):
  self.transport.pop("connection_id");self.rebind();self.reject("TRANSPORT_SCHEMA")
 def test_full_controller_repin_counterexample(self):
  self.log=Ed25519PrivateKey.generate();self.issuer=Ed25519PrivateKey.generate()
  self.capture="c"*64
  self.assertion["capture_sha256"]=self.capture
  self.assertion["log_key_sha256"]=rawsha(pem(self.log).encode())
  self.transport["capture_sha256"]=self.capture
  self.plan["log_key_pem"]=pem(self.log)
  self.plan["log_key_sha256"]=rawsha(pem(self.log).encode())
  self.plan["provenance_key_pem"]=pem(self.issuer)
  self.plan["provenance_key_sha256"]=rawsha(pem(self.issuer).encode())
  self.plan["capture_sha256"]=self.capture
  self.sign();self.rebind()
  a=self.check()
  self.assertTrue(a["synthetic_transport_claim_signature_valid"])
  self.assertFalse(a["historical_finality_verified"])
 def test_quarantine_preserves_hold(self):
  a=assess({},self.pin,self.assertion,self.transport,self.external)
  self.assertEqual(a["classification"],"QUARANTINE_HOLD")
  self.assertFalse(a["physical_act_allowed"])
if __name__=="__main__":unittest.main()
