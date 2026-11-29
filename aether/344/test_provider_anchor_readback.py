import base64,datetime,io,sys,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"343"))
from test_provider_precommitment import ProviderPrecommitment343
from provider_anchor_readback import capture,verify_saved,sha,rawsha,canon
def pub(k):return k.public_key().public_bytes(serialization.Encoding.PEM,
 serialization.PublicFormat.SubjectPublicKeyInfo).decode()
class STS:
 def __init__(self,account):self.account=account
 def get_caller_identity(self):return {"Account":self.account,"Arn":"synthetic-344"}
class S3:
 def __init__(self,objects):self.objects=objects;self.calls=[]
 def get_object(self,**kwargs):
  self.calls.append(kwargs)
  i=int(kwargs["Key"].split("-")[1].split(".")[0])
  raw=self.objects[i]
  when=["2026-11-29T03:00:45Z","2026-11-29T03:01:25Z",
        "2026-11-29T03:02:25Z"][i]
  return {"VersionId":kwargs["VersionId"],"Body":io.BytesIO(raw),
    "ContentLength":len(raw),
    "LastModified":datetime.datetime.strptime(when,"%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=datetime.timezone.utc),
    "ResponseMetadata":{"RequestId":"synthetic-"+str(i)}}
class ProviderAnchor344(unittest.TestCase):
 def setUp(self):
  f=ProviderPrecommitment343();f.setUp();self.f=f
  self.k=Ed25519PrivateKey.generate();pem=pub(self.k)
  self.plan={"schema":"AETHER-344/plan-v1","source343_plan_sha256":sha(f.plan),
   "source343_capture_sha256":sha(f.observations),
   "source342_plan_sha256":sha(f.f.plan),
   "registration342_sha256":sha(f.f.registration),
   "answers341_sha256":sha(f.f.f.answers),
   "transport342_sha256":sha(f.f.transport),
   "anchor_pem":pem,"anchor_pem_sha256":rawsha(pem.encode()),
   "anchor_controller_claim":"anchor-controller-344",
   "expected_anchor_sequence":41,"prior_anchor_sha256":"a"*64,
   "profile":"synthetic344"}
  self.pin=sha(self.plan)
  self.sign()
  self.sts=STS("111111111111")
  self.s3=S3([canon(o) for o in f.objects])
 def sign(self,**fields):
  f=self.f
  body={"schema":"AETHER-344/signed-prior-anchor-v1",
   "controller_claim":self.plan["anchor_controller_claim"],
   "source343_plan_sha256":sha(f.plan),
   "capture343_sha256":sha(f.observations),
   "registration_sha256":sha(f.f.registration),
   "prior_anchor_sha256":self.plan["prior_anchor_sha256"],
   "sequence":41,"signed_utc_claim":"2026-11-29T03:00:50Z",
   "nonce_b64":base64.b64encode(b"w"*32).decode()}
  body.update(fields)
  self.anchor={**body,"signature_b64":base64.b64encode(self.k.sign(canon(body))).decode()}
 def capture(self):
  f=self.f
  return capture(self.plan,self.pin,f.plan,f.observations,f.f.plan,
                 f.f.registration,f.f.f.answers,f.f.transport,self.anchor,
                 self.sts,self.s3)
 def check(self,record=None):
  f=self.f
  return verify_saved(self.plan,self.pin,f.plan,f.observations,f.f.plan,
             f.f.registration,f.f.f.answers,f.f.transport,self.anchor,
             self.capture() if record is None else record)
 def test_three_exact_versions(self):
  r=self.check();self.assertTrue(r["versioned_readback_matches"])
 def test_governance_hold(self):
  r=self.check();self.assertFalse(r["physical_act_allowed"])
  self.assertFalse(r["posthoc_rewrite_excluded"])
 def test_exact_owner_and_versions_requested(self):
  self.capture()
  for req,t in zip(self.s3.calls,self.f.targets):
   self.assertEqual(req["ExpectedBucketOwner"],self.f.plan["account"])
   self.assertEqual(req["VersionId"],t["version"])
 def test_sts_wrong_account(self):
  self.sts.account="999999999999"
  with self.assertRaisesRegex(ValueError,"STS_ACCOUNT_CHANGED"):self.capture()
 def test_wrong_response_bytes(self):
  self.s3.objects[0]=b"forgery"
  with self.assertRaisesRegex(ValueError,"S3_OBJECT_BYTES_OR_LENGTH_CHANGED"):self.capture()
 def test_anchor_wrong_signature(self):
  self.anchor["signature_b64"]=base64.b64encode(b"f"*64).decode()
  with self.assertRaisesRegex(ValueError,"ANCHOR_SIGNATURE_INVALID"):self.check({})
 def test_anchor_rollback(self):
  self.sign(sequence=40)
  with self.assertRaisesRegex(ValueError,"ANCHOR_ANCESTRY_OR_REPLAY_CHANGED"):self.check({})
 def test_anchor_after_answer(self):
  self.sign(signed_utc_claim="2026-11-29T03:02:00Z")
  with self.assertRaisesRegex(ValueError,"ANCHOR_CHRONOLOGY_CLAIM_INVALID"):self.check({})
 def test_anchor_prior_substituted(self):
  self.sign(prior_anchor_sha256="b"*64)
  with self.assertRaisesRegex(ValueError,"ANCHOR_ANCESTRY_OR_REPLAY_CHANGED"):self.check({})
 def test_saved_version_substituted(self):
  r=self.capture();r["rows"][1]["version"]="stale"
  with self.assertRaisesRegex(ValueError,"S3_READBACK_DIVERGES_FROM_343"):self.check(r)
 def test_saved_time_substituted(self):
  r=self.capture();r["rows"][0]["last_modified_utc_claim"]="2026-11-29T00:00:00Z"
  with self.assertRaisesRegex(ValueError,"S3_READBACK_DIVERGES_FROM_343"):self.check(r)
 def test_capture_plan_replayed(self):
  r=self.capture();r["plan_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"READBACK_IDENTITY_CHANGED"):self.check(r)
 def test_343_capture_mutated(self):
  self.f.observations["rows"][0]["version"]="stale"
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:source343_capture_sha256"):self.check({})
 def test_342_registration_mutated(self):
  self.f.f.registration["sequence"]=999
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:registration342_sha256"):self.check({})
if __name__=="__main__":unittest.main()
