import base64,copy,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"342"))
from test_external_registration_gate import ExternalRegistration342
from provider_precommitment import verify,sha,rawsha
from rotated_key_custody import canon
class ProviderPrecommitment343(unittest.TestCase):
 def setUp(self):
  f=ExternalRegistration342();f.setUp();self.f=f
  self.objects=[f.registration]+f.f.answers
  self.targets=[]
  for i,obj in enumerate(self.objects):
   self.targets.append({"role":"registration" if i==0 else "answer-"+str(i-1),
     "bucket":"synthetic-343","key":"evidence-"+str(i)+".json",
     "version":"version-343-"+str(i),"bytes_sha256":rawsha(canon(obj)),
     "byte_length":len(canon(obj))})
  self.plan={"schema":"AETHER-343/plan-v1",
    "source342_plan_sha256":sha(f.plan),
    "registration342_sha256":sha(f.registration),
    "answers341_sha256":sha(f.f.answers),
    "transport342_sha256":sha(f.transport),"account":"111111111111",
    "region":"us-east-1","objects":self.targets,
    "prior_provider_checkpoint_sha256":"a"*64,"max_gap_seconds":120}
  self.pin=sha(self.plan)
  self.observations={"schema":"AETHER-343/provider-capture-v1",
     "plan_sha256":self.pin,"source_provider_checkpoint_sha256":"a"*64,
     "rows":[{"role":t["role"],"account":"111111111111",
              "bucket":t["bucket"],"key":t["key"],"version":t["version"],
              "body_b64":base64.b64encode(canon(obj)).decode(),
              "last_modified_utc_claim":"2026-11-29T03:00:45Z" if i==0 else
                     ("2026-11-29T03:01:25Z" if i==1 else "2026-11-29T03:02:25Z"),
              "request_id":"synthetic-343-"+str(i)}
             for i,(t,obj) in enumerate(zip(self.targets,self.objects))]}
 def check(self):
  f=self.f;g=f.f;h=g.f;j=h.f
  return verify(self.plan,self.pin,f.plan,g.plan,h.plan,j.plan,j.source,j.capture,
    j.manifest,j.prior,j.checkpoint,h.receipts,j.external,g.challenge,g.answers,
    f.registration,f.transport,self.observations)
 def test_three_observations(self):
  out=self.check();self.assertTrue(out["pre_response_provider_claims_consistent"])
  self.assertEqual(out["provider_order_claims_checked"],3)
 def test_hold_and_independence_false(self):
  out=self.check();self.assertEqual(out["operational_authority"],"HOLD")
  self.assertFalse(out["immutable_external_precommitment_verified"])
  self.assertFalse(out["posthoc_fabrication_excluded"])
 def test_wrong_provider_version(self):
  self.observations["rows"][1]["version"]="stale"
  with self.assertRaisesRegex(ValueError,"PROVIDER_VERSION_OR_BYTES_SUBSTITUTED"):self.check()
 def test_changed_provider_bytes(self):
  self.observations["rows"][0]["body_b64"]=base64.b64encode(b"forged").decode()
  with self.assertRaisesRegex(ValueError,"PROVIDER_VERSION_OR_BYTES_SUBSTITUTED"):self.check()
 def test_wrong_account(self):
  self.observations["rows"][2]["account"]="222222222222"
  with self.assertRaisesRegex(ValueError,"PROVIDER_VERSION_OR_BYTES_SUBSTITUTED"):self.check()
 def test_precommitment_after_response(self):
  self.observations["rows"][0]["last_modified_utc_claim"]="2026-11-29T03:01:10Z"
  self.observations["rows"][1]["last_modified_utc_claim"]="2026-11-29T03:01:30Z"
  with self.assertRaisesRegex(ValueError,"REGISTRATION_NOT_BEFORE_FIRST_ANSWER_CLAIM"):self.check()
 def test_order_backwards(self):
  self.observations["rows"][2]["last_modified_utc_claim"]="2026-11-29T03:01:00Z"
  with self.assertRaisesRegex(ValueError,"PROVIDER_ORDER_CLAIM_CHANGED"):self.check()
 def test_provider_gap_excessive(self):
  self.observations["rows"][2]["last_modified_utc_claim"]="2026-11-29T03:06:00Z"
  with self.assertRaisesRegex(ValueError,"PROVIDER_GAP_CLAIM_EXCESSIVE"):self.check()
 def test_provider_observed_answer_before_claimed_sign(self):
  self.observations["rows"][1]["last_modified_utc_claim"]="2026-11-29T03:00:50Z"
  with self.assertRaisesRegex(ValueError,"PROVIDER_ANSWER_BEFORE_SIGNED_ANSWER_CLAIM"):self.check()
 def test_prior_provider_checkpoint_swapped(self):
  self.observations["source_provider_checkpoint_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"CAPTURE_ANCESTRY_CHANGED"):self.check()
 def test_capture_plan_replay(self):
  self.observations["plan_sha256"]="f"*64
  with self.assertRaisesRegex(ValueError,"CAPTURE_ANCESTRY_CHANGED"):self.check()
 def test_frozen_registration_tamper(self):
  self.f.registration["sequence"]=99
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:registration342_sha256"):self.check()
 def test_frozen_answer_tamper(self):
  self.f.f.answers[0]["response_sequence"]=99
  with self.assertRaisesRegex(ValueError,"FROZEN_SOURCE_CHANGED:answers341_sha256"):self.check()
 def test_duplicate_object_selectors(self):
  self.targets[1]["key"]=self.targets[0]["key"]
  self.targets[1]["version"]=self.targets[0]["version"];self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"DUPLICATE_VERSION_SELECTOR"):self.check()
 def test_missing_version(self):
  self.targets[0]["version"]="null";self.pin=sha(self.plan)
  with self.assertRaisesRegex(ValueError,"OBJECT_VERSION_UNPINNED"):self.check()
 def test_missing_observation(self):
  self.observations["rows"].pop()
  with self.assertRaisesRegex(ValueError,"THREE_OBSERVATIONS_REQUIRED"):self.check()
if __name__=="__main__":unittest.main()
