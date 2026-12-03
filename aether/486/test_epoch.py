import dataclasses
import hashlib
import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from epoch import Pin,Epoch,canonical,qualify,ZERO

def h(s):return hashlib.sha256(s.encode()).hexdigest()
ZIP=h("synthetic original ZIP")
OLD=h("old local history")
NEW=h("new local history")

class EpochQualification(unittest.TestCase):
 def setUp(self):
  self.key=Ed25519PrivateKey.generate()
  self.pin=Pin("external-b","keeper-b.example","key-b",
    self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw))
  self.first=self.sign(Epoch("external-b","keeper-b.example","key-b",
   15633242795,ZIP,1,OLD,ZERO,h("challenge-1"),b""))
  self.second=self.sign(dataclasses.replace(self.first,epoch=2,
      local_head=NEW,previous_checkpoint=self.first.commitment(),
      nonce_commitment=h("challenge-2"),signature=b""))
  self.records=[self.first,self.second]
 def sign(self,item):
  return dataclasses.replace(item,signature=self.key.sign(canonical(item.payload())))
 def check(self,records=None,expected="SIGNED_MONOTONIC_CLAIMS_CUSTODY_UNPROVEN_HOLD",pin=None,**kw):
  out=qualify(self.records if records is None else records,
    self.pin if pin is None else pin,artifact_id=15633242795,
    original_sha256=ZIP,**kw)
  self.assertEqual(out["classification"],expected)
  self.assertEqual(out["authority"],"HOLD")
  self.assertEqual(out["accepted_witnesses"],0)
  for name in ("remote_readback_performed","external_key_custody_verified",
    "independent_historical_finality_verified","historical_repair_authorized",
    "recovery_authorized"):
   self.assertFalse(out[name])
  return out
 def test_01_two_signed_epochs_hold(self):self.check()
 def test_02_empty(self):self.check([],expected="MISSING_EXTERNAL_EPOCH_HISTORY_HOLD")
 def test_03_wrong_type(self):self.check(["invalid"],expected="INVALID_EPOCH_RECORD_HOLD")
 def test_04_capacity(self):self.check(max_epochs=1,expected="CAPACITY_OR_TYPE_HOLD")
 def test_05_frozen_epoch_replay(self):
  self.check([self.first],expected="FROZEN_EXTERNAL_EPOCH_REPLAY_HOLD",minimum_epoch=2)
 def test_06_old_head_against_new_epoch(self):
  self.check(expected="RECONSTRUCTED_LOCAL_HISTORY_FORK_HOLD",current_local_head=OLD)
 def test_07_exact_new_head(self):self.check(current_local_head=NEW)
 def test_08_asserted_latest_checkpoint(self):
  self.check(minimum_checkpoint=self.second.commitment())
 def test_09_asserted_older_checkpoint(self):
  self.check(expected="INDEPENDENTLY_ASSERTED_HEAD_FORK_HOLD",
    minimum_checkpoint=self.first.commitment())
 def test_10_reordered_epochs(self):
  self.check([self.second,self.first],expected="EPOCH_ANCESTRY_ROLLBACK_HOLD")
 def test_11_missing_genesis(self):
  self.check([self.second],expected="EPOCH_ANCESTRY_ROLLBACK_HOLD")
 def test_12_changed_parent(self):
  item=self.sign(dataclasses.replace(self.second,previous_checkpoint=h("fork"),signature=b""))
  self.check([self.first,item],expected="EPOCH_ANCESTRY_ROLLBACK_HOLD")
 def test_13_reused_nonce(self):
  item=self.sign(dataclasses.replace(self.second,nonce_commitment=self.first.nonce_commitment,signature=b""))
  self.check([self.first,item],expected="CHALLENGE_NONCE_REUSE_HOLD")
 def test_14_invalid_signature(self):
  self.check([self.first,dataclasses.replace(self.second,signature=b"bad")],
    expected="INVALID_EPOCH_SIGNATURE_HOLD")
 def test_15_mutated_epoch_head(self):
  self.check([self.first,dataclasses.replace(self.second,local_head=OLD)],
    expected="INVALID_EPOCH_SIGNATURE_HOLD")
 def test_16_wrong_keeper(self):
  self.check([dataclasses.replace(self.first,keeper="other")],
    expected="EPOCH_KEEPER_SUBSTITUTION_HOLD")
 def test_17_wrong_original(self):
  item=self.sign(dataclasses.replace(self.first,original_sha256=h("forged"),signature=b""))
  self.check([item],expected="ORIGINAL_ARCHIVE_FORK_HOLD")
 def test_18_swapped_public_key(self):
  key=Ed25519PrivateKey.generate()
  p=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
  self.check(pin=dataclasses.replace(self.pin,public_key=p),
    expected="INVALID_EPOCH_SIGNATURE_HOLD")
 def test_19_untrusted_provider(self):
  self.check(pin=dataclasses.replace(self.pin,domain="github.com"),
    expected="UNTRUSTED_EXTERNAL_EPOCH_PIN_HOLD")
 def test_20_bad_nonce(self):
  item=self.sign(dataclasses.replace(self.first,nonce_commitment="bad",signature=b""))
  self.check([item],expected="INVALID_EPOCH_COMMITMENT_HOLD")
 def test_21_invalid_local_head(self):
  self.check(current_local_head="bad",expected="INVALID_LOCAL_HEAD_HOLD")
 def test_22_invalid_challenge(self):
  with self.assertRaises(ValueError):
   qualify(self.records,self.pin,artifact_id=0,original_sha256=ZIP)
 def test_23_same_history_deterministic(self):self.assertEqual(self.check(),self.check())
 def test_24_signature_binding(self):
  changed=self.sign(dataclasses.replace(self.second,local_head=h("other"),signature=b""))
  self.check([self.first,changed],current_local_head=NEW,
    expected="RECONSTRUCTED_LOCAL_HISTORY_FORK_HOLD")
 def test_25_claim_without_independent_storage(self):
  self.assertTrue(self.check()["authenticated_claim_signatures"])
if __name__=="__main__":unittest.main()
