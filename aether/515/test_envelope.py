import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"514"))
import test_manifest as previous
from envelope import AcquisitionLedger,Envelope,canonical,ZERO,source_state

def h(s):return hashlib.sha256(s.encode()).hexdigest()
class EnvelopeTests(unittest.TestCase):
 def setUp(self):
  f=previous.ManifestTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.add()
  self.source=f.path.read_bytes()
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  self.path=Path(t.name)/"envelopes.jsonl"
  self.registry=self.open()
 def open(self):
  return AcquisitionLedger(self.path,self.f.f.keep,
    original_sha256=self.f.registry.original,
    frozen_sha256=self.f.registry.frozen)
 def envelope(self,i=0,epoch=1,source=None,**changes):
  if source is None:source=self.source
  state=source_state(source,self.f.f.keep,self.registry.original,self.registry.frozen)
  keeper=self.f.f.keep[i]
  e=Envelope(keeper.identity,keeper.domain,"external-claim-"+str(i)+".example",
   "session-"+str(i)+"-"+str(epoch)+"-abcdefghijk",
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
   epoch,state[0],state[1],state[2],state[3],state[4],
   state[5][keeper.identity],self.registry.original,self.registry.frozen,b"")
  e=dataclasses.replace(e,**changes)
  return dataclasses.replace(e,signature=self.f.f.f.keys[i].sign(canonical(e.payload())))
 def pair(self,epoch=1,copies=None):
  if copies is None:copies=[self.source,self.source]
  return [self.envelope(i,epoch,copies[i]) for i in range(2)]
 def append(self,claims=None,copies=None,epoch=1):
  if copies is None:copies=[self.source,self.source]
  if claims is None:claims=self.pair(epoch,copies)
  return self.registry.append(claims,copies,expected_tip=self.registry.inspect()["ledger_tip"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["observed_external_acquisitions"],0)
  self.assertFalse(r["independent_operator_control_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def grow(self,round=2):
  self.f.add(n=round)
  self.source=self.f.path.read_bytes()
 def test_01_empty(self):self.check(self.registry.inspect(),"LOCAL_ENVELOPE_REPLAY_HOLD")
 def test_02_signed_parity_stays_hold(self):
  v=self.check(self.append(),"SYNTHETIC_ACQUISITION_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(v["ledger_records"],1);self.assertEqual(v["source_nonce_highwater"],1)
 def test_03_restart_exact_digest(self):
  v=self.append()
  self.check(self.open().inspect(expected_tip=v["ledger_tip"]),"LOCAL_ENVELOPE_REPLAY_HOLD")
 def test_04_growing_highwater(self):
  self.append()
  self.grow()
  v=self.check(self.append(epoch=2),"SYNTHETIC_ACQUISITION_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(v["source_nonce_highwater"],2)
 def test_05_repeat_epoch(self):
  self.append();self.check(self.append(),"ALIASED_ENDPOINT_OR_REPLAYED_HIGHWATER_HOLD")
 def test_06_reused_nonce_after_new_epoch(self):
  self.append()
  c=self.pair(2);c[0]=self.envelope(0,2,challenge_nonce=self.envelope().challenge_nonce)
  self.check(self.append(c),"ALIASED_ENDPOINT_OR_REPLAYED_HIGHWATER_HOLD")
 def test_07_reused_session_after_restart(self):
  self.append();self.registry=self.open()
  c=self.pair(2);c[0]=self.envelope(0,2,session=self.envelope().session)
  self.check(self.append(c),"ALIASED_ENDPOINT_OR_REPLAYED_HIGHWATER_HOLD")
 def test_08_falling_inherited_highwater(self):
  self.grow();self.append()
  # A valid claim with a lower source highwater cannot match the bytes.
  c=self.pair(2);c[0]=self.envelope(0,2,nonce_highwater=1)
  self.check(self.append(c),"ALIASED_ENDPOINT_OR_REPLAYED_HIGHWATER_HOLD")
 def test_09_replayed_old_source_population(self):
  old=self.source
  self.grow();self.append()
  self.check(self.append(copies=[old,old],claims=self.pair(2,[old,old])),
    "ALIASED_ENDPOINT_OR_REPLAYED_HIGHWATER_HOLD")
 def test_10_substituted_signed_source_prefix(self):
  self.append()
  self.f.path.write_bytes(b"")
  self.f.add(n=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"SOURCE_HISTORICAL_PREFIX_FORK_HOLD")
 def test_11_clone_keeper_identity(self):
  self.check(self.append([self.envelope(),self.envelope()]),
    "TWO_DISTINCT_KEEPERS_REQUIRED_HOLD")
 def test_12_same_endpoint_claim(self):
  c=self.pair()
  c[1]=self.envelope(1,endpoint_claim=c[0].endpoint_claim)
  self.check(self.append(c),"ALIASED_ENDPOINT_OR_REPLAYED_HIGHWATER_HOLD")
 def test_13_bad_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"forged")
  self.check(self.append(c),"TWO_AUTHENTICATED_ENVELOPES_REQUIRED_HOLD")
 def test_14_substituted_original_archive_pin(self):
  c=self.pair();c[0]=self.envelope(0,original_sha256=h("substituted"))
  self.check(self.append(c),"TWO_AUTHENTICATED_ENVELOPES_REQUIRED_HOLD")
 def test_15_substituted_frozen_pin(self):
  c=self.pair();c[0]=self.envelope(0,frozen_sha256=h("substituted"))
  self.check(self.append(c),"TWO_AUTHENTICATED_ENVELOPES_REQUIRED_HOLD")
 def test_16_wrong_source_sha(self):
  c=self.pair();c[0]=self.envelope(0,source_sha256=h("wrong"))
  self.check(self.append(c),"SIGNED_ENVELOPE_SOURCE_MISMATCH_HOLD")
 def test_17_wrong_byte_count(self):
  c=self.pair();c[0]=self.envelope(0,source_bytes=2)
  self.check(self.append(c),"SIGNED_ENVELOPE_SOURCE_MISMATCH_HOLD")
 def test_18_wrong_source_tip(self):
  c=self.pair();c[0]=self.envelope(0,source_tip=h("wrong"))
  self.check(self.append(c),"SIGNED_ENVELOPE_SOURCE_MISMATCH_HOLD")
 def test_19_wrong_dispute_count(self):
  c=self.pair();c[0]=self.envelope(0,source_disputes=5)
  self.check(self.append(c),"SIGNED_ENVELOPE_SOURCE_MISMATCH_HOLD")
 def test_20_signed_competing_source_histories(self):
  old=self.source;self.grow()
  copies=[old,self.source]
  r=self.check(self.append(copies=copies),"RETAINED_ACQUISITION_DISPUTE_HOLD")
  self.assertEqual(r["retained_disputes"],1)
 def test_21_dispute_survives_reopen(self):
  old=self.source;self.grow()
  self.append(copies=[old,self.source])
  self.check(self.open().inspect(),"RETAINED_ACQUISITION_DISPUTE_HOLD")
 def test_22_dispute_survives_later_parity(self):
  old=self.source;self.grow()
  self.append(copies=[old,self.source])
  self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_ACQUISITION_DISPUTE_HOLD")
 def test_23_missing_source_copy(self):
  self.check(self.registry.append(self.pair(),[self.source],expected_tip=ZERO),
    "TWO_SOURCE_ACQUISITION_COPIES_REQUIRED_HOLD")
 def test_24_corrupted_source(self):
  self.check(self.append(self.pair(),[self.source,b"bad\n"]),"INVALID_SIGNED_MANIFEST_SOURCE_HOLD")
 def test_25_truncated_source(self):
  self.check(self.append(self.pair(),[self.source,self.source[:-1]]),
    "INVALID_SIGNED_MANIFEST_SOURCE_HOLD")
 def test_26_missing_expected_tip(self):
  self.check(self.registry.append(self.pair(),[self.source]*2,expected_tip=None),
    "EXPECTED_ENVELOPE_TIP_REQUIRED_HOLD")
 def test_27_stale_expected_tip(self):
  self.append()
  self.check(self.registry.append(self.pair(2),[self.source]*2,expected_tip=ZERO),
    "EXPECTED_ENVELOPE_TIP_FORK_HOLD")
 def test_28_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_ENVELOPE_JOURNAL_HOLD")
 def test_29_corrupted_journal(self):
  self.path.write_bytes(b"garbled\n")
  self.check(self.open().inspect(),"CORRUPTED_ENVELOPE_JOURNAL_HOLD")
 def test_30_tampered_historical_hash(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h("tampered")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"ENVELOPE_DIGEST_FORK_HOLD")
 def test_31_no_automatic_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.registry.append(self.pair(),[self.source]*2,expected_tip=ZERO),
    "CORRUPTED_ENVELOPE_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_32_storage_failure(self):
  d=AcquisitionLedger(self.path.parent/"missing"/"journal",self.f.f.keep,
   original_sha256=self.registry.original,frozen_sha256=self.registry.frozen)
  self.check(d.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_33_cloned_key_enrollment(self):
  k=dataclasses.replace(self.f.f.keep[1],public_key=self.f.f.keep[0].public_key,
   enrollment_sha256="")
  k=dataclasses.replace(k,enrollment_sha256=k.enrollment())
  with self.assertRaises(ValueError):
   AcquisitionLedger(self.path,[self.f.f.keep[0],k],
     original_sha256=self.registry.original,frozen_sha256=self.registry.frozen)
 def test_34_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.registry.inspect())
if __name__=="__main__":unittest.main()
