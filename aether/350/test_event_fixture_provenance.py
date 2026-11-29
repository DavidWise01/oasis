import base64,copy,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from event_fixture_provenance import qualify,canon,sha,rawsha
def pem(k):return k.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class FixtureProvenance350(unittest.TestCase):
 def setUp(self):
  self.private=Ed25519PrivateKey.generate()
  self.prev={"schema":"AETHER-349/witness-v1","head":"prior-witness-349"}
  self.fields={"mode":"retentionMode","retain_until":"retainUntilDate"}
  self.fixture={"schema":"AETHER-350/event-fixture-v1",
   "provenance":"synthetic","source_digest_sha256":"a"*64,
   "redaction_manifest_sha256":"b"*64,
   "capture_utc_claim":"2026-11-29T04:00:00Z",
   "events":[{"eventName":"PutObjectLockRetention",
    "eventSource":"s3.amazonaws.com","recipientAccountId":"111111111111",
    "awsRegion":"us-east-1","eventID":"retention-350-"+str(i),
    "eventTime":"2026-11-29T03:30:00Z",
    "requestParameters":{"bucketName":"fixture-bucket","key":"object-"+str(i),
       "versionId":"version-350-"+str(i)},
    "additionalEventData":{"objectRetentionInfo":{
       "retentionMode":"COMPLIANCE",
       "retainUntilDate":"2027-12-29T00:00:00Z"}}}
       for i in range(3)]}
  pub=pem(self.private)
  self.plan={"schema":"AETHER-350/fixture-qualification-v1",
   "fixture_sha256":sha(self.fixture),"prior_witness_sha256":sha(self.prev),
   "witness_public_key_pem":pub,
   "witness_public_key_sha256":rawsha(pub.encode()),
   "witness_controller_claim":"controller-350",
   "account":"111111111111","region":"us-east-1",
   "expected_versions":[["fixture-bucket","object-"+str(i),"version-350-"+str(i)]
     for i in range(3)],
   "expected_event_ids":["retention-350-"+str(i) for i in range(3)],
   "retention_field_map":self.fields,"expected_sequence":52}
  self.pin=sha(self.plan);self.external=sha(self.prev)
  self.sign()
 def sign(self,**changes):
  body={"schema":"AETHER-350/witness-v1",
   "witness_controller_claim":"controller-350",
   "fixture_sha256":sha(self.fixture),
   "previous_witness_sha256":self.external,
   "sequence":52,"signed_utc_claim":"2026-11-29T04:01:00Z",
   "nonce_b64":base64.b64encode(b"n"*32).decode()}
  body.update(changes)
  self.receipt={**body,"signature_b64":base64.b64encode(self.private.sign(canon(body))).decode()}
 def check(self):return qualify(self.plan,self.pin,self.fixture,self.prev,self.receipt,self.external)
 def test_valid_synthetic_fixture(self):
  r=self.check();self.assertTrue(r["fixture_shape_qualified"])
  self.assertEqual(r["fixture_provenance"],"synthetic")
 def test_hold_and_no_real_provider_origin(self):
  r=self.check();self.assertEqual(r["operational_authority"],"HOLD")
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["actual_aws_event_fixture_verified"])
 def test_documented_event_name_mismatch(self):
  self.fixture["events"][0]["eventName"]="PutObjectRetention"
  self.plan["fixture_sha256"]=sha(self.fixture);self.pin=sha(self.plan);self.sign()
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_SELECTOR_CHANGED"):self.check()
 def test_wrong_bucket(self):
  self.fixture["events"][1]["requestParameters"]["bucketName"]="changed"
  self.plan["fixture_sha256"]=sha(self.fixture);self.pin=sha(self.plan);self.sign()
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_SELECTOR_CHANGED"):self.check()
 def test_wrong_object_version(self):
  self.fixture["events"][1]["requestParameters"]["versionId"]="stale"
  self.plan["fixture_sha256"]=sha(self.fixture);self.pin=sha(self.plan);self.sign()
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_SELECTOR_CHANGED"):self.check()
 def test_wrong_account(self):
  self.fixture["events"][0]["recipientAccountId"]="999999999999"
  self.plan["fixture_sha256"]=sha(self.fixture);self.pin=sha(self.plan);self.sign()
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_SELECTOR_CHANGED"):self.check()
 def test_missing_object_retention_info(self):
  self.fixture["events"][0]["additionalEventData"]={}
  self.plan["fixture_sha256"]=sha(self.fixture);self.pin=sha(self.plan);self.sign()
  with self.assertRaisesRegex(ValueError,"OBJECT_RETENTION_INFO_MISSING"):self.check()
 def test_unknown_field_spelling(self):
  self.fields["retain_until"]="unknownField";self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"EVENT_FIELD_MAP_NOT_OBSERVED"):self.check()
 def test_governance_downgrade(self):
  self.fixture["events"][0]["additionalEventData"]["objectRetentionInfo"]["retentionMode"]="GOVERNANCE"
  self.plan["fixture_sha256"]=sha(self.fixture);self.pin=sha(self.plan);self.sign()
  with self.assertRaisesRegex(ValueError,"EVENT_RETENTION_MODE_CHANGED"):self.check()
 def test_prior_witness_replaced(self):
  self.prev["head"]="tampered"
  with self.assertRaisesRegex(ValueError,"PRIOR_WITNESS_HISTORY_CHANGED"):self.check()
 def test_external_prior_pin_replaced(self):
  self.external="f"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_WITNESS_PIN_CHANGED"):self.check()
 def test_witness_signature_tampered(self):
  self.receipt["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"WITNESS_SIGNATURE_INVALID"):self.check()
 def test_wrong_receipt_sequence(self):
  self.sign(sequence=51)
  with self.assertRaisesRegex(ValueError,"WITNESS_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
 def test_receipt_different_fixture(self):
  self.sign(fixture_sha256="f"*64)
  with self.assertRaisesRegex(ValueError,"WITNESS_ANCESTRY_OR_REPLAY_CHANGED"):self.check()
 def test_claimed_witness_time_backward(self):
  self.sign(signed_utc_claim="2026-11-29T03:00:00Z")
  with self.assertRaisesRegex(ValueError,"WITNESS_TIME_CLAIM_BACKWARD"):self.check()
 def test_redacted_fixture_not_verified_as_aws(self):
  self.fixture["provenance"]="caller-supplied-redacted"
  self.plan["fixture_sha256"]=sha(self.fixture);self.pin=sha(self.plan);self.sign()
  self.assertFalse(self.check()["actual_aws_event_fixture_verified"])
 def test_replayed_event_identifier(self):
  self.fixture["events"][1]["eventID"]=self.fixture["events"][0]["eventID"]
  self.plan["fixture_sha256"]=sha(self.fixture);self.pin=sha(self.plan);self.sign()
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_SELECTOR_CHANGED"):self.check()
 def test_missing_event(self):
  self.fixture["events"].pop()
  self.plan["fixture_sha256"]=sha(self.fixture);self.pin=sha(self.plan);self.sign()
  with self.assertRaisesRegex(ValueError,"EXACT_THREE_EVENTS_REQUIRED"):self.check()
if __name__=="__main__":unittest.main()
