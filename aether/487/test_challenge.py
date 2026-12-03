import dataclasses,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from challenge import Enrollment,Observation,canonical,enrollment_digest,qualify,ZERO
def h(s):return hashlib.sha256(s.encode()).hexdigest()
ZIP=h("original synthetic ZIP")
S1="session-one";S2="session-two";N1="a"*32;N2="b"*32
class CrossSession(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  public=self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
  e=Enrollment("witness-b","external.example","key-b",public,"")
  self.e=dataclasses.replace(e,pinned_enrollment=enrollment_digest(e))
  self.challenges={S1:N1,S2:N2}
  self.a=self.make(S1,N1,2,h("parent"),h("head"))
  self.b=self.make(S2,N2,2,h("parent"),h("head"))
 def make(self,session,nonce,epoch,parent,head,**changes):
  o=Observation("witness-b","external.example","key-b",15633242795,ZIP,
       epoch,parent,head,session,nonce,b"")
  o=dataclasses.replace(o,**changes)
  return self.sign(o)
 def sign(self,o):
  return dataclasses.replace(o,signature=self.key.sign(canonical(o.payload())))
 def check(self,obs=None,code="SIGNED_CROSS_SESSION_PARITY_CUSTODY_UNPROVEN_HOLD",**kwargs):
  args=dict(artifact_id=15633242795,original_sha256=ZIP,
            requested_challenges=self.challenges)
  args.update(kwargs)
  got=qualify(self.e,[self.a,self.b] if obs is None else obs,**args)
  self.assertEqual(got["classification"],code)
  self.assertEqual(got["authority"],"HOLD")
  self.assertEqual(got["accepted_witnesses"],0)
  for name in ("actual_remote_challenge","independent_enrollment_proven",
               "external_retention_verified","recovery_authorized","historical_repair_authorized"):
   self.assertFalse(got[name])
  return got
 def test_01_two_sessions_matching(self):self.check()
 def test_02_single_observation(self):self.check([self.a],"TWO_SESSIONS_REQUIRED_HOLD")
 def test_03_absent_records(self):self.check([],"TWO_SESSIONS_REQUIRED_HOLD")
 def test_04_capacity(self):self.check(code="OBSERVATION_CAPACITY_OR_TYPE_HOLD",max_observations=1)
 def test_05_signed_same_epoch_fork(self):
  changed=self.make(S2,N2,2,h("parent"),h("fork"))
  r=self.check([self.a,changed],"SIGNED_CROSS_SESSION_EQUIVOCATION_HOLD")
  self.assertEqual(r["observed_conflicts"][0]["type"],"SAME_EPOCH_FORK")
 def test_06_changed_same_session(self):
  changed=self.make(S1,N1,2,h("parent"),h("fork"))
  self.check([self.a,changed,self.b],"SIGNED_CROSS_SESSION_EQUIVOCATION_HOLD")
 def test_07_exact_duplicate_session(self):
  self.check([self.a,self.a,self.b],"DUPLICATE_SESSION_RESPONSE_HOLD")
 def test_08_nonce_replay(self):
  wrong=self.make(S2,N1,2,h("parent"),h("head"))
  self.check([self.a,wrong],"SESSION_NONCE_REPLAY_HOLD")
 def test_09_session_not_requested(self):
  wrong=self.make("unrequested",N2,2,h("parent"),h("head"))
  self.check([self.a,wrong],"SESSION_NONCE_REPLAY_HOLD")
 def test_10_missing_challenge(self):
  self.check(code="MISSING_FRESH_CHALLENGES_HOLD",requested_challenges={S1:N1})
 def test_11_nonunique_challenges(self):
  self.check(code="CHALLENGE_NONCE_REUSE_HOLD",requested_challenges={S1:N1,S2:N1})
 def test_12_malformed_challenge(self):
  self.check(code="MALFORMED_CHALLENGE_HOLD",requested_challenges={S1:"short",S2:N2})
 def test_13_unpinned_enrollment(self):
  bad=dataclasses.replace(self.e,pinned_enrollment=h("else"))
  got=qualify(bad,[self.a,self.b],artifact_id=15633242795,
              original_sha256=ZIP,requested_challenges=self.challenges)
  self.assertEqual(got["classification"],"ENROLLMENT_PIN_UNTRUSTED_HOLD")
 def test_14_same_provider(self):
  bad=dataclasses.replace(self.e,domain="github.com")
  got=qualify(bad,[self.a,self.b],artifact_id=15633242795,
              original_sha256=ZIP,requested_challenges=self.challenges)
  self.assertEqual(got["classification"],"ENROLLMENT_PIN_UNTRUSTED_HOLD")
 def test_15_swapped_signer(self):
  key=Ed25519PrivateKey.generate()
  altered=Enrollment(self.e.witness,self.e.domain,self.e.key_id,
          key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
  altered=dataclasses.replace(altered,pinned_enrollment=enrollment_digest(altered))
  got=qualify(altered,[self.a,self.b],artifact_id=15633242795,
             original_sha256=ZIP,requested_challenges=self.challenges)
  self.assertEqual(got["classification"],"INVALID_OBSERVATION_SIGNATURE_HOLD")
 def test_16_invalid_signature(self):
  self.check([self.a,dataclasses.replace(self.b,signature=b"bad")],
             "INVALID_OBSERVATION_SIGNATURE_HOLD")
 def test_17_original_substituted(self):
  self.check([self.a,self.make(S2,N2,2,h("parent"),h("head"),original_sha256=h("bad"))],
             "ORIGINAL_COMMITMENT_FORK_HOLD")
 def test_18_wrong_artifact(self):
  self.check([self.a,self.make(S2,N2,2,h("parent"),h("head"),artifact_id=1)],
             "ORIGINAL_COMMITMENT_FORK_HOLD")
 def test_19_wrong_witness(self):
  self.check([self.a,self.make(S2,N2,2,h("parent"),h("head"),witness="other")],
             "ENROLLED_IDENTITY_SUBSTITUTION_HOLD")
 def test_20_bad_epoch(self):
  self.check([self.a,self.make(S2,N2,0,h("parent"),h("head"))],
             "HISTORICAL_EPOCH_INVALID_HOLD")
 def test_21_malformed_head(self):
  self.check([self.a,self.make(S2,N2,2,h("parent"),"bad")],
             "HISTORICAL_EPOCH_INVALID_HOLD")
 def test_22_ancestry_continues(self):
  n=self.make(S2,N2,3,h("head"),h("newhead"))
  self.check([self.a,n])
 def test_23_cross_epoch_fork(self):
  n=self.make(S2,N2,3,h("wrong parent"),h("newhead"))
  self.check([self.a,n],"CROSS_EPOCH_ANCESTRY_FORK_HOLD")
 def test_24_invalid_observation(self):
  self.check([self.a,"bad"],"INVALID_OBSERVATION_HOLD")
 def test_25_invalid_original(self):
  with self.assertRaises(ValueError):
   qualify(self.e,[self.a,self.b],artifact_id=0,original_sha256=ZIP,
           requested_challenges=self.challenges)
 def test_26_deterministic(self):self.assertEqual(self.check(),self.check())
 def test_27_two_signatures_still_no_custody(self):
  self.assertEqual(self.check()["cryptographic_observations_verified"],2)
if __name__=="__main__":unittest.main()
