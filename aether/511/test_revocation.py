import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"510"))
import test_succession as prior
from revocation import Anchor,Receipt,RevocationLedger,canonical,digest,ZERO
def h(s):return hashlib.sha256(s.encode()).hexdigest()
class RevocationTests(unittest.TestCase):
 def setUp(self):
  f=prior.RotationTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.record();self.source=f.path.read_bytes()
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/"revocations.jsonl"
  self.anchor_key=Ed25519PrivateKey.generate()
  a=Anchor("synthetic-anchor","same-local-process.example",
     self.anchor_key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
  self.anchor=dataclasses.replace(a,enrollment_sha256=a.pin())
  self.registry=self.open()
 def open(self):
  return RevocationLedger(self.path,self.f.f.operators,self.anchor,self.f.pins,
     original_sha256=self.f.registry.original,frozen_sha256=self.f.registry.frozen)
 def receipt(self,i=0,n=1,event="CHECKPOINT",source=None,**changes):
  if source is None:source=self.source
  from succession import replay
  count,tip,*_=replay(source,self.f.f.operators,self.f.pins,
    self.f.registry.original,self.f.registry.frozen)
  op=self.f.f.operators[i]
  r=Receipt(op.identity,op.key_id,event,
    "epoch-"+str(i)+"-"+str(n)+"-abcdefghijkl",
    "nonce-"+str(i)+"-"+str(n)+"-abcdefghijklmnopqrst",
    tip,count,hashlib.sha256(source).hexdigest(),
    self.f.registry.original,self.f.registry.frozen,self.anchor.identity,b"",b"")
  r=dataclasses.replace(r,**changes)
  signed=self.f.f.keys[i].sign(canonical(r.payload()))
  r=dataclasses.replace(r,operator_signature=signed)
  return dataclasses.replace(r,anchor_signature=self.anchor_key.sign(canonical(r.anchor_payload())))
 def submit(self,receipt=None,source=None):
  if source is None:source=self.source
  if receipt is None:receipt=self.receipt(source=source)
  return self.registry.append(receipt,source,expected_head=self.registry.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["independent_anchor_custody_verified"])
  self.assertEqual(r["externally_acquired_receipts"],0)
  self.assertFalse(r["original_444_zip_observed"])
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.registry.inspect(),"LOCAL_RECEIPT_PARITY_HOLD")
 def test_02_signed_checkpoint(self):
  self.assertEqual(self.check(self.submit(),"LOCALLY_SIGNED_CHECKPOINT_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart(self):
  r=self.submit()
  self.check(self.open().inspect(expected_head=r["head"]),"LOCAL_RECEIPT_PARITY_HOLD")
 def test_04_signed_revocation(self):
  r=self.check(self.submit(self.receipt(event="REVOKE")),"LOCALLY_SIGNED_REVOCATION_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["revoked_keys"],1)
 def test_05_revocation_persists_after_restart(self):
  self.submit(self.receipt(event="REVOKE"))
  self.check(self.open().inspect(),"LOCAL_RECEIPT_PARITY_HOLD")
  self.check(self.open().append(self.receipt(n=2),self.source,expected_head=self.registry.inspect()["head"]),
    "REVOKED_OPERATOR_RESURRECTION_HOLD")
 def test_06_revoked_key_cannot_revoke_again(self):
  self.submit(self.receipt(event="REVOKE"))
  self.check(self.submit(self.receipt(n=2,event="REVOKE")),"REVOKED_OPERATOR_RESURRECTION_HOLD")
 def test_07_other_operator_still_active(self):
  self.submit(self.receipt(event="REVOKE"))
  self.check(self.submit(self.receipt(1,2)),"LOCALLY_SIGNED_CHECKPOINT_CUSTODY_UNPROVEN_HOLD")
 def test_08_second_operator_revoked(self):
  self.submit(self.receipt(event="REVOKE"))
  r=self.check(self.submit(self.receipt(1,2,"REVOKE")),"LOCALLY_SIGNED_REVOCATION_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["revoked_keys"],2)
 def test_09_both_revoked_no_new_receipts(self):
  self.submit(self.receipt(event="REVOKE"))
  self.submit(self.receipt(1,2,"REVOKE"))
  self.check(self.submit(self.receipt(1,3)),"REVOKED_OPERATOR_RESURRECTION_HOLD")
 def test_10_replay_epoch(self):
  self.submit()
  self.check(self.submit(),"CONSUMED_RECEIPT_CHALLENGE_HOLD")
 def test_11_reused_nonce_with_new_epoch(self):
  self.submit()
  self.check(self.submit(self.receipt(n=2,nonce=self.receipt().nonce)),
    "CONSUMED_RECEIPT_CHALLENGE_HOLD")
 def test_12_replay_across_restart(self):
  self.submit();self.registry=self.open()
  self.check(self.submit(),"CONSUMED_RECEIPT_CHALLENGE_HOLD")
 def test_13_operator_signature_forgery(self):
  r=dataclasses.replace(self.receipt(),operator_signature=b"fake")
  self.check(self.submit(r),"INVALID_OPERATOR_OR_ANCHOR_SIGNATURE_HOLD")
 def test_14_anchor_signature_forgery(self):
  r=dataclasses.replace(self.receipt(),anchor_signature=b"fake")
  self.check(self.submit(r),"INVALID_OPERATOR_OR_ANCHOR_SIGNATURE_HOLD")
 def test_15_substituted_operator_key_id(self):
  self.check(self.submit(self.receipt(key_id="not-original")),
    "INVALID_OPERATOR_OR_ANCHOR_SIGNATURE_HOLD")
 def test_16_substituted_original_archive(self):
  self.check(self.submit(self.receipt(original_sha256=h("substitute"))),
    "INVALID_OPERATOR_OR_ANCHOR_SIGNATURE_HOLD")
 def test_17_substituted_frozen_history(self):
  self.check(self.submit(self.receipt(frozen_sha256=h("substitute"))),
    "INVALID_OPERATOR_OR_ANCHOR_SIGNATURE_HOLD")
 def test_18_fake_external_anchor_identity(self):
  self.check(self.submit(self.receipt(anchor_identity="foreign-admin")),
    "INVALID_OPERATOR_OR_ANCHOR_SIGNATURE_HOLD")
 def test_19_signed_source_head_disagreement_is_fork(self):
  r=self.check(self.submit(self.receipt(source_tip=h("other"))),"RETAINED_CUSTODY_FORK_HOLD")
  self.assertEqual(r["retained_forks"],1)
 def test_20_fork_retained_after_restart(self):
  self.submit(self.receipt(source_tip=h("other")))
  self.check(self.open().inspect(),"RETAINED_CUSTODY_FORK_HOLD")
 def test_21_fork_does_not_revoke_operator(self):
  self.submit(self.receipt(event="REVOKE",source_tip=h("other")))
  r=self.check(self.submit(self.receipt(n=2)),"LOCALLY_SIGNED_CHECKPOINT_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["revoked_keys"],0)
  self.check(self.open().inspect(),"RETAINED_CUSTODY_FORK_HOLD")
 def test_22_corrupted_prior_pin_history(self):
  self.check(self.registry.append(self.receipt(),b"bad\n",expected_head=ZERO),"CORRUPTED_PIN_SOURCE_HOLD")
 def test_23_truncated_prior_pin_history(self):
  self.check(self.registry.append(self.receipt(),self.source[:-1],expected_head=ZERO),
    "CORRUPTED_PIN_SOURCE_HOLD")
 def test_24_bad_expected_source_tip(self):
  self.check(self.registry.append(self.receipt(),self.source,expected_head=ZERO,
    expected_source_head=h("wrong")),"CLAIMED_EXTERNAL_SOURCE_ANCHOR_FORK_HOLD")
 def test_25_missing_source(self):
  self.check(self.registry.append(self.receipt(),None,expected_head=ZERO),
    "FROZEN_PIN_SOURCE_BYTES_REQUIRED_HOLD")
 def test_26_missing_expected_ledger_head(self):
  self.check(self.registry.append(self.receipt(),self.source,expected_head=None),
    "EXPECTED_RECEIPT_HEAD_REQUIRED_HOLD")
 def test_27_stale_ledger_head(self):
  self.submit()
  self.check(self.registry.append(self.receipt(n=2),self.source,expected_head=ZERO),
    "EXPECTED_RECEIPT_HEAD_FORK_HOLD")
 def test_28_truncated_local_ledger(self):
  self.submit();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_RECEIPT_JOURNAL_HOLD")
 def test_29_bad_json(self):
  self.path.write_bytes(b"invalid\n")
  self.check(self.open().inspect(),"CORRUPTED_RECEIPT_JOURNAL_HOLD")
 def test_30_changed_digest(self):
  self.submit();r=json.loads(self.path.read_text());r["digest"]=h("altered")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"RECEIPT_DIGEST_FORK_HOLD")
 def test_31_no_history_repair(self):
  self.path.write_bytes(b"bad\n");original=self.path.read_bytes()
  self.check(self.registry.append(self.receipt(),self.source,expected_head=ZERO),
    "CORRUPTED_RECEIPT_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),original)
 def test_32_missing_directory(self):
  other=RevocationLedger(self.path.parent/"missing"/"ledger",self.f.f.operators,
    self.anchor,self.f.pins,original_sha256=self.f.registry.original,
    frozen_sha256=self.f.registry.frozen)
  self.check(other.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_33_clone_anchor_key_rejected(self):
  a=dataclasses.replace(self.anchor,public_key=self.f.f.operators[0].public_key,enrollment_sha256="")
  a=dataclasses.replace(a,enrollment_sha256=a.pin())
  with self.assertRaises(ValueError):
   RevocationLedger(self.path,self.f.f.operators,a,self.f.pins,
      original_sha256=self.f.registry.original,frozen_sha256=self.f.registry.frozen)
 def test_34_deterministic(self):
  self.submit();self.assertEqual(self.open().inspect(),self.registry.inspect())
if __name__=="__main__":unittest.main()
