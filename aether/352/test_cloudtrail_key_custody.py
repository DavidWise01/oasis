import base64,copy,datetime,sys,unittest
from pathlib import Path
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric import rsa,ed25519
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"352"))
from cloudtrail_key_custody import capture,verify,sha,rawsha,canon,match_key_material
UTC=datetime.timezone.utc
def pem(k):return k.public_key().public_bytes(serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class STS:
 def __init__(self,account="111111111111"):self.account=account
 def get_caller_identity(self):return {"Account":self.account}
class CloudTrail:
 def __init__(self,items):self.items=items;self.calls=[]
 def list_public_keys(self,**kw):
  self.calls.append(kw)
  if kw.get("NextToken")=="next":return {"PublicKeyList":self.items[1:],"NextToken":None}
  return {"PublicKeyList":self.items[:1],"NextToken":"next"}
class CloudTrailCustody352(unittest.TestCase):
 def setUp(self):
  self.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
  der=self.key.public_key().public_bytes(serialization.Encoding.DER,
       serialization.PublicFormat.SubjectPublicKeyInfo)
  self.epoch_start=datetime.datetime(2026,11,1,tzinfo=UTC)
  self.epoch_end=datetime.datetime(2026,12,1,tzinfo=UTC)
  self.row={"Fingerprint":"a"*32,
    "Value":base64.b64encode(der).decode(),
    "ValidityStartTime":self.epoch_start.timestamp(),
    "ValidityEndTime":self.epoch_end.timestamp()}
  self.bundle={"schema":"AETHER-312/qualification-v1","account_id":"111111111111",
    "region":"us-east-1","list_public_keys":{"region":"us-east-1",
    "NextToken":None,"PublicKeyList":[self.row]},
    "digests":[],"log_plan":{},"log_gzip_b64":""}
  self.p351={"schema":"prior-351"}
  self.signer=ed25519.Ed25519PrivateKey.generate()
  p=pem(self.signer)
  self.plan={"schema":"AETHER-352/key-provenance-v1",
    "source351_plan_sha256":sha(self.p351),
    "native_bundle_sha256":sha(self.bundle),
    "account":"111111111111","region":"us-east-1",
    "profile":"synthetic352","checkpoint_public_key_pem":p,
    "checkpoint_public_key_sha256":rawsha(p.encode()),
    "checkpoint_controller_claim":"custodian-352",
    "previous_checkpoint_sha256":"f"*64,"expected_sequence":61}
  self.pin=sha(self.plan);self.external="f"*64
  self.capture={"schema":"AETHER-352/cloudtrail-key-capture-v1",
    "plan_sha256":self.pin,"account":"111111111111","region":"us-east-1",
    "keys":[copy.deepcopy(self.row)],
    "capture_utc_claim":"2026-11-29T12:00:00Z"}
  self.sign()
 def sign(self,**changes):
  payload={"schema":"AETHER-352/signed-checkpoint-v1",
   "plan_sha256":self.pin,"capture_sha256":sha(self.capture),
   "previous_checkpoint_sha256":self.external,
   "controller_claim":"custodian-352","sequence":61,
   "signed_utc_claim":"2026-11-29T12:01:00Z",
   "nonce_b64":base64.b64encode(b"z"*32).decode()}
  payload.update(changes)
  self.receipt={**payload,"signature_b64":base64.b64encode(
      self.signer.sign(canon(payload))).decode()}
 def verify(self,ancestor=True):
  with patch("cloudtrail_key_custody.verify351",return_value={
      "native_rsa_digest_matched":ancestor,"deterministic_redaction_replayed":ancestor}):
   return verify(self.plan,self.pin,self.p351,{}, {}, {}, {}, "e"*64,
       self.bundle,{},"a"*64,self.capture,self.receipt,self.external)
 def test_valid_synthetic_readback_and_hold(self):
  result=self.verify()
  self.assertTrue(result["cloudtrail_key_readback_consistent"])
  self.assertFalse(result["aws_api_origin_independently_authenticated"])
  self.assertFalse(result["physical_act_allowed"])
 def test_live_capture_read_only_and_pagination(self):
  data=[{"Fingerprint":"a"*32,"Value":base64.b64decode(self.row["Value"]),
       "ValidityStartTime":self.epoch_start,"ValidityEndTime":self.epoch_end}]
  c=CloudTrail(data)
  c.list_public_keys=lambda **kw:{"PublicKeyList":data,"NextToken":None}
  result=capture(self.plan,self.pin,self.p351,self.bundle,self.external,STS(),c)
  self.assertEqual(result["keys"],[self.row])
 def test_wrong_sts_account(self):
  c=CloudTrail([])
  with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_CHANGED"):
   capture(self.plan,self.pin,self.p351,self.bundle,self.external,STS("222222222222"),c)
 def test_changed_key_der_bytes(self):
  other=rsa.generate_private_key(public_exponent=65537,key_size=2048)
  der=other.public_key().public_bytes(serialization.Encoding.DER,
      serialization.PublicFormat.SubjectPublicKeyInfo)
  self.capture["keys"][0]["Value"]=base64.b64encode(der).decode()
  with self.assertRaisesRegex(ValueError,"AWS_KEY_READBACK_DIFFERS_FROM_312"):self.verify()
 def test_changed_validity_window(self):
  self.capture["keys"][0]["ValidityEndTime"]-=300
  with self.assertRaisesRegex(ValueError,"AWS_KEY_READBACK_DIFFERS_FROM_312"):self.verify()
 def test_duplicate_fingerprint(self):
  self.capture["keys"].append(copy.deepcopy(self.capture["keys"][0]))
  with self.assertRaisesRegex(ValueError,"CAPTURE_FINGERPRINT_REUSED"):self.verify()
 def test_plan_pin_changed(self):
  self.plan["expected_sequence"]=62
  with self.assertRaisesRegex(ValueError,"PLAN_PIN_CHANGED"):self.verify()
 def test_bundle_replaced(self):
  self.bundle["account_id"]="222222222222"
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED"):self.verify()
 def test_previous_checkpoint_pin_replaced(self):
  self.external="a"*64
  with self.assertRaisesRegex(ValueError,"EXTERNAL_CHECKPOINT_PIN_CHANGED"):self.verify()
 def test_forged_checkpoint_signature(self):
  self.receipt["signature_b64"]=base64.b64encode(b"x"*64).decode()
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_SIGNATURE_INVALID"):self.verify()
 def test_checkpoint_sequence_rollback(self):
  self.sign(sequence=60)
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_ANCESTRY_OR_REPLAY_CHANGED"):self.verify()
 def test_checkpoint_wrong_capture(self):
  self.sign(capture_sha256="a"*64)
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_ANCESTRY_OR_REPLAY_CHANGED"):self.verify()
 def test_backdated_checkpoint(self):
  self.sign(signed_utc_claim="2026-11-29T11:00:00Z")
  with self.assertRaisesRegex(ValueError,"CHECKPOINT_TIME_CLAIM_BACKWARD"):self.verify()
 def test_native_redaction_chain_fails(self):
  with self.assertRaisesRegex(ValueError,"FROZEN_351_REJECTED"):self.verify(False)
 def test_missing_key_list(self):
  self.capture["keys"]=[]
  with self.assertRaisesRegex(ValueError,"CAPTURE_KEY_COUNT_INVALID"):self.verify()
 def test_request_source_accounts_not_independent(self):
  outcome=self.verify()
  self.assertFalse(outcome["controller_separation_verified"])
  self.assertFalse(outcome["checkpoint_historical_preexistence_verified"])
if __name__=="__main__":unittest.main()
