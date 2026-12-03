import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"513"))
import test_offhost as prior
from manifest import Manifest,ManifestRegistry,canonical,digest,ZERO
def h(x):return hashlib.sha256(x.encode()).hexdigest()
class ManifestTests(unittest.TestCase):
 def setUp(self):
  f=prior.OffhostTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.submit()
  self.source=f.path.read_bytes()
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/"manifest.jsonl"
  self.registry=self.open()
 def open(self):
  return ManifestRegistry(self.path,self.f.keep,
    original_sha256=self.f.r.original,frozen_sha256=self.f.r.frozen)
 def claim(self,i=0,n=1,source=None,**changes):
  if source is None:source=self.source
  from offhost import scan
  count,tip,forks,*_=scan(source,self.f.keep,self.f.r.original,self.f.r.frozen)
  k=self.f.keep[i]
  c=Manifest(k.identity,k.domain,n,"challenge-"+str(i)+"-"+str(n)+"-abcdefghijklmnopqrst",
   hashlib.sha256(source).hexdigest(),len(source),count,tip,forks,
   self.registry.original,self.registry.frozen,h("anchor-mirror-claim"),b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.f.f.keys[i].sign(canonical(c.payload())))
 def pair(self,n=1,copies=None):
  if copies is None:copies=[self.source,self.source]
  return [self.claim(i,n,copies[i]) for i in range(2)]
 def add(self,claims=None,copies=None,n=1):
  if copies is None:copies=[self.source,self.source]
  if claims is None:claims=self.pair(n,copies)
  return self.registry.record(claims,copies,expected_head=self.registry.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["external_independent_receipts"],0)
  self.assertFalse(r["independent_custody_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def grow(self):
  self.f.submit(epoch=2);self.source=self.f.path.read_bytes()
 def test_01_empty(self):self.check(self.registry.inspect(),"LOCAL_MANIFEST_REPLAY_HOLD")
 def test_02_matching_manifest(self):
  x=self.check(self.add(),"SYNTHETIC_MANIFEST_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(x["records"],1)
 def test_03_reopen(self):
  x=self.add()
  self.check(self.open().inspect(expected_head=x["head"]),"LOCAL_MANIFEST_REPLAY_HOLD")
 def test_04_highwater_increases(self):
  self.add();r=self.check(self.add(n=2),"SYNTHETIC_MANIFEST_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["nonce_highwater"],2)
 def test_05_duplicate_round(self):
  self.add();self.check(self.add(),"CONSUMED_NONCE_OR_HIGHWATER_HOLD")
 def test_06_lower_round_refused(self):
  self.add(n=2);self.check(self.add(n=1),"CONSUMED_NONCE_OR_HIGHWATER_HOLD")
 def test_07_replay_nonce_in_new_round(self):
  self.add()
  c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim().nonce)
  self.check(self.add(c),"CONSUMED_NONCE_OR_HIGHWATER_HOLD")
 def test_08_cross_session_highwater(self):
  self.add()
  self.registry=self.open()
  self.check(self.add(),"CONSUMED_NONCE_OR_HIGHWATER_HOLD")
 def test_09_duplicate_keeper_identity(self):
  self.check(self.add([self.claim(),self.claim()]),"TWO_KEEPER_IDENTITIES_REQUIRED_HOLD")
 def test_10_signature_forgery(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"invalid")
  self.check(self.add(c),"TWO_SIGNED_MANIFESTS_REQUIRED_HOLD")
 def test_11_archive_substitution(self):
  c=self.pair();c[0]=self.claim(original_sha256=h("wrong"))
  self.check(self.add(c),"TWO_SIGNED_MANIFESTS_REQUIRED_HOLD")
 def test_12_frozen_substitution(self):
  c=self.pair();c[0]=self.claim(frozen_sha256=h("wrong"))
  self.check(self.add(c),"TWO_SIGNED_MANIFESTS_REQUIRED_HOLD")
 def test_13_wrong_source_sha(self):
  c=self.pair();c[0]=self.claim(source_sha256=h("wrong"))
  self.check(self.add(c),"SIGNED_MANIFEST_SOURCE_MISMATCH_HOLD")
 def test_14_wrong_source_length(self):
  c=self.pair();c[0]=self.claim(source_length=1)
  self.check(self.add(c),"SIGNED_MANIFEST_SOURCE_MISMATCH_HOLD")
 def test_15_wrong_source_count(self):
  c=self.pair();c[0]=self.claim(source_count=3)
  self.check(self.add(c),"SIGNED_MANIFEST_SOURCE_MISMATCH_HOLD")
 def test_16_wrong_source_tip(self):
  c=self.pair();c[0]=self.claim(source_tip=h("wrong"))
  self.check(self.add(c),"SIGNED_MANIFEST_SOURCE_MISMATCH_HOLD")
 def test_17_conflicting_anchors_quarantined(self):
  c=self.pair();c[0]=self.claim(external_anchor_claim=h("conflict"))
  r=self.check(self.add(c),"RETAINED_CUSTODY_DISPUTE_HOLD")
  self.assertEqual(r["retained_forks"],1)
 def test_18_dispute_persists_after_restart(self):
  c=self.pair();c[0]=self.claim(external_anchor_claim=h("conflict"))
  self.add(c);self.check(self.open().inspect(),"RETAINED_CUSTODY_DISPUTE_HOLD")
 def test_19_dispute_remains_after_parity(self):
  c=self.pair();c[0]=self.claim(external_anchor_claim=h("conflict"))
  self.add(c);self.add(n=2)
  self.check(self.open().inspect(),"RETAINED_CUSTODY_DISPUTE_HOLD")
 def test_20_two_signed_diverging_histories(self):
  old=self.source;self.grow()
  copies=[old,self.source]
  x=self.check(self.add(copies=copies),"RETAINED_CUSTODY_DISPUTE_HOLD")
  self.assertEqual(x["retained_forks"],1)
 def test_21_new_history_after_prior_parity(self):
  self.add();self.grow()
  self.check(self.add(n=2),"SYNTHETIC_MANIFEST_PARITY_CUSTODY_UNPROVEN_HOLD")
 def test_22_old_history_rollback(self):
  old=self.source;self.grow();self.add()
  self.check(self.add(claims=self.pair(2,[old,old]),copies=[old,old]),"MANIFEST_SOURCE_ROLLBACK_HOLD")
 def test_23_historical_prefix_fork(self):
  self.add();self.f.path.write_bytes(b"")
  self.f.submit(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.add(n=2),"MANIFEST_HISTORICAL_PREFIX_FORK_HOLD")
 def test_24_missing_copy(self):
  self.check(self.registry.record(self.pair(),[self.source],expected_head=ZERO),
   "TWO_EXACT_MANIFEST_READBACKS_REQUIRED_HOLD")
 def test_25_corrupt_source(self):
  self.check(self.add(self.pair(),[self.source,b"bad\n"]),"INVALID_SIGNED_OFFHOST_HISTORY_HOLD")
 def test_26_truncated_source(self):
  self.check(self.add(self.pair(),[self.source,self.source[:-1]]),"INVALID_SIGNED_OFFHOST_HISTORY_HOLD")
 def test_27_missing_expected_head(self):
  self.check(self.registry.record(self.pair(),[self.source]*2,expected_head=None),
   "EXPECTED_MANIFEST_ANCHOR_REQUIRED_HOLD")
 def test_28_stale_expected_head(self):
  self.add()
  self.check(self.registry.record(self.pair(2),[self.source]*2,expected_head=ZERO),
   "EXPECTED_MANIFEST_HEAD_FORK_HOLD")
 def test_29_truncated_local_history(self):
  self.add();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_MANIFEST_JOURNAL_HOLD")
 def test_30_corrupt_local_history(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_MANIFEST_JOURNAL_HOLD")
 def test_31_historical_digest_tamper(self):
  self.add();r=json.loads(self.path.read_text());r["digest"]=h("tamper")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"MANIFEST_DIGEST_FORK_HOLD")
 def test_32_no_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.registry.record(self.pair(),[self.source]*2,expected_head=ZERO),
   "CORRUPTED_MANIFEST_JOURNAL_HOLD")
  self.assertEqual(before,self.path.read_bytes())
 def test_33_missing_directory(self):
  other=ManifestRegistry(self.path.parent/"missing"/"manifest",self.f.keep,
    original_sha256=self.registry.original,frozen_sha256=self.registry.frozen)
  self.check(other.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_34_duplicate_keeper_enrollment(self):
  k=dataclasses.replace(self.f.keep[1],public_key=self.f.keep[0].public_key,enrollment_sha256="")
  k=dataclasses.replace(k,enrollment_sha256=k.enrollment())
  with self.assertRaises(ValueError):
   ManifestRegistry(self.path,[self.f.keep[0],k],
    original_sha256=self.registry.original,frozen_sha256=self.registry.frozen)
 def test_35_deterministic_replay(self):
  self.add();self.assertEqual(self.open().inspect(),self.registry.inspect())
if __name__=="__main__":unittest.main()
