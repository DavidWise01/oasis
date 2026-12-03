import dataclasses,hashlib,json,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from registry import Registry,Enrollment,Tip,canonical,digest,ZERO

def h(x):return hashlib.sha256(x.encode()).hexdigest()
ORIGINAL=h("original ZIP");FROZEN=h("frozen");TIP=h("accepted tip")
class RegistryTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.path=Path(self.temp.name)/"registry.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.enrollments=[]
  for i,key in enumerate(self.keys):
   self.enrollments.append(Enrollment("keeper-"+str(i),"domain-"+str(i),"key-"+str(i),
      key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)))
  self.r=self.open()
 def open(self):
  return Registry(self.path,artifact_id=15633242795,original_sha256=ORIGINAL,frozen_sha256=FROZEN)
 def tip(self,i=0,s="session-0000001",n="nonce-abcdefghijklmnopqrst",journal_tip=TIP,**changed):
  t=Tip("keeper-"+str(i),"key-"+str(i),s,n,15633242795,ORIGINAL,FROZEN,journal_tip,2,1,b"")
  t=dataclasses.replace(t,**changed)
  return dataclasses.replace(t,signature=self.keys[i].sign(canonical(t.payload())))
 def assert_hold(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["independent_custodian_verified"])
  self.assertFalse(r["external_readback_verified"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertFalse(r["recovery_authorized"])
  return r
 def append(self,method,obj,**kwargs):
  r=self.r.replay()
  return getattr(self.r,method)(obj,expected_head=r["head"],expected_count=r["records"],**kwargs)
 def bootstrap(self):
  for e in self.enrollments:self.append("enroll",e)
 def test_01_empty(self):
  self.assert_hold(self.r.replay(),"LOCAL_REGISTRY_PARITY_CUSTODY_UNPROVEN_HOLD")
 def test_02_enroll(self):
  self.assert_hold(self.append("enroll",self.enrollments[0]),"PERSISTENT_RECORD_APPENDED_CUSTODY_UNPROVEN_HOLD")
 def test_03_two_enrolled(self):
  self.bootstrap();self.assertEqual(self.r.replay()["records"],2)
 def test_04_restart_replay(self):
  self.bootstrap()
  old=self.r.replay()
  self.assertEqual(self.open().replay(expected_head=old["head"],expected_count=2),old)
 def test_05_signed_tip_consumed(self):
  self.bootstrap()
  self.assert_hold(self.append("consume",self.tip(),expected_tip=TIP),"PERSISTENT_RECORD_APPENDED_CUSTODY_UNPROVEN_HOLD")
 def test_06_consumption_survives_restart(self):
  self.bootstrap();self.append("consume",self.tip(),expected_tip=TIP)
  old=self.r.replay();reopened=self.open()
  self.assertEqual(reopened.replay()["head"],old["head"])
  self.assert_hold(reopened.consume(self.tip(),expected_head=old["head"],expected_count=3,expected_tip=TIP),"CONSUMED_CHALLENGE_REPLAY_HOLD")
 def test_07_replayed_session_new_nonce(self):
  self.bootstrap();self.append("consume",self.tip(),expected_tip=TIP)
  self.assert_hold(self.append("consume",self.tip(n="different-nonce-abcdefghijklmnopqrst"),expected_tip=TIP),"CONSUMED_CHALLENGE_REPLAY_HOLD")
 def test_08_replayed_nonce_new_session(self):
  self.bootstrap();self.append("consume",self.tip(),expected_tip=TIP)
  self.assert_hold(self.append("consume",self.tip(s="session-0000002"),expected_tip=TIP),"CONSUMED_CHALLENGE_REPLAY_HOLD")
 def test_09_substituted_key_enrollment(self):
  self.bootstrap()
  changed=dataclasses.replace(self.enrollments[0],public_key=self.enrollments[1].public_key)
  self.assert_hold(self.append("enroll",changed),"ENROLLMENT_IMMUTABLE_HOLD")
 def test_10_cloned_domain(self):
  self.append("enroll",self.enrollments[0])
  changed=dataclasses.replace(self.enrollments[1],domain="domain-0")
  self.assert_hold(self.append("enroll",changed),"CLONED_CUSTODIAN_HOLD")
 def test_11_cloned_key(self):
  self.append("enroll",self.enrollments[0])
  changed=dataclasses.replace(self.enrollments[1],public_key=self.enrollments[0].public_key)
  self.assert_hold(self.append("enroll",changed),"CLONED_CUSTODIAN_HOLD")
 def test_12_fork_retained(self):
  self.bootstrap()
  r=self.assert_hold(self.append("preserve_fork",self.tip(journal_tip=h("fork")),expected_tip=TIP),"HISTORICAL_FORK_RETAINED_HOLD")
  self.assertEqual(r["conflicts"],1)
  self.assert_hold(self.open().replay(),"HISTORICAL_FORK_RETAINED_HOLD")
 def test_13_fork_blocks_future_consume(self):
  self.bootstrap();self.append("preserve_fork",self.tip(journal_tip=h("fork")),expected_tip=TIP)
  self.assert_hold(self.append("consume",self.tip(1,"session-0000002","nonce-B-abcdefghijklmnopqrst"),expected_tip=TIP),"HISTORICAL_FORK_RETAINED_HOLD")
 def test_14_conflicting_consume_denied(self):
  self.bootstrap()
  self.assert_hold(self.append("consume",self.tip(journal_tip=h("fork")),expected_tip=TIP),"SIGNED_TIP_CONFLICT_REQUIRES_FORK_HOLD")
 def test_15_no_false_fork(self):
  self.bootstrap()
  self.assert_hold(self.append("preserve_fork",self.tip(),expected_tip=TIP),"NO_CONFLICT_TO_PRESERVE_HOLD")
 def test_16_stale_head(self):
  self.bootstrap()
  self.assert_hold(self.r.enroll(Enrollment("third","third","third",self.enrollments[0].public_key),expected_head=ZERO,expected_count=0),"EXPECTED_ANCHOR_FORK_HOLD")
 def test_17_stale_count(self):
  self.bootstrap()
  self.assert_hold(self.r.enroll(self.enrollments[0],expected_head=self.r.replay()["head"],expected_count=0),"STALE_REGISTRY_SNAPSHOT_HOLD")
 def test_18_deleted_history_with_anchor(self):
  self.bootstrap();prior=self.r.replay()
  self.path.write_bytes(b"")
  self.assert_hold(self.open().replay(expected_head=prior["head"]),"EXPECTED_ANCHOR_FORK_HOLD")
 def test_19_deleted_history_without_anchor_undetected(self):
  self.bootstrap();self.path.write_bytes(b"")
  self.assert_hold(self.open().replay(),"LOCAL_REGISTRY_PARITY_CUSTODY_UNPROVEN_HOLD")
 def test_20_truncated_line(self):
  self.bootstrap();self.path.write_bytes(self.path.read_bytes()[:-3])
  self.assert_hold(self.r.replay(),"INTERRUPTED_LINE_QUARANTINE_HOLD")
 def test_21_corrupt_digest(self):
  self.bootstrap()
  rows=[json.loads(x) for x in self.path.read_text().splitlines()]
  rows[0]["digest"]=h("corrupt")
  self.path.write_bytes(b"".join(canonical(x)+b"\n" for x in rows))
  self.assert_hold(self.r.replay(),"HISTORICAL_DIGEST_FORK_HOLD")
 def test_22_noncanonical_line(self):
  self.bootstrap();x=json.loads(self.path.read_text().splitlines()[0])
  self.path.write_text(json.dumps(x,indent=2)+"\n")
  self.assert_hold(self.r.replay(),"CORRUPTED_REGISTRY_HOLD")
 def test_23_signature_forged(self):
  self.bootstrap()
  bad=dataclasses.replace(self.tip(),signature=b"false")
  self.assert_hold(self.append("consume",bad,expected_tip=TIP),"INVALID_SIGNED_TIP_HOLD")
 def test_24_changed_original(self):
  self.bootstrap()
  bad=self.tip(original_sha256=h("changed"))
  self.assert_hold(self.append("consume",bad,expected_tip=TIP),"INVALID_SIGNED_TIP_HOLD")
 def test_25_missing_directory(self):
  r=Registry(self.path.parent/"missing"/"registry",artifact_id=15633242795,original_sha256=ORIGINAL,frozen_sha256=FROZEN)
  self.assert_hold(r.replay(),"STORAGE_QUARANTINE_HOLD")
 def test_26_no_repair_after_corruption(self):
  self.bootstrap();self.path.write_bytes(b"invalid\n");old=self.path.read_bytes()
  self.assert_hold(self.r.enroll(self.enrollments[0],expected_head=ZERO,expected_count=0),"CORRUPTED_REGISTRY_HOLD")
  self.assertEqual(self.path.read_bytes(),old)
 def test_27_deterministic_replay(self):
  self.bootstrap();self.assertEqual(self.r.replay(),self.open().replay())
if __name__=="__main__":unittest.main()
