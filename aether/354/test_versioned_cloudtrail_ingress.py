import base64,copy,datetime,io,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"353"),str(ROOT/"354")]
from native_full_chain import build
from versioned_cloudtrail_ingress import (qualify,read_only_capture,sha,rawsha,canon,
    select_bytes,validate_capture,validate_checkpoint)
UTC=datetime.timezone.utc
class STS:
 def __init__(self,account):self.account=account
 def get_caller_identity(self):return {"Account":self.account}
class S3:
 def __init__(self,blobs):self.blobs=blobs;self.calls=[];self.corrupt=False
 def get_object(self,**kw):
  i=int(kw["VersionId"].split("-")[-1]);self.calls.append(kw)
  data=self.blobs[i] if not self.corrupt else b"substitute"
  return {"VersionId":kw["VersionId"],"Body":io.BytesIO(data),
     "ContentLength":len(data),
     "LastModified":datetime.datetime(2026,11,28,17,0,tzinfo=UTC),
     "ResponseMetadata":{"RequestId":"synthetic-s3-354-"+str(i)}}
class CloudTrailIngress354(unittest.TestCase):
 def setUp(self):
  x=build();self.bundle=x["bundle312"]
  self.sources=select_bytes(self.bundle)
  self.private=Ed25519PrivateKey.generate()
  pub=self.private.public_key().public_bytes(serialization.Encoding.PEM,
     serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.external="e"*64
  self.plan={"schema":"AETHER-354/source-ingress-v1",
    "native_bundle_sha256":sha(self.bundle),"account":self.bundle["account_id"],
    "region":self.bundle["region"],"profile":"synthetic354",
    "selectors":[{"role":role,"bucket":bucket,"key":path,
      "version_id":"version-354-"+str(i),"raw_sha256":rawsha(blob),
      "byte_length":len(blob)}
      for i,(role,bucket,path,blob) in enumerate(self.sources)],
    "checkpoint_pem":pub,"checkpoint_pem_sha256":rawsha(pub.encode()),
    "checkpoint_controller":"synthetic354-controller",
    "prior_external_checkpoint_sha256":self.external,"expected_sequence":73}
  self.pin=sha(self.plan);self.sts=STS(self.bundle["account_id"])
  self.s3=S3([x[3] for x in self.sources])
  self.capture=read_only_capture(self.plan,self.pin,self.bundle,
      self.external,self.sts,self.s3)
  self.sign()
 def sign(self,**updates):
  body={"schema":"AETHER-354/signed-checkpoint-v1",
    "capture_sha256":sha(self.capture),"plan_sha256":self.pin,
    "controller_claim":self.plan["checkpoint_controller"],
    "previous_checkpoint_sha256":self.external,"sequence":73,
    "issued_utc_claim":"2026-11-28T17:05:00Z",
    "nonce_b64":base64.b64encode(b"r"*32).decode()}
  body.update(updates)
  self.receipt={**body,"signature_b64":base64.b64encode(
      self.private.sign(canon(body))).decode()}
 def check(self):
  return qualify(self.plan,self.pin,self.bundle,self.capture,self.receipt,self.external)
 def test_native_signed_rsa_full_ingress(self):
  r=self.check()
  self.assertTrue(r["rsa_native_digest_matched"])
  self.assertEqual(r["source_objects_checked"],3)
 def test_governance_hold(self):
  r=self.check()
  self.assertEqual(r["operational_authority"],"HOLD")
  self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["aws_source_independently_authenticated"])
 def test_exact_version_and_bucket_owner_requests(self):
  self.assertEqual(len(self.s3.calls),3)
  for i,request in enumerate(self.s3.calls):
   self.assertEqual(request["ExpectedBucketOwner"],self.plan["account"])
   self.assertEqual(request["VersionId"],"version-354-"+str(i))
 def test_sts_account_mismatch(self):
  with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_CHANGED"):
   read_only_capture(self.plan,self.pin,self.bundle,self.external,
                     STS("999999999999"),self.s3)
 def test_s3_body_mutation(self):
  self.s3.corrupt=True
  with self.assertRaisesRegex(ValueError,"S3_SOURCE_BYTES_CHANGED"):
   read_only_capture(self.plan,self.pin,self.bundle,self.external,self.sts,self.s3)
 def test_saved_source_mutation(self):
  self.capture["rows"][1]["raw_b64"]=base64.b64encode(b"changed").decode()
  with self.assertRaisesRegex(ValueError,"READBACK_BYTES_OR_VERSION_DIVERGED"):self.check()
 def test_saved_version_substitution(self):
  self.capture["rows"][1]["version_id"]="stale"
  with self.assertRaisesRegex(ValueError,"READBACK_BYTES_OR_VERSION_DIVERGED"):self.check()
 def test_selector_unpinned(self):
  self.plan["selectors"][0]["version_id"]="null";self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"SOURCE_VERSION_UNPINNED"):self.check()
 def test_source_bundle_substituted(self):
  self.bundle["account_id"]="999999999999"
  with self.assertRaisesRegex(ValueError,"FROZEN_BUNDLE_CHANGED"):self.check()
 def test_missing_provider_request_id(self):
  self.capture["rows"][0]["request_id"]=""
  with self.assertRaisesRegex(ValueError,"S3_REQUEST_ID_MISSING"):self.check()
 def test_missing_digest_selector(self):
  self.plan["selectors"].pop();self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"THREE_VERSION_SELECTORS_REQUIRED"):self.check()
 def test_checkpoint_signature_mutated(self):
  self.receipt["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_SIGNATURE_INVALID"):self.check()
 def test_checkpoint_sequence_replay(self):
  self.sign(sequence=72)
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_ANCESTRY_OR_REPLAY"):self.check()
 def test_checkpoint_capture_substitution(self):
  self.sign(capture_sha256="a"*64)
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_ANCESTRY_OR_REPLAY"):self.check()
 def test_prior_checkpoint_substitution(self):
  self.external="f"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_PRIOR_PIN_CHANGED"):self.check()
 def test_checkpoint_before_source_claim(self):
  self.sign(issued_utc_claim="2026-11-28T16:00:00Z")
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_TIME_CLAIM_BEFORE_SOURCE"):self.check()
if __name__=="__main__":unittest.main()
