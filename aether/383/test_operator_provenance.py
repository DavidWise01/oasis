import base64,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from operator_provenance import canonical,digest,verify,assess

def pem(key):
 return key.public_key().public_bytes(serialization.Encoding.PEM,
  serialization.PublicFormat.SubjectPublicKeyInfo).decode()
def sign(key,item):
 item["signature_b64"]=base64.b64encode(key.sign(canonical(
  {k:v for k,v in item.items() if k!="signature_b64"}))).decode()
class Operator383(unittest.TestCase):
 def setUp(self):
  self.keys=[Ed25519PrivateKey.generate() for _ in range(4)]
  self.trust={"schema":"AETHER-383/trust-v1","operator_id":"synthetic-log",
   "operator_domain":"log.example.org","identity_key_pem":pem(self.keys[0]),
   "identity_key_sha256":digest(pem(self.keys[0]).encode()),
   "log_key_pem":pem(self.keys[1]),
   "log_key_sha256":digest(pem(self.keys[1]).encode()),"checkpoint_sha256":"a"*64,
   "observers":[{"source_id":f"observer-{i}",
     "key_pem":pem(self.keys[i+2]),"key_sha256":digest(pem(self.keys[i+2]).encode())}
     for i in (0,1)]}
  self.identity={"schema":"AETHER-383/identity-v1","operator_id":"synthetic-log",
   "operator_domain":"log.example.org","log_key_sha256":self.trust["log_key_sha256"],
   "checkpoint_sha256":"a"*64,"published_utc_claim":"2026-11-10T10:00:00Z",
   "record_id":"synthetic-record-001"}
  sign(self.keys[0],self.identity)
  self.observations=[{"schema":"AETHER-383/observation-v1",
    "source_id":f"observer-{i}","identity_sha256":digest(canonical(self.identity)),
    "checkpoint_sha256":"a"*64,"observed_utc_claim":"2026-11-15T10:00:00Z"}
    for i in (0,1)]
  for i,item in enumerate(self.observations):sign(self.keys[i+2],item)
  self.pin=digest(canonical(self.trust));self.challenge="2026-11-20T10:00:00Z"
 def check(self):return verify(self.trust,self.pin,self.identity,self.observations,self.challenge)
 def reject(self,why):
  with self.assertRaisesRegex(ValueError,why):self.check()
 def repin(self):self.pin=digest(canonical(self.trust))
 def resign(self):
  sign(self.keys[0],self.identity)
  for i,item in enumerate(self.observations):
   item["identity_sha256"]=digest(canonical(self.identity))
   sign(self.keys[i+2],item)
 def test_valid_hold(self):
  x=self.check();self.assertEqual(x["signed_observer_claims_valid"],2)
  self.assertFalse(x["operator_identity_authenticated"])
 def test_frozen_pin(self):self.pin="f"*64;self.reject("FROZEN_TRUST_CHANGED")
 def test_swapped_log_key_pin(self):
  self.trust["log_key_sha256"]="f"*64;self.repin();self.reject("KEY_PIN_CHANGED")
 def test_swapped_identity_key_pin(self):
  self.trust["identity_key_sha256"]="f"*64;self.repin();self.reject("KEY_PIN_CHANGED")
 def test_reused_operator_log_key(self):
  self.trust["log_key_pem"]=self.trust["identity_key_pem"]
  self.trust["log_key_sha256"]=self.trust["identity_key_sha256"];self.repin()
  self.reject("REUSED_IDENTITY_LOG_KEY")
 def test_duplicate_observer_id(self):
  self.trust["observers"][1]["source_id"]="observer-0";self.repin();self.reject("OBSERVER_ID")
 def test_reused_observer_key(self):
  self.trust["observers"][1]["key_pem"]=self.trust["observers"][0]["key_pem"]
  self.trust["observers"][1]["key_sha256"]=self.trust["observers"][0]["key_sha256"]
  self.repin();self.reject("REUSED_OBSERVER_KEY")
 def test_missing_observer(self):self.observations.pop();self.reject("OBSERVATION_COUNT")
 def test_repeated_observer(self):
  self.observations[1]["source_id"]="observer-0";self.reject("OBSERVER_DUPLICATE_OR_UNKNOWN")
 def test_identity_domain_fork(self):
  self.identity["operator_domain"]="other.example.org";self.reject("IDENTITY_BINDING")
 def test_identity_checkpoint_fork(self):
  self.identity["checkpoint_sha256"]="f"*64;self.reject("IDENTITY_BINDING")
 def test_identity_signature_forged(self):
  self.identity["signature_b64"]=base64.b64encode(b"x"*64).decode()
  self.reject("SIGNATURE_INVALID")
 def test_observation_signature_forged(self):
  self.observations[0]["signature_b64"]=base64.b64encode(b"x"*64).decode()
  self.reject("SIGNATURE_INVALID")
 def test_observation_claim_fork(self):
  self.observations[0]["checkpoint_sha256"]="f"*64;self.reject("OBSERVATION_BINDING")
 def test_observation_identity_hash_fork(self):
  self.observations[0]["identity_sha256"]="f"*64;self.reject("OBSERVATION_BINDING")
 def test_bad_record_id(self):self.identity["record_id"]="a";self.reject("RECORD_ID")
 def test_post_event_publication(self):
  self.identity["published_utc_claim"]="2026-11-22T10:00:00Z"
  self.reject("PUBLICATION_NOT_PRE_CHALLENGE")
 def test_prepublication_observation(self):
  self.observations[0]["observed_utc_claim"]="2026-11-09T10:00:00Z"
  self.reject("OBSERVATION_TIME_ORDER")
 def test_post_event_observation(self):
  self.observations[0]["observed_utc_claim"]="2026-11-21T10:00:00Z"
  self.reject("OBSERVATION_TIME_ORDER")
 def test_impossible_date(self):
  self.identity["published_utc_claim"]="2026-02-30T10:00:00Z"
  self.reject("UTC_CALENDAR")
 def test_extra_identity_field(self):
  self.identity["override"]=True;self.reject("IDENTITY_SCHEMA")
 def test_controller_repin_rejected_fixed_anchor(self):
  self.trust["operator_domain"]="replacement.example.org"
  self.reject("FROZEN_TRUST_CHANGED")
 def test_all_input_controller_repin_counterexample(self):
  self.keys=[Ed25519PrivateKey.generate() for _ in range(4)]
  self.trust["operator_id"]="replacement-log"
  self.trust["operator_domain"]="replacement.example.org"
  self.trust["identity_key_pem"]=pem(self.keys[0])
  self.trust["identity_key_sha256"]=digest(pem(self.keys[0]).encode())
  self.trust["log_key_pem"]=pem(self.keys[1])
  self.trust["log_key_sha256"]=digest(pem(self.keys[1]).encode())
  self.trust["checkpoint_sha256"]="c"*64
  for i,item in enumerate(self.trust["observers"]):
   item["key_pem"]=pem(self.keys[i+2])
   item["key_sha256"]=digest(pem(self.keys[i+2]).encode())
  self.identity["operator_id"]="replacement-log"
  self.identity["operator_domain"]="replacement.example.org"
  self.identity["log_key_sha256"]=self.trust["log_key_sha256"]
  self.identity["checkpoint_sha256"]="c"*64
  for item in self.observations:item["checkpoint_sha256"]="c"*64
  self.resign();self.repin()
  x=self.check();self.assertTrue(x["operator_signature_valid_against_caller_pin"])
  self.assertFalse(x["independent_custody_verified"])
 def test_quarantine(self):
  x=assess({},self.pin,self.identity,self.observations,self.challenge)
  self.assertEqual(x["classification"],"QUARANTINE_HOLD")
  self.assertFalse(x["physical_act_allowed"])
if __name__=="__main__":unittest.main()
