import base64,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from external_publication import assess,canon,digest,sha,verify
class Publication363(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  pub=self.key.public_key().public_bytes(serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.history="a"*64
  self.pub={"schema":"AETHER-363/publication-v1","publication_id":"synthetic-363",
    "sequence":8,"previous_sha256":"b"*64,"history_sha256":self.history,
    "issued_utc_claim":"2026-11-29T12:00:00Z"}
  self.sign()
  self.plan={"schema":"AETHER-363/export-plan-v1","service_public_pem":pub,
    "service_key_sha256":digest(pub.encode()),"publication_sha256":sha(self.pub),
    "publication_id":"synthetic-363","minimum_sequence":7,
    "channels":["channel-a","channel-b"]}
  self.pin=sha(self.plan)
  self.cap=[self.capture(i) for i in range(2)]
 def sign(self):
  body={k:v for k,v in self.pub.items() if k!="signature_b64"}
  self.pub["signature_b64"]=base64.b64encode(self.key.sign(canon(body))).decode()
 def capture(self,i):
  return {"schema":"AETHER-363/capture-v1","channel":["channel-a","channel-b"][i],
   "publication_sha256":sha(self.pub),
   "publication_bytes_b64":base64.b64encode(canon(self.pub)).decode(),
   "retrieved_utc_claim":"2026-11-29T13:00:00Z",
   "source_claim":["synthetic-mirror-a","synthetic-mirror-b"][i]}
 def run_check(self):return verify(self.plan,self.pin,self.pub,*self.cap,self.history)
 def repin(self):
  self.plan["publication_sha256"]=sha(self.pub);self.pin=sha(self.plan)
  self.cap=[self.capture(i) for i in range(2)]
 def test_valid_export_still_hold(self):
  a=self.run_check();self.assertTrue(a["offline_signature_valid"])
  self.assertFalse(a["live_retrieval_verified"]);self.assertEqual(a["operational_authority"],"HOLD")
 def test_modified_publication(self):
  self.pub["sequence"]=9
  with self.assertRaises(ValueError):self.run_check()
 def test_modified_capture_byte(self):
  self.cap[0]["publication_bytes_b64"]=base64.b64encode(b"wrong").decode()
  with self.assertRaisesRegex(ValueError,"CAPTURE_BYTES_MISMATCH"):self.run_check()
 def test_wrong_channel(self):
  self.cap[0]["channel"]="channel-b"
  with self.assertRaisesRegex(ValueError,"CAPTURE_CHANNEL"):self.run_check()
 def test_reused_source(self):
  self.cap[1]["source_claim"]=self.cap[0]["source_claim"]
  with self.assertRaisesRegex(ValueError,"REUSED_SOURCE_CLAIM"):self.run_check()
 def test_wrong_history(self):
  with self.assertRaisesRegex(ValueError,"ANCESTRY_OR_HISTORY_MISMATCH"):
   verify(self.plan,self.pin,self.pub,*self.cap,"c"*64)
 def test_wrong_plan_pin(self):
  with self.assertRaisesRegex(ValueError,"PLAN_PIN_CHANGED"):
   verify(self.plan,"0"*64,self.pub,*self.cap,self.history)
 def test_replaced_service_key(self):
  self.plan["service_key_sha256"]="0"*64;self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"SERVICE_KEY_PIN_CHANGED"):self.run_check()
 def test_bad_signature(self):
  self.pub["signature_b64"]=base64.b64encode(b"x"*64).decode();self.repin()
  with self.assertRaisesRegex(ValueError,"PUBLICATION_SIGNATURE_INVALID"):self.run_check()
 def test_sequence_floor(self):
  self.pub["sequence"]=6;self.sign();self.repin()
  with self.assertRaisesRegex(ValueError,"PUBLICATION_SEQUENCE"):self.run_check()
 def test_epoch_boolean_rejected(self):
  self.pub["sequence"]=True;self.sign();self.repin()
  with self.assertRaisesRegex(ValueError,"PUBLICATION_SEQUENCE"):self.run_check()
 def test_repin_all_inputs_counterexample(self):
  self.pub["history_sha256"]="c"*64;self.sign();self.repin()
  a=verify(self.plan,self.pin,self.pub,*self.cap,"c"*64)
  self.assertFalse(a["independent_control_verified"])
 def test_malformed_capture_base64(self):
  self.cap[1]["publication_bytes_b64"]="!!"
  with self.assertRaisesRegex(ValueError,"CAPTURE_BASE64_INVALID"):self.run_check()
 def test_capture_digest_mismatch(self):
  self.cap[1]["publication_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"CAPTURE_DIGEST_MISMATCH"):self.run_check()
 def test_bad_time_claim(self):
  self.pub["issued_utc_claim"]="yesterday";self.sign();self.repin()
  with self.assertRaisesRegex(ValueError,"PUBLICATION_TIME_FORMAT"):self.run_check()
 def test_no_operational_authority(self):
  self.assertFalse(assess(self.plan,self.pin,self.pub,*self.cap,self.history)["physical_act_allowed"])
 def test_malformed_plan_quarantined(self):
  self.assertEqual(assess({},self.pin,self.pub,*self.cap,self.history)["classification"],"QUARANTINE_HOLD")
if __name__=="__main__":unittest.main()
