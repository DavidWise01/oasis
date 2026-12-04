import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"517"))
import test_nomirror as upstream
from responses import Respondent,Response,ResponseLedger,inspect_source,canonical,ZERO
def h(s):return hashlib.sha256(s.encode()).hexdigest()
class ResponseTests(unittest.TestCase):
 def setUp(self):
  f=upstream.NoMirrorTests("test_01_empty")
  f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append()
  self.source=f.path.read_bytes()
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  self.path=Path(t.name)/"response-journal.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.respondents=[]
  for i,key in enumerate(self.keys):
   r=Respondent("claimed-external-custodian-"+str(i),"keeper-"+str(i)+".example",
      key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.respondents.append(dataclasses.replace(r,enrollment_sha256=r.pin()))
  self.reg=self.open()
 def open(self):
  return ResponseLedger(self.path,self.respondents,self.f.f.ops,
    original_sha256=self.f.ledger.original,frozen_sha256=self.f.ledger.frozen)
 def response(self,i=0,epoch=1,source=None,previous=None,**changes):
  if source is None:source=self.source
  if previous is None:previous=self.reg.inspect()["tip"]
  s=inspect_source(source,self.f.f.ops,self.reg.original,self.reg.frozen)
  r=Response(self.respondents[i].identity,"https://claimed-"+str(i)+".example/receipt",
    epoch,"nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
    previous,s[0],s[1],s[2],s[3],s[4],s[5],
    self.reg.original,self.reg.frozen,b"")
  r=dataclasses.replace(r,**changes)
  return dataclasses.replace(r,signature=self.keys[i].sign(canonical(r.payload())))
 def pair(self,epoch=1,copies=None,previous=None):
  if copies is None:copies=[self.source,self.source]
  return [self.response(i,epoch,copies[i],previous) for i in range(2)]
 def record(self,claims=None,copies=None,epoch=1):
  if copies is None:copies=[self.source,self.source]
  if claims is None:claims=self.pair(epoch,copies)
  return self.reg.submit(claims,copies,expected_tip=self.reg.inspect()["tip"])
 def check(self,r,expected):
  self.assertEqual(r["classification"],expected)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["real_external_responses"],0)
  self.assertFalse(r["independent_custodian_verified"])
  self.assertFalse(r["offhost_tip_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def grow(self):
  self.f.append(epoch=2)
  self.source=self.f.path.read_bytes()
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_RESPONSE_REPLAY_HOLD")
 def test_02_matching_two_signatures_still_mirror(self):
  r=self.check(self.record(),"SIGNED_MIRROR_RESPONSE_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["retained_mirror_challenges"],1)
 def test_03_restart_matches_tip(self):
  r=self.record()
  self.check(self.open().inspect(expected_tip=r["tip"]),"LOCAL_RESPONSE_REPLAY_HOLD")
 def test_04_second_fresh_challenge(self):
  self.record()
  r=self.check(self.record(epoch=2),"SIGNED_MIRROR_RESPONSE_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["challenge_highwater"],2)
 def test_05_repeated_epoch_rejected(self):
  self.record();self.check(self.record(),"ALIASED_OR_REPLAYED_RESPONSE_HOLD")
 def test_06_lower_epoch_rejected(self):
  self.record(epoch=2);self.check(self.record(epoch=1),"ALIASED_OR_REPLAYED_RESPONSE_HOLD")
 def test_07_reused_nonce_new_epoch(self):
  self.record()
  c=self.pair(2);c[0]=self.response(0,2,nonce=self.response(0,1).nonce)
  self.check(self.record(c),"ALIASED_OR_REPLAYED_RESPONSE_HOLD")
 def test_08_replay_after_restart(self):
  self.record();self.reg=self.open()
  self.check(self.record(),"ALIASED_OR_REPLAYED_RESPONSE_HOLD")
 def test_09_same_identity(self):
  self.check(self.record([self.response(),self.response()]),"TWO_RESPONDENT_IDENTITIES_REQUIRED_HOLD")
 def test_10_same_endpoint_label(self):
  c=self.pair();c[1]=self.response(1,endpoint_claim=c[0].endpoint_claim)
  self.check(self.record(c),"ALIASED_OR_REPLAYED_RESPONSE_HOLD")
 def test_11_forged_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"fake")
  self.check(self.record(c),"TWO_SIGNED_RESPONSES_REQUIRED_HOLD")
 def test_12_archive_substitution(self):
  c=self.pair();c[0]=self.response(0,original_sha256=h("fake"))
  self.check(self.record(c),"TWO_SIGNED_RESPONSES_REQUIRED_HOLD")
 def test_13_frozen_head_substitution(self):
  c=self.pair();c[0]=self.response(0,frozen_sha256=h("fake"))
  self.check(self.record(c),"TWO_SIGNED_RESPONSES_REQUIRED_HOLD")
 def test_14_signed_prior_tip_substitution(self):
  c=self.pair();c[0]=self.response(0,previous_challenge_tip=h("other"))
  self.check(self.record(c),"SIGNED_PRIOR_RESPONSE_TIP_FORK_HOLD")
 def test_15_missing_caller_tip(self):
  self.check(self.reg.submit(self.pair(),[self.source]*2,expected_tip=None),
    "EXPECTED_RESPONSE_TIP_REQUIRED_HOLD")
 def test_16_stale_caller_tip(self):
  self.record()
  self.check(self.reg.submit(self.pair(2),[self.source]*2,expected_tip=ZERO),
    "EXPECTED_RESPONSE_TIP_FORK_HOLD")
 def test_17_forged_source_digest(self):
  c=self.pair();c[0]=self.response(0,source_sha256=h("wrong"))
  self.check(self.record(c),"SIGNED_RESPONSE_BYTE_OR_ANCESTRY_FORK_HOLD")
 def test_18_forged_source_size(self):
  c=self.pair();c[0]=self.response(0,source_length=1)
  self.check(self.record(c),"SIGNED_RESPONSE_BYTE_OR_ANCESTRY_FORK_HOLD")
 def test_19_forged_source_count(self):
  c=self.pair();c[0]=self.response(0,source_count=3)
  self.check(self.record(c),"SIGNED_RESPONSE_BYTE_OR_ANCESTRY_FORK_HOLD")
 def test_20_forged_source_head(self):
  c=self.pair();c[0]=self.response(0,source_tip=h("wrong"))
  self.check(self.record(c),"SIGNED_RESPONSE_BYTE_OR_ANCESTRY_FORK_HOLD")
 def test_21_forged_mirror_count(self):
  c=self.pair();c[0]=self.response(0,source_mirrors=2)
  self.check(self.record(c),"SIGNED_RESPONSE_BYTE_OR_ANCESTRY_FORK_HOLD")
 def test_22_growing_exact_source(self):
  self.record();self.grow()
  self.check(self.record(epoch=2),"SIGNED_MIRROR_RESPONSE_CUSTODY_UNPROVEN_HOLD")
 def test_23_competing_valid_snapshots(self):
  old=self.source;self.grow()
  r=self.check(self.record(copies=[old,self.source]),"RETAINED_RESPONSE_DISPUTE_HOLD")
  self.assertEqual(r["retained_disputes"],1)
 def test_24_dispute_survives_restart(self):
  old=self.source;self.grow()
  self.record(copies=[old,self.source])
  self.check(self.open().inspect(),"RETAINED_RESPONSE_DISPUTE_HOLD")
 def test_25_dispute_survives_matching_followup(self):
  old=self.source;self.grow()
  self.record(copies=[old,self.source]);self.record(epoch=2)
  self.check(self.open().inspect(),"RETAINED_RESPONSE_DISPUTE_HOLD")
 def test_26_source_population_rollback(self):
  old=self.source;self.grow();self.record()
  copies=[old,old]
  self.check(self.record(self.pair(2,copies),copies),"SIGNED_SOURCE_ROLLBACK_HOLD")
 def test_27_source_prefix_substitution(self):
  self.record();self.f.path.write_bytes(b"")
  self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.record(epoch=2),"SIGNED_SOURCE_PREFIX_FORK_HOLD")
 def test_28_missing_source(self):
  self.check(self.reg.submit(self.pair(),[self.source],expected_tip=ZERO),
   "TWO_EXACT_SOURCE_COPIES_REQUIRED_HOLD")
 def test_29_corrupt_source(self):
  self.check(self.record(self.pair(),[self.source,b"bad\n"]),
   "INVALID_PREDECESSOR_SIGNATURE_ANCESTRY_HOLD")
 def test_30_truncated_source(self):
  self.check(self.record(self.pair(),[self.source,self.source[:-1]]),
   "INVALID_PREDECESSOR_SIGNATURE_ANCESTRY_HOLD")
 def test_31_truncated_local_journal(self):
  self.record();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_RESPONSE_JOURNAL_HOLD")
 def test_32_corrupt_local_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_RESPONSE_JOURNAL_HOLD")
 def test_33_digest_tamper(self):
  self.record();row=json.loads(self.path.read_text());row["digest"]=h("tamper")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"RESPONSE_DIGEST_FORK_HOLD")
 def test_34_no_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.reg.submit(self.pair(),[self.source]*2,expected_tip=ZERO),
    "CORRUPTED_RESPONSE_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_35_unavailable_directory(self):
  other=ResponseLedger(self.path.parent/"missing"/"journal",self.respondents,self.f.f.ops,
   original_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(other.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_36_cloned_respondent_key(self):
  r=dataclasses.replace(self.respondents[1],public_key=self.respondents[0].public_key,enrollment_sha256="")
  r=dataclasses.replace(r,enrollment_sha256=r.pin())
  with self.assertRaises(ValueError):
   ResponseLedger(self.path,[self.respondents[0],r],self.f.f.ops,
     original_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_37_deterministic_replay(self):
  self.record();self.assertEqual(self.open().inspect(),self.reg.inspect())
if __name__=="__main__":unittest.main()
