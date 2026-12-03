import dataclasses,hashlib,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from external import Pin,Receipt,canonical,qualify,ZERO
def h(x):return hashlib.sha256(x.encode()).hexdigest()
ARTIFACT=15633242795;ZIP=h("synthetic original");NONCE=h("nonce-1");OTHER=h("nonce-2")
class Qualification(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  self.pin=Pin("custodian-b","external.example","key-b",self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw))
  self.one=self.record(1,ZERO,NONCE,"ADMIT")
 def record(self,n,parent,nonce,decision="ADMIT",**kw):
  r=Receipt("custodian-b","external.example","key-b",n,parent,nonce,ARTIFACT,ZIP,decision,b"")
  r=dataclasses.replace(r,**kw)
  return dataclasses.replace(r,signature=self.key.sign(canonical(r.payload())))
 def check(self,records=None,expected="SIGNED_CONSUMPTION_HISTORY_CUSTODY_UNPROVEN_HOLD",**kw):
  r=qualify([self.one] if records is None else records,kw.pop("pin",self.pin),
    artifact_id=ARTIFACT,original_sha256=ZIP,**kw)
  self.assertEqual(r["classification"],expected)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["accepted_witnesses"],0)
  for flag in ("external_retention_verified","independent_remote_readback","recovery_authorized"):
   self.assertFalse(r[flag])
  return r
 def test_01_valid_signed_history_hold(self):self.check()
 def test_02_empty(self):self.check([],"MISSING_EXTERNAL_HISTORY_HOLD")
 def test_03_capacity(self):self.check(max_records=0,expected="CAPACITY_OR_TYPE_HOLD")
 def test_04_invalid_record(self):self.check(["invalid"],"INVALID_RECEIPT_HOLD")
 def test_05_wrong_sequence(self):self.check([self.record(2,ZERO,NONCE)],"HISTORICAL_ROLLBACK_OR_FORK_HOLD")
 def test_06_wrong_parent(self):self.check([self.record(1,OTHER,NONCE)],"HISTORICAL_ROLLBACK_OR_FORK_HOLD")
 def test_07_two_valid(self):self.check([self.one,self.record(2,self.one.digest(),OTHER)])
 def test_08_truncated_anchored(self):
  second=self.record(2,self.one.digest(),OTHER)
  self.check([self.one],"EXTERNAL_HEAD_FORK_HOLD",asserted_external_head=second.digest())
 def test_09_matching_head_not_custody(self):self.check(asserted_external_head=self.one.digest())
 def test_10_bad_head(self):self.check(expected="EXTERNAL_HEAD_FORK_HOLD",asserted_external_head="bad")
 def test_11_wrong_custodian(self):self.check([self.record(1,ZERO,NONCE,custodian="other")],"CUSTODIAN_PIN_FORK_HOLD")
 def test_12_wrong_domain(self):self.check([self.record(1,ZERO,NONCE,domain="changed.example")],"CUSTODIAN_PIN_FORK_HOLD")
 def test_13_wrong_key(self):self.check([self.record(1,ZERO,NONCE,key_id="other")],"CUSTODIAN_PIN_FORK_HOLD")
 def test_14_missing_pin(self):self.check(pin=None,expected="UNPINNED_EXTERNAL_KEEPER_HOLD")
 def test_15_substituted_key(self):
  other=Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
  self.check(pin=dataclasses.replace(self.pin,public_key=other),expected="SIGNATURE_INVALID_HOLD")
 def test_16_forged_signature(self):self.check([dataclasses.replace(self.one,signature=b"bad")],"SIGNATURE_INVALID_HOLD")
 def test_17_original_identity(self):self.check([self.record(1,ZERO,NONCE,original_artifact_id=1)],"ORIGINAL_COMMITMENT_FORK_HOLD")
 def test_18_original_hash(self):self.check([self.record(1,ZERO,NONCE,original_zip_sha256=OTHER)],"ORIGINAL_COMMITMENT_FORK_HOLD")
 def test_19_duplicate_admission(self):
  second=self.record(2,self.one.digest(),NONCE)
  r=self.check([self.one,second],"SIGNED_CONSUMPTION_EQUIVOCATION_HOLD")
  self.assertEqual(r["conflicts"][0]["kind"],"DUPLICATE_ADMISSION")
 def test_20_conflicting_decision(self):
  second=self.record(2,self.one.digest(),NONCE,"DENY")
  self.check([self.one,second],"SIGNED_CONSUMPTION_EQUIVOCATION_HOLD")
 def test_21_denied_only(self):
  self.check([self.record(1,ZERO,NONCE,"DENY")],"EXPECTED_CONSUMPTION_UNOBSERVED_HOLD",expected_nonce=NONCE)
 def test_22_expected_present(self):self.check(expected_nonce=NONCE)
 def test_23_expected_missing(self):self.check(expected="EXPECTED_CONSUMPTION_UNOBSERVED_HOLD",expected_nonce=OTHER)
 def test_24_invalid_nonce(self):self.check(expected="INVALID_NONCE_CHALLENGE_HOLD",expected_nonce="bad")
 def test_25_bad_decision(self):self.check([self.record(1,ZERO,NONCE,"REPAIR")],"MALFORMED_CLAIM_HOLD")
 def test_26_reorder(self):
  second=self.record(2,self.one.digest(),OTHER)
  self.check([second,self.one],"HISTORICAL_ROLLBACK_OR_FORK_HOLD")
 def test_27_deterministic(self):self.assertEqual(self.check(),self.check())
 def test_28_invalid_original(self):
  with self.assertRaises(ValueError):qualify([self.one],self.pin,artifact_id=0,original_sha256=ZIP)
if __name__=="__main__":unittest.main()
