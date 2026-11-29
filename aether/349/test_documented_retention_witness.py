import base64,copy,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"348"))
from documented_retention_witness import (
    match_transitions,retention_info,witness,check_plan,sha,rawsha,canon)
def pem(k):
    return k.public_key().public_bytes(serialization.Encoding.PEM,
       serialization.PublicFormat.SubjectPublicKeyInfo).decode()
def sign(k,row):
    return {**row,"signature_b64":base64.b64encode(k.sign(canon(row))).decode()}
class DocumentedRetentionShape349(unittest.TestCase):
 def setUp(self):
  self.keys=[Ed25519PrivateKey.generate() for _ in range(3)]
  self.targets=[{"bucket":"test-bucket","key":"item-"+str(i),
    "version":"version-"+str(i)} for i in range(3)]
  self.p343={"region":"us-east-1","objects":self.targets}
  self.second={"records":[{"retention_mode":"COMPLIANCE",
    "retain_until_utc_claim":"2027-12-29T00:00:00Z"} for _ in range(3)]}
  self.p348={"account":"111111111111",
      "expected_transition_request_ids":["request-349-"+str(i) for i in range(3)],
      "witness_pem_sha256":rawsha(pem(self.keys[0]).encode()),
      "witness_controller_claim":"controller-348"}
  self.p347={"signer_pem_sha256":rawsha(pem(self.keys[1]).encode()),
      "controller_claim":"controller-347"}
  self.records=[]
  for i,t in enumerate(self.targets):
   self.records.append({
      "eventSource":"s3.amazonaws.com","eventName":"PutObjectLockRetention",
      "recipientAccountId":"111111111111","awsRegion":"us-east-1",
      "requestID":self.p348["expected_transition_request_ids"][i],
      "eventID":"event-349-"+str(i),
      "eventTime":"2026-11-29T03:30:00Z",
      "requestParameters":{"bucketName":t["bucket"],"key":t["key"],
                           "versionId":t["version"]},
      "additionalEventData":{"objectRetentionInfo":{
         "retentionMode":"COMPLIANCE",
         "retainUntilDate":"2027-12-29T00:00:00Z",
         "eventHoldStatus":"ON","eventHoldDuration":"1"}}})
  self.events=match_transitions(self.p348,self.p343,self.second,self.records)
  self.witness_key=self.keys[2]
  self.source348_time={"observation_utc_claim":"2026-11-29T04:00:00Z"}
  self.prior_highwater="f"*64
  self.plan={"schema":"AETHER-349/documented-shape-v1",
    "source348_plan_sha256":sha(self.p348),
    "source347_plan_sha256":sha(self.p347),
    "second_epoch_sha256":sha(self.second),
    "source348_time_sha256":sha(self.source348_time),
    "native_bundle_sha256":sha({"test":"native"}),
    "observer_id":"observer-349",
    "observer_controller_claim":"controller-349",
    "observer_pem":pem(self.witness_key),
    "observer_public_key_sha256":rawsha(pem(self.witness_key).encode()),
    "previous_witness_sha256":self.prior_highwater}
  self.pin=sha(self.plan)
  self.sign()
 def sign(self,**updates):
  body={"schema":"AETHER-349/witness-v1",
    "observer_id":self.plan["observer_id"],
    "controller_claim":self.plan["observer_controller_claim"],
    "source348_time_sha256":sha(self.source348_time),
    "second_epoch_sha256":sha(self.second),
    "event_ids":[r["eventID"] for r in self.events],
    "prior_witness_sha256":self.prior_highwater,
    "utc_claim":"2026-11-29T04:01:00Z",
    "nonce_b64":base64.b64encode(b"9"*32).decode()}
  body.update(updates)
  self.receipt=sign(self.witness_key,body)
 def shape(self):return match_transitions(self.p348,self.p343,self.second,self.records)
 def check_witness(self):
  return witness(self.plan,self.pin,self.p348,self.second,self.source348_time,
      self.events,self.receipt,self.prior_highwater)
 def test_documented_event_name_and_shape(self):
  self.assertEqual(len(self.shape()),3)
 def test_signature_check(self):self.assertIsNone(self.check_witness())
 def test_older_api_name_is_not_cloudtrail_name(self):
  self.records[0]["eventName"]="PutObjectRetention"
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_MISSING"):self.shape()
 def test_missing_event(self):
  self.records.pop()
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_MISSING"):self.shape()
 def test_duplicate_event(self):
  self.records.append(copy.deepcopy(self.records[0]))
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_MISSING"):self.shape()
 def test_duplicate_event_identifier(self):
  self.records[1]["eventID"]=self.records[0]["eventID"]
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_ID_REUSED"):self.shape()
 def test_wrong_version(self):
  self.records[1]["requestParameters"]["versionId"]="old"
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_MISSING"):self.shape()
 def test_wrong_account(self):
  self.records[0]["recipientAccountId"]="999999999999"
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_MISSING"):self.shape()
 def test_wrong_bucket(self):
  self.records[0]["requestParameters"]["bucketName"]="other"
  with self.assertRaisesRegex(ValueError,"DOCUMENTED_EVENT_MISSING"):self.shape()
 def test_retention_mode_mismatch(self):
  self.records[0]["additionalEventData"]["objectRetentionInfo"]["retentionMode"]="GOVERNANCE"
  with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_RETENTION_DIFFERS"):self.shape()
 def test_retention_date_mismatch(self):
  self.records[1]["additionalEventData"]["objectRetentionInfo"]["retainUntilDate"]="2027-01-01T00:00:00Z"
  with self.assertRaisesRegex(ValueError,"CLOUDTRAIL_RETENTION_DIFFERS"):self.shape()
 def test_missing_retention_info(self):
  self.records[0]["additionalEventData"].pop("objectRetentionInfo")
  with self.assertRaisesRegex(ValueError,"RETENTION_INFO_ABSENT"):self.shape()
 def test_ambiguous_retention_subfields(self):
  info=self.records[0]["additionalEventData"]["objectRetentionInfo"]
  info["mode"]="COMPLIANCE"
  with self.assertRaisesRegex(ValueError,"RETENTION_INFO_SHAPE_AMBIGUOUS"):self.shape()
 def test_trust_root_signature_forged(self):
  self.receipt["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"WITNESS_SIGNATURE_INVALID"):self.check_witness()
 def test_prior_witness_pin_substituted(self):
  self.prior_highwater="a"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_WITNESS_PIN_CHANGED"):self.check_witness()
 def test_second_epoch_substituted(self):
  self.sign(second_epoch_sha256="b"*64)
  with self.assertRaisesRegex(ValueError,"WITNESS_ANCESTRY_OR_REPLAY_CHANGED"):self.check_witness()
 def test_earlier_witness_time_claim(self):
  self.sign(utc_claim="2026-11-29T03:00:00Z")
  with self.assertRaisesRegex(ValueError,"WITNESS_TIME_CLAIM_BACKWARD"):self.check_witness()
 def test_source_witness_key_reused(self):
  new=pem(self.keys[0])
  self.plan["observer_pem"]=new
  self.plan["observer_public_key_sha256"]=rawsha(new.encode())
  self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESS_KEY_REUSED"):
   check_plan(self.plan,self.pin,self.p348,self.p347,self.second,self.source348_time,{"test":"native"})
if __name__=="__main__":unittest.main()
