import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"509"))
import test_transcripts as upstream
from succession import PinSuccession,Rotation,canonical,digest,ZERO
def h(x):return hashlib.sha256(x.encode()).hexdigest()
class RotationTests(unittest.TestCase):
 def setUp(self):
  f=upstream.TranscriptTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append()
  self.transcript=f.path.read_bytes()
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.path=Path(self.temp.name)/"pin-succession.jsonl"
  self.pins={op.identity:h("initial-cert-"+op.identity) for op in f.operators}
  self.registry=self.open()
 def open(self):return PinSuccession(self.path,self.f.operators,self.pins,
   original_zip_sha256=self.f.base.f.fixture.original,
   frozen_head_sha256=self.f.base.f.fixture.frozen)
 def claims(self,epoch=1,transcript=None,previous=None,successors=None):
  if transcript is None:transcript=self.transcript
  if previous is None:previous=self.pins
  if successors is None:successors={op.identity:h("next-cert-"+op.identity+"-"+str(epoch)) for op in self.f.operators}
  from transcripts import scan
  n,tip,*_=scan(transcript,self.f.operators,self.registry.original,self.registry.frozen)
  out=[]
  for i,op in enumerate(self.f.operators):
   r=Rotation(op.identity,op.key_id,
     "epoch-"+str(i)+"-"+str(epoch)+"-abcdefghijkl",
     "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
     previous[op.identity],successors[op.identity],
     hashlib.sha256(transcript).hexdigest(),tip,n,
     self.registry.original,self.registry.frozen,b"")
   out.append(dataclasses.replace(r,signature=self.f.keys[i].sign(canonical(r.payload()))))
  return out
 def record(self,claims=None,transcript=None,epoch=1,previous=None,successors=None):
  if transcript is None:transcript=self.transcript
  if claims is None:claims=self.claims(epoch,transcript,previous,successors)
  return self.registry.rotate(claims,transcript,expected_head=self.registry.inspect()["head"])
 def advance_transcript(self,epoch=2):
  self.f.append(epoch=epoch)
  self.transcript=self.f.path.read_bytes()
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertFalse(r["independent_operator_verified"])
  self.assertFalse(r["external_anchor_readback_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.registry.inspect(),"LOCAL_PIN_SUCCESSION_REPLAY_HOLD")
 def test_02_first_two_signer_rotation(self):
  self.assertEqual(self.check(self.record(),"SIGNED_PIN_SUCCESSION_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart(self):
  r=self.record()
  self.check(self.open().inspect(expected_head=r["head"]),"LOCAL_PIN_SUCCESSION_REPLAY_HOLD")
 def test_04_second_rotation_with_fresh_transcript(self):
  self.record();self.advance_transcript()
  previous={op.identity:h("next-cert-"+op.identity+"-1") for op in self.f.operators}
  self.check(self.record(epoch=2,previous=previous),"SIGNED_PIN_SUCCESSION_CUSTODY_UNPROVEN_HOLD")
 def test_05_same_frozen_transcript_rejected(self):
  self.record()
  previous={op.identity:h("next-cert-"+op.identity+"-1") for op in self.f.operators}
  self.check(self.record(epoch=2,previous=previous),"FROZEN_TRANSCRIPT_REPLAY_OR_ROLLBACK_HOLD")
 def test_06_consumed_epoch(self):
  self.record();self.advance_transcript()
  self.check(self.record(),"CONSUMED_PIN_ROTATION_CHALLENGE_HOLD")
 def test_07_replayed_nonce_with_new_epoch(self):
  self.record();self.advance_transcript()
  c=self.claims(2);c[0]=dataclasses.replace(c[0],nonce=self.claims()[0].nonce)
  c[0]=dataclasses.replace(c[0],signature=self.f.keys[0].sign(canonical(c[0].payload())))
  self.check(self.record(c),"CONSUMED_PIN_ROTATION_CHALLENGE_HOLD")
 def test_08_replay_after_restart(self):
  self.record();self.advance_transcript()
  self.registry=self.open()
  self.check(self.record(),"CONSUMED_PIN_ROTATION_CHALLENGE_HOLD")
 def test_09_bad_signature(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],signature=b"fake")
  self.check(self.record(c),"TWO_VALID_PIN_ROTATION_SIGNATURES_REQUIRED_HOLD")
 def test_10_original_zip_substituted(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],original_zip_sha256=h("different"))
  c[0]=dataclasses.replace(c[0],signature=self.f.keys[0].sign(canonical(c[0].payload())))
  self.check(self.record(c),"TWO_VALID_PIN_ROTATION_SIGNATURES_REQUIRED_HOLD")
 def test_11_wrong_frozen_head(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],frozen_head_sha256=h("different"))
  c[0]=dataclasses.replace(c[0],signature=self.f.keys[0].sign(canonical(c[0].payload())))
  self.check(self.record(c),"TWO_VALID_PIN_ROTATION_SIGNATURES_REQUIRED_HOLD")
 def test_12_cloned_operators(self):
  bad=dataclasses.replace(self.f.operators[1],claimed_administrator=self.f.operators[0].claimed_administrator)
  with self.assertRaises(ValueError):
   PinSuccession(self.path,[self.f.operators[0],bad],self.pins,
      original_zip_sha256=self.registry.original,frozen_head_sha256=self.registry.frozen)
 def test_13_duplicate_signing_identity(self):
  self.check(self.record([self.claims()[0],self.claims()[0]]),"TWO_DISTINCT_OPERATORS_REQUIRED_HOLD")
 def test_14_wrong_previous_pin_preserved_fork(self):
  c=self.claims()
  c[0]=dataclasses.replace(c[0],previous_certificate_sha256=h("foreign-pin"))
  c[0]=dataclasses.replace(c[0],signature=self.f.keys[0].sign(canonical(c[0].payload())))
  r=self.check(self.record(c),"RETAINED_PIN_SUCCESSION_FORK_HOLD")
  self.assertEqual(r["retained_forks"],1)
 def test_15_reused_historical_pin_refused(self):
  c=self.claims()
  c[0]=dataclasses.replace(c[0],successor_certificate_sha256=c[0].previous_certificate_sha256)
  c[0]=dataclasses.replace(c[0],signature=self.f.keys[0].sign(canonical(c[0].payload())))
  self.check(self.record(c),"RETAINED_PIN_SUCCESSION_FORK_HOLD")
 def test_16_two_claims_same_successor(self):
  c=self.claims();c[1]=dataclasses.replace(c[1],successor_certificate_sha256=c[0].successor_certificate_sha256)
  c[1]=dataclasses.replace(c[1],signature=self.f.keys[1].sign(canonical(c[1].payload())))
  self.check(self.record(c),"RETAINED_PIN_SUCCESSION_FORK_HOLD")
 def test_17_transcript_signature_claim_fork(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],transcript_sha256=h("fake-transcript"))
  c[0]=dataclasses.replace(c[0],signature=self.f.keys[0].sign(canonical(c[0].payload())))
  self.check(self.record(c),"RETAINED_PIN_SUCCESSION_FORK_HOLD")
 def test_18_fork_retained_across_restart(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],transcript_head=h("fork"))
  c[0]=dataclasses.replace(c[0],signature=self.f.keys[0].sign(canonical(c[0].payload())))
  self.record(c)
  self.check(self.open().inspect(),"RETAINED_PIN_SUCCESSION_FORK_HOLD")
 def test_19_fork_retained_after_valid_successor(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],transcript_head=h("fork"))
  c[0]=dataclasses.replace(c[0],signature=self.f.keys[0].sign(canonical(c[0].payload())))
  self.record(c)
  self.advance_transcript()
  self.record(self.claims(2))
  self.check(self.open().inspect(),"RETAINED_PIN_SUCCESSION_FORK_HOLD")
 def test_20_corrupt_transcript(self):
  self.check(self.registry.rotate(self.claims(),b"bad\n",expected_head=ZERO),"INVALID_FROZEN_TRANSCRIPT_ANCESTRY_HOLD")
 def test_21_truncated_transcript(self):
  self.check(self.registry.rotate(self.claims(),self.transcript[:-1],expected_head=ZERO),"INVALID_FROZEN_TRANSCRIPT_ANCESTRY_HOLD")
 def test_22_wrong_expected_transcript_tip(self):
  self.check(self.registry.rotate(self.claims(),self.transcript,expected_head=ZERO,
    expected_transcript_head=h("wrong")),"EXTERNAL_TRANSCRIPT_ANCHOR_FORK_HOLD")
 def test_23_missing_transcript_bytes(self):
  self.check(self.registry.rotate(self.claims(),None,expected_head=ZERO),"EXACT_FROZEN_TRANSCRIPT_BYTES_REQUIRED_HOLD")
 def test_24_missing_ledger_head(self):
  self.check(self.registry.rotate(self.claims(),self.transcript,expected_head=None),"EXPECTED_PIN_ANCHOR_REQUIRED_HOLD")
 def test_25_stale_ledger_head(self):
  self.record()
  self.check(self.registry.rotate(self.claims(2),self.transcript,expected_head=ZERO),"EXPECTED_PIN_LEDGER_HEAD_FORK_HOLD")
 def test_26_truncated_local_ledger(self):
  self.record();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_PIN_LEDGER_HOLD")
 def test_27_bad_json_local_ledger(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_PIN_LEDGER_HOLD")
 def test_28_changed_digest(self):
  self.record();row=json.loads(self.path.read_text());row["digest"]=h("altered")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"PIN_LEDGER_DIGEST_FORK_HOLD")
 def test_29_no_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.registry.rotate(self.claims(),self.transcript,expected_head=ZERO),"CORRUPTED_PIN_LEDGER_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_30_missing_storage(self):
  other=PinSuccession(self.path.parent/"missing"/"ledger",self.f.operators,self.pins,
    original_zip_sha256=self.registry.original,frozen_head_sha256=self.registry.frozen)
  self.check(other.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_31_deterministic(self):
  self.record();self.assertEqual(self.registry.inspect(),self.open().inspect())
if __name__=="__main__":unittest.main()
