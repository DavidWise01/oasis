import base64,datetime as dt,unittest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from rotated_key_custody import verify,sha,canon,rawsha
class RotatedKeyCustody339(unittest.TestCase):
 def setUp(self):
  self.private=Ed25519PrivateKey.generate()
  pem=self.private.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
  self.source={"schema":"AETHER-338/plan-v1","frozen":True}
  self.keys=[];self.windows=[]
  for i,(a,b) in enumerate((("2026-11-27T00:00:00Z","2026-11-28T00:00:00Z"),
                            ("2026-11-28T00:00:00Z","2026-11-29T00:00:00Z"))):
   der=("test-der-public-key-"+str(i)).encode();fp=("a" if i==0 else "b")*32
   start=dt.datetime.fromisoformat(a.replace("Z","+00:00")).timestamp()
   end=dt.datetime.fromisoformat(b.replace("Z","+00:00")).timestamp()
   self.keys.append({"Fingerprint":fp,"Value":base64.b64encode(der).decode(),
      "ValidityStartTime":start,"ValidityEndTime":end})
   self.windows.append({"fingerprint":fp,"key_der_sha256":rawsha(der),
      "valid_from":a,"valid_until":b})
  self.capture={"sts_account":"111111111111",
   "public_keys":{"region":"us-east-1","NextToken":None,"PublicKeyList":self.keys}}
  self.manifest={"schema":"AETHER-339/rotation-manifest-v1","account":"111111111111",
   "region":"us-east-1","windows":self.windows,
   "required_digest_times":["2026-11-27T12:00:00Z","2026-11-28T12:00:00Z"]}
  self.prior={"schema":"AETHER-339/prior-v1","sequence":31,
    "head_sha256":"f"*64,"observed_utc_claim":"2026-11-28T00:00:00Z"}
  self.plan={"schema":"AETHER-339/plan-v1","source338_plan_sha256":sha(self.source),
   "source338_capture_sha256":sha(self.capture),
   "rotation_manifest_sha256":sha(self.manifest),
   "prior_checkpoint_sha256":sha(self.prior),"account":"111111111111",
   "region":"us-east-1","witness_public_key_pem":pem,
   "witness_public_key_sha256":rawsha(pem.encode()),
   "controller_claim":"external-controller-claim","minimum_highwater_sequence":32}
  self.sign()
 def sign(self,**changes):
  self.pin=sha(self.plan)
  body={"schema":"AETHER-339/signed-checkpoint-v1","sequence":32,
   "prior_sha256":sha(self.prior),"rotation_manifest_sha256":sha(self.manifest),
   "source338_capture_sha256":sha(self.capture),"account":"111111111111",
   "region":"us-east-1","highwater_utc_claim":"2026-11-29T00:00:00Z",
   "controller_claim":"external-controller-claim",
   "nonce_b64":base64.b64encode(b"n"*32).decode()}
  body.update(changes)
  self.checkpoint={**body,"signature_b64":base64.b64encode(self.private.sign(canon(body))).decode()}
  self.external=sha(self.prior)
 def check(self,external=None):
  return verify(self.plan,self.pin,self.source,self.capture,self.manifest,
    self.prior,self.checkpoint,self.external if external is None else external)
 def test_valid_rotation_and_highwater(self):
  r=self.check();self.assertEqual((r["rotation_windows"],r["digest_times_covered"]),(2,2))
 def test_physical_authority_remains_hold(self):
  r=self.check();self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["independent_custody_verified"])
  self.assertEqual(r["physical_qualification_percent"],0)
 def test_rotation_gap_rejected(self):
  self.windows[1]["valid_from"]="2026-11-28T01:00:00Z";self.keys[1]["ValidityStartTime"]+=3600
  self.plan["rotation_manifest_sha256"]=sha(self.manifest)
  self.plan["source338_capture_sha256"]=sha(self.capture);self.sign()
  with self.assertRaisesRegex(ValueError,"KEY_ROTATION_GAP"):self.check()
 def test_rotation_overlap_rejected(self):
  self.windows[1]["valid_from"]="2026-11-27T23:00:00Z";self.keys[1]["ValidityStartTime"]-=3600
  self.plan["rotation_manifest_sha256"]=sha(self.manifest)
  self.plan["source338_capture_sha256"]=sha(self.capture);self.sign()
  with self.assertRaisesRegex(ValueError,"KEY_ROTATION_OVERLAP"):self.check()
 def test_digest_at_boundary_ambiguous(self):
  self.manifest["required_digest_times"][0]="2026-11-28T00:00:00Z"
  self.plan["rotation_manifest_sha256"]=sha(self.manifest);self.sign()
  with self.assertRaisesRegex(ValueError,"DIGEST_KEY_WINDOW_COVERAGE_AMBIGUOUS"):self.check()
 def test_omitted_key_record(self):
  self.keys.pop();self.plan["source338_capture_sha256"]=sha(self.capture);self.sign()
  with self.assertRaisesRegex(ValueError,"KEY_WINDOW_SOURCE_COUNT_CHANGED"):self.check()
 def test_key_material_swap(self):
  self.keys[0]["Value"]=base64.b64encode(b"forged").decode()
  self.plan["source338_capture_sha256"]=sha(self.capture);self.sign()
  with self.assertRaisesRegex(ValueError,"KEY_DER_SUBSTITUTED"):self.check()
 def test_key_fingerprint_reuse(self):
  self.windows[1]["fingerprint"]=self.windows[0]["fingerprint"]
  self.plan["rotation_manifest_sha256"]=sha(self.manifest);self.sign()
  with self.assertRaisesRegex(ValueError,"KEY_FINGERPRINT_REUSED_OR_MISSING"):self.check()
 def test_pagination_rejected(self):
  self.capture["public_keys"]["NextToken"]="unread"
  self.plan["source338_capture_sha256"]=sha(self.capture);self.sign()
  with self.assertRaisesRegex(ValueError,"KEY_SOURCE_PAGINATION_OR_REGION_INVALID"):self.check()
 def test_wrong_aws_account(self):
  self.capture["sts_account"]="222222222222"
  self.plan["source338_capture_sha256"]=sha(self.capture);self.sign()
  with self.assertRaisesRegex(ValueError,"SOURCE338_ACCOUNT_CHANGED"):self.check()
 def test_external_prior_rollback(self):
  with self.assertRaisesRegex(ValueError,"EXTERNAL_PRIOR_PIN_CHANGED"):self.check("a"*64)
 def test_prior_changed_even_after_resign(self):
  self.prior["sequence"]=20;self.sign()
  with self.assertRaisesRegex(ValueError,"EXTERNAL_PRIOR_PIN_CHANGED"):self.check("f"*64)
 def test_checkpoint_signature_tampered(self):
  self.checkpoint["signature_b64"]=base64.b64encode(b"z"*64).decode()
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_SIGNATURE_INVALID"):self.check()
 def test_checkpoint_replay_sequence(self):
  self.sign(sequence=31)
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_BINDING_OR_ROLLBACK"):self.check()
 def test_highwater_timestamp_backwards(self):
  self.sign(highwater_utc_claim="2026-11-27T00:00:00Z")
  with self.assertRaisesRegex(ValueError,"HIGHWATER_CLAIM_BACKWARD"):self.check()
 def test_witness_public_key_substituted(self):
  self.plan["witness_public_key_pem"]="invalid";self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"WITNESS_KEY_PIN_CHANGED"):self.check()
 def test_source338_capture_rewrite(self):
  self.capture["public_keys"]["PublicKeyList"][0]["ValidityEndTime"]-=60
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.check()
 def test_missing_digest_key_time_coverage(self):
  self.manifest["required_digest_times"][1]="2026-11-29T06:00:00Z"
  self.plan["rotation_manifest_sha256"]=sha(self.manifest);self.sign()
  with self.assertRaisesRegex(ValueError,"DIGEST_KEY_WINDOW_COVERAGE_AMBIGUOUS"):self.check()
if __name__=="__main__":unittest.main()
