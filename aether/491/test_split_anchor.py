import dataclasses,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from split_anchor import Keeper,Readback,canonical,qualify
def h(s):return hashlib.sha256(s.encode()).hexdigest()
ZIP=h("original ZIP");FROZEN=(h("prefix"),h("revocations"),h("ballots"),6)
class Tests(unittest.TestCase):
 def setUp(self):
  self.keys=[Ed25519PrivateKey.generate() for _ in range(3)]
  self.keepers=[]
  self.challenges={}
  for i,key in enumerate(self.keys):
   k=Keeper("keeper-"+str(i),"remote-"+str(i)+".example","key-"+str(i),
      key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.keepers.append(dataclasses.replace(k,enrollment_hash=k.digest()))
   self.challenges[k.name]={"session-A-000"+str(i):("a"+str(i))*16,
                            "session-B-000"+str(i):("b"+str(i))*16}
  self.responses=[self.response(i,s) for i in range(3)
        for s in self.challenges["keeper-"+str(i)]]
 def response(self,i,session,**kw):
  k=self.keepers[i]
  r=Readback(k.name,k.domain,k.key_id,15633242795,ZIP,*FROZEN,
             session,self.challenges[k.name][session],b"")
  r=dataclasses.replace(r,**kw)
  return dataclasses.replace(r,signature=self.keys[i].sign(canonical(r.payload())))
 def check(self,responses=None,code="THREE_CLAIMED_KEEPERS_PARITY_CUSTODY_UNPROVEN_HOLD",
           keepers=None,challenges=None,**kwargs):
  r=qualify(self.keepers if keepers is None else keepers,
     self.responses if responses is None else responses,
     self.challenges if challenges is None else challenges,
     artifact_id=15633242795,original_zip_sha256=ZIP,**kwargs)
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["accepted_witnesses"],0)
  for k in ("actual_external_acquisition","independent_custody_verified",
            "independently_retained_original_zip","recovery_authorized",
            "historical_repair_authorized"):self.assertFalse(r[k])
  return r
 def test_01_parity_hold(self):self.check()
 def test_02_recovery_refusal(self):
  self.check(recovery_requested=True,code="INDEPENDENT_RECOVERY_NOT_AUTHORIZED_HOLD")
 def test_03_missing_keeper(self):
  self.check(keepers=self.keepers[:2],code="THREE_EXTERNAL_KEEPERS_REQUIRED_HOLD")
 def test_04_cloned_key(self):
  p=dataclasses.replace(self.keepers[2],public_key=self.keepers[0].public_key,enrollment_hash="")
  p=dataclasses.replace(p,enrollment_hash=p.digest())
  self.check(keepers=[*self.keepers[:2],p],code="CLONED_CUSTODIAN_OR_KEY_HOLD")
 def test_05_reused_domain(self):
  p=dataclasses.replace(self.keepers[2],domain=self.keepers[0].domain,enrollment_hash="")
  p=dataclasses.replace(p,enrollment_hash=p.digest())
  self.check(keepers=[*self.keepers[:2],p],code="CLONED_CUSTODIAN_OR_KEY_HOLD")
 def test_06_bad_enrollment(self):
  self.check(keepers=[dataclasses.replace(self.keepers[0],enrollment_hash=h("bad")),*self.keepers[1:]],
      code="INVALID_KEEPER_ENROLLMENT_HOLD")
 def test_07_missing_session(self):
  self.check(self.responses[:-1],code="INCOMPLETE_MULTI_SESSION_READBACK_HOLD")
 def test_08_missing_challenge(self):
  challenges=dict(self.challenges);challenges.pop("keeper-2")
  self.check(challenges=challenges,code="CHALLENGES_MISSING_HOLD")
 def test_09_cloned_nonce(self):
  challenges={k:dict(v) for k,v in self.challenges.items()}
  challenges["keeper-2"]["session-B-0002"]=challenges["keeper-0"]["session-A-0000"]
  self.check(challenges=challenges,code="INVALID_OR_REUSED_CHALLENGE_HOLD")
 def test_10_session_replay(self):
  x=self.response(2,"session-B-0002",nonce="z"*32)
  self.check([*self.responses[:-1],x],code="SESSION_REPLAY_OR_NONCE_FORK_HOLD")
 def test_11_duplicate_session(self):
  self.check([*self.responses,self.responses[0]],code="DUPLICATE_SESSION_RESPONSE_HOLD")
 def test_12_forged_signature(self):
  self.check([*self.responses[:-1],dataclasses.replace(self.responses[-1],signature=b"bad")],
     code="INVALID_SIGNED_READBACK_HOLD")
 def test_13_original_zip_substitution(self):
  x=self.response(2,"session-B-0002",original_zip_sha256=h("forged"))
  self.check([*self.responses[:-1],x],code="ORIGINAL_ZIP_SUBSTITUTION_HOLD")
 def test_14_artifact_swap(self):
  x=self.response(2,"session-B-0002",artifact_id=123)
  self.check([*self.responses[:-1],x],code="ORIGINAL_ZIP_SUBSTITUTION_HOLD")
 def test_15_single_keeper_split(self):
  x=self.response(2,"session-B-0002",frozen_prefix_sha256=h("fork"))
  r=self.check([*self.responses[:-1],x],code="SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD")
  self.assertTrue(any(c["type"]=="KEEPER_SPLIT_HISTORY" for c in r["conflicts"]))
 def test_16_cross_keeper_split(self):
  altered=[self.response(2,s,revocation_sha256=h("other"))
           for s in self.challenges["keeper-2"]]
  r=self.check([*self.responses[:4],*altered],code="SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD")
  self.assertIn({"type":"CROSS_CUSTODIAN_FROZEN_FORK"},r["conflicts"])
 def test_17_frozen_parent_mismatch(self):
  self.check(expected_frozen=(h("bad"),*FROZEN[1:]),code="ORIGINAL_FROZEN_ANCESTRY_FORK_HOLD")
 def test_18_frozen_parent_match(self):self.check(expected_frozen=FROZEN)
 def test_19_malformed_anchor(self):
  x=self.response(2,"session-B-0002",frozen_count=0)
  self.check([*self.responses[:-1],x],code="MALFORMED_FROZEN_ANCHOR_HOLD")
 def test_20_changed_custodian(self):
  x=self.response(2,"session-B-0002",keeper="unknown")
  self.check([*self.responses[:-1],x],code="KEEPER_SUBSTITUTION_HOLD")
 def test_21_invalid_readback(self):
  self.check([*self.responses[:-1],"bad"],code="INVALID_READBACK_HOLD")
 def test_22_readback_capacity(self):
  self.check(maximum=5,code="READBACK_CAPACITY_HOLD")
 def test_23_determinism(self):self.assertEqual(self.check(),self.check())
 def test_24_invalid_original(self):
  with self.assertRaises(ValueError):
   qualify(self.keepers,self.responses,self.challenges,artifact_id=0,original_zip_sha256=ZIP)
 def test_25_mismatched_retirement_digest(self):
  x=self.response(2,"session-B-0002",revocation_sha256=h("different revocation"))
  self.check([*self.responses[:-1],x],code="SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD")
 def test_26_deleted_original_ancestry(self):
  x=self.response(2,"session-B-0002",ballot_sha256=h("deleted"))
  self.check([*self.responses[:-1],x],code="SIGNED_FROZEN_ANCHOR_EQUIVOCATION_HOLD")
 def test_27_readbacks_never_independent(self):
  self.assertEqual(self.check()["verified_signatures"],6)
 def test_28_missing_all(self):
  self.check([],code="INCOMPLETE_MULTI_SESSION_READBACK_HOLD")
if __name__=="__main__":unittest.main()
