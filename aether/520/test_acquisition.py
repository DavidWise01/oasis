import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"519"))
import test_zip_consumption as prev
from acquisition import AcquisitionLedger,Attestation,canonical,ZERO,scan519
def h(x):return hashlib.sha256(x).hexdigest()
class AcquisitionTests(unittest.TestCase):
 def setUp(self):
  f=prev.ZipTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.zip=f.zip
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"acquisition.jsonl"
  self.registry=self.open()
 def open(self):
  return AcquisitionLedger(self.path,self.f.f.respondents,
    source_original_sha256=self.f.ledger.source_original,frozen_sha256=self.f.ledger.frozen)
 def claim(self,i=0,epoch=1,zip_bytes=None,**changes):
  if zip_bytes is None:zip_bytes=self.zip
  count,tip,*_=scan519(self.source,self.f.f.respondents,self.registry.frozen)
  c=Attestation(self.f.f.respondents[i].identity,
    "https://claimed-external-"+str(i)+".example/444.zip",
    epoch,"nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
    self.registry.inspect()["head"],h(self.source),count,tip,
    h(zip_bytes),len(zip_bytes),h(b"unverified-external-anchor"),
    self.registry.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.f.f.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,copies=None):
  if copies is None:copies=[self.zip,self.zip]
  return [self.claim(i,epoch,copies[i]) for i in range(2)]
 def append(self,claims=None,copies=None,source=None,epoch=1):
  if copies is None:copies=[self.zip,self.zip]
  if claims is None:claims=self.pair(epoch,copies)
  if source is None:source=self.source
  return self.registry.record(claims,source,copies,expected_tip=self.registry.inspect()["head"])
 def check(self,r,reason):
  self.assertEqual(r["classification"],reason)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["observed_external_zip_acquisitions"],0)
  self.assertFalse(r["externally_authenticated_anchor"])
  self.assertFalse(r["independent_source_control_verified"])
  self.assertFalse(r["historical_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.registry.inspect(),"LOCAL_ACQUISITION_REPLAY_HOLD")
 def test_02_locally_signed_zip_remains_hold(self):
  r=self.check(self.append(),"LOCAL_MIRROR_ZIP_ACQUISITION_UNVERIFIED_HOLD")
  self.assertEqual(r["consumed_challenges"],1)
 def test_03_restart_replay(self):
  r=self.append()
  self.check(self.open().inspect(expected_tip=r["head"]),"LOCAL_ACQUISITION_REPLAY_HOLD")
 def test_04_second_consumption(self):
  self.append()
  r=self.check(self.append(epoch=2),"LOCAL_MIRROR_ZIP_ACQUISITION_UNVERIFIED_HOLD")
  self.assertEqual(r["consumed_challenges"],2)
 def test_05_reused_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_ACQUISITION_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_ACQUISITION_HOLD")
 def test_07_repeated_nonce_new_epoch(self):
  self.append();c=self.pair(2)
  c[0]=self.claim(0,2,challenge_nonce=self.claim(0).challenge_nonce)
  self.check(self.append(c),"REPLAYED_OR_ALIASED_ACQUISITION_HOLD")
 def test_08_repeated_nonce_after_restart(self):
  self.append();self.registry=self.open()
  self.check(self.append(),"REPLAYED_OR_ALIASED_ACQUISITION_HOLD")
 def test_09_duplicate_identity(self):
  self.check(self.append([self.claim(),self.claim()]),"TWO_DISTINCT_ACQUISITION_IDENTITIES_REQUIRED_HOLD")
 def test_10_same_endpoint(self):
  c=self.pair();c[1]=self.claim(1,endpoint_claim=c[0].endpoint_claim)
  self.check(self.append(c),"REPLAYED_OR_ALIASED_ACQUISITION_HOLD")
 def test_11_bad_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"fake")
  self.check(self.append(c),"TWO_SIGNED_ACQUISITION_CLAIMS_REQUIRED_HOLD")
 def test_12_wrong_frozen_commitment(self):
  c=self.pair();c[0]=self.claim(0,frozen_sha256=h(b"wrong"))
  self.check(self.append(c),"TWO_SIGNED_ACQUISITION_CLAIMS_REQUIRED_HOLD")
 def test_13_bad_signed_parent(self):
  c=self.pair();c[0]=self.claim(0,parent_sha256=h(b"wrong"))
  self.check(self.append(c),"SIGNED_ACQUISITION_PARENT_FORK_HOLD")
 def test_14_stale_caller_tip(self):
  self.append()
  self.check(self.registry.record(self.pair(2),self.source,[self.zip]*2,expected_tip=ZERO),
    "EXPECTED_ACQUISITION_TIP_FORK_HOLD")
 def test_15_missing_caller_tip(self):
  self.check(self.registry.record(self.pair(),self.source,[self.zip]*2,expected_tip=None),
    "EXPECTED_ACQUISITION_TIP_REQUIRED_HOLD")
 def test_16_wrong_source_digest(self):
  c=self.pair();c[0]=self.claim(0,source_sha256=h(b"wrong"))
  self.check(self.append(c),"SIGNED_ACQUISITION_BYTES_FORK_HOLD")
 def test_17_wrong_source_count(self):
  c=self.pair();c[0]=self.claim(0,source_records=3)
  self.check(self.append(c),"SIGNED_ACQUISITION_BYTES_FORK_HOLD")
 def test_18_wrong_source_tip(self):
  c=self.pair();c[0]=self.claim(0,source_tip=h(b"wrong"))
  self.check(self.append(c),"SIGNED_ACQUISITION_BYTES_FORK_HOLD")
 def test_19_wrong_zip_digest(self):
  c=self.pair();c[0]=self.claim(0,zip_sha256=h(b"wrong"))
  self.check(self.append(c),"SIGNED_ACQUISITION_BYTES_FORK_HOLD")
 def test_20_wrong_zip_length(self):
  c=self.pair();c[0]=self.claim(0,zip_length=1)
  self.check(self.append(c),"SIGNED_ACQUISITION_BYTES_FORK_HOLD")
 def test_21_disputed_anchor_claim_retained(self):
  c=self.pair();c[0]=self.claim(0,externally_claimed_anchor=h(b"conflict"))
  r=self.check(self.append(c),"RETAINED_ACQUISITION_CONFLICT_HOLD")
  self.assertEqual(r["retained_conflicts"],1)
 def test_22_anchor_conflict_survives_restart(self):
  c=self.pair();c[0]=self.claim(0,externally_claimed_anchor=h(b"conflict"))
  self.append(c);self.check(self.open().inspect(),"RETAINED_ACQUISITION_CONFLICT_HOLD")
 def test_23_conflict_survives_later_match(self):
  c=self.pair();c[0]=self.claim(0,externally_claimed_anchor=h(b"conflict"))
  self.append(c);self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_ACQUISITION_CONFLICT_HOLD")
 def test_24_zip_copy_conflict(self):
  second=prev.fixture_zip(b"different simulated archive")
  r=self.check(self.append(copies=[self.zip,second]),"RETAINED_ACQUISITION_CONFLICT_HOLD")
  self.assertEqual(r["retained_conflicts"],1)
 def test_25_missing_second_zip(self):
  self.check(self.registry.record(self.pair(),self.source,[self.zip],expected_tip=ZERO),
    "TWO_ACQUISITION_ZIP_COPIES_REQUIRED_HOLD")
 def test_26_corrupt_zip(self):
  self.check(self.append(self.pair(),[self.zip,b"not zip"]),"INVALID_BOUNDED_ZIP_BYTES_HOLD")
 def test_27_corrupt_source(self):
  self.check(self.append(source=b"bad\n"),"INVALID_519_SIGNED_SOURCE_HISTORY_HOLD")
 def test_28_truncated_source(self):
  self.check(self.append(source=self.source[:-1]),"INVALID_519_SIGNED_SOURCE_HISTORY_HOLD")
 def test_29_truncated_local_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_ACQUISITION_JOURNAL_HOLD")
 def test_30_malformed_local_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_ACQUISITION_JOURNAL_HOLD")
 def test_31_digest_tamper(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"bad")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"ACQUISITION_DIGEST_FORK_HOLD")
 def test_32_never_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.registry.record(self.pair(),self.source,[self.zip]*2,expected_tip=ZERO),
    "CORRUPTED_ACQUISITION_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_33_missing_directory(self):
  reg=AcquisitionLedger(self.path.parent/"missing"/"journal",self.f.f.respondents,
    source_original_sha256=self.registry.original,frozen_sha256=self.registry.frozen)
  self.check(reg.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_34_deterministic_reopen(self):
  self.append();self.assertEqual(self.open().inspect(),self.registry.inspect())
if __name__=="__main__":unittest.main()
