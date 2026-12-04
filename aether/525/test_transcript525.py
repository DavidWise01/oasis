import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"524"))
import test_manifest524 as previous
from transcript525 import Transcript,TranscriptLedger,source_state,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,copies,head,q):
 q.put(reg.record(claims,copies,expected_head=head)["classification"])
class Transcript525Tests(unittest.TestCase):
 def setUp(self):
  f=previous.Manifest524Tests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"transcript.jsonl"
  self.reg=self.open()
 def open(self):
  return TranscriptLedger(self.path,self.f.operators,collector_pin=self.f.reg.collector_pin,
    original_zip_sha256=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def claim(self,i=0,epoch=1,source=None,**change):
  if source is None:source=self.source
  sha,size,count,head,disputes=source_state(source,self.f.operators,
     self.reg.collector_pin,self.reg.original,self.reg.frozen)
  t=Transcript(self.f.operators[i].identity,"https://claimed-"+str(i)+".example/readback",
    "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
    self.reg.inspect()["head"],self.reg.enrollment_pin,h(b"synthetic request"),
    sha,size,count,head,disputes,h(b"not an external anchor"),
    self.reg.original,self.reg.frozen,b"")
  t=dataclasses.replace(t,**change)
  return dataclasses.replace(t,signature=self.f.keys[i].sign(canonical(t.payload())))
 def pair(self,epoch=1,copies=None):
  if copies is None:copies=[self.source,self.source]
  return [self.claim(i,epoch,copies[i]) for i in range(2)]
 def append(self,claims=None,copies=None,epoch=1):
  if copies is None:copies=[self.source,self.source]
  if claims is None:claims=self.pair(epoch,copies)
  return self.reg.record(claims,copies,expected_head=self.reg.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["external_network_readbacks"],0)
  self.assertFalse(r["external_operator_independence_verified"])
  self.assertFalse(r["independent_highwater_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_TRANSCRIPT_REPLAY_HOLD")
 def test_02_locally_signed_mirror(self):
  self.assertEqual(self.check(self.append(),"LOCAL_REMOTE_TRANSCRIPT_MIRROR_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart(self):
  r=self.append()
  self.check(self.open().inspect(expected_head=r["head"]),"LOCAL_TRANSCRIPT_REPLAY_HOLD")
 def test_04_second_epoch(self):
  self.append()
  self.assertEqual(self.check(self.append(epoch=2),"LOCAL_REMOTE_TRANSCRIPT_MIRROR_CUSTODY_UNPROVEN_HOLD")["consumed_challenges"],2)
 def test_05_repeated_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_HANDSHAKE_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_HANDSHAKE_HOLD")
 def test_07_repeated_nonce(self):
  self.append();c=self.pair(2)
  c[0]=self.claim(0,2,handshake_nonce=self.claim(0).handshake_nonce)
  self.check(self.append(c),"REPLAYED_OR_ALIASED_HANDSHAKE_HOLD")
 def test_08_repeated_after_restart(self):
  self.append();self.reg=self.open()
  self.check(self.append(),"REPLAYED_OR_ALIASED_HANDSHAKE_HOLD")
 def test_09_same_operator_identity(self):
  self.check(self.append([self.claim(),self.claim()]),"TWO_OPERATOR_IDENTITIES_REQUIRED_HOLD")
 def test_10_same_uri_alias(self):
  c=self.pair();c[1]=self.claim(1,claimed_source_uri=c[0].claimed_source_uri)
  self.check(self.append(c),"REPLAYED_OR_ALIASED_HANDSHAKE_HOLD")
 def test_11_bad_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"bad")
  self.check(self.append(c),"TWO_SIGNED_TRANSCRIPTS_REQUIRED_HOLD")
 def test_12_fake_enrollment(self):
  c=self.pair();c[0]=self.claim(0,operator_enrollment_pin=h(b"bad"))
  self.check(self.append(c),"TWO_SIGNED_TRANSCRIPTS_REQUIRED_HOLD")
 def test_13_fake_original_pin(self):
  c=self.pair();c[0]=self.claim(0,historical_zip_claim=h(b"bad"))
  self.check(self.append(c),"TWO_SIGNED_TRANSCRIPTS_REQUIRED_HOLD")
 def test_14_fake_frozen_pin(self):
  c=self.pair();c[0]=self.claim(0,frozen_sha256=h(b"bad"))
  self.check(self.append(c),"TWO_SIGNED_TRANSCRIPTS_REQUIRED_HOLD")
 def test_15_forged_parent(self):
  c=self.pair();c[0]=self.claim(0,previous_head=h(b"bad"))
  self.check(self.append(c),"SIGNED_HANDSHAKE_PARENT_FORK_HOLD")
 def test_16_missing_expected_head(self):
  self.check(self.reg.record(self.pair(),[self.source]*2,expected_head=None),
    "EXPECTED_TRANSCRIPT_HEAD_REQUIRED_HOLD")
 def test_17_stale_expected_head(self):
  self.append()
  self.check(self.reg.record(self.pair(2),[self.source]*2,expected_head=ZERO),
    "EXPECTED_TRANSCRIPT_HEAD_FORK_HOLD")
 def test_18_false_source_hash(self):
  c=self.pair();c[0]=self.claim(0,source_sha256=h(b"bad"))
  self.check(self.append(c),"SIGNED_TRANSCRIPT_SOURCE_MISMATCH_HOLD")
 def test_19_false_source_length(self):
  c=self.pair();c[0]=self.claim(0,source_length=1)
  self.check(self.append(c),"SIGNED_TRANSCRIPT_SOURCE_MISMATCH_HOLD")
 def test_20_false_source_count(self):
  c=self.pair();c[0]=self.claim(0,source_count=3)
  self.check(self.append(c),"SIGNED_TRANSCRIPT_SOURCE_MISMATCH_HOLD")
 def test_21_false_source_tip(self):
  c=self.pair();c[0]=self.claim(0,source_head=h(b"bad"))
  self.check(self.append(c),"SIGNED_TRANSCRIPT_SOURCE_MISMATCH_HOLD")
 def test_22_false_dispute_count(self):
  c=self.pair();c[0]=self.claim(0,source_disputes=7)
  self.check(self.append(c),"SIGNED_TRANSCRIPT_SOURCE_MISMATCH_HOLD")
 def test_23_disputed_claimed_highwater(self):
  c=self.pair();c[0]=self.claim(0,signed_remote_highwater_claim=h(b"opposed"))
  self.assertEqual(self.check(self.append(c),"RETAINED_TRANSCRIPT_DISPUTE_HOLD")["retained_disputes"],1)
 def test_24_dispute_survives_restart(self):
  c=self.pair();c[0]=self.claim(0,signed_remote_highwater_claim=h(b"opposed"))
  self.append(c);self.check(self.open().inspect(),"RETAINED_TRANSCRIPT_DISPUTE_HOLD")
 def test_25_dispute_survives_later_mirror(self):
  c=self.pair();c[0]=self.claim(0,signed_remote_highwater_claim=h(b"opposed"))
  self.append(c);self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_TRANSCRIPT_DISPUTE_HOLD")
 def test_26_request_claim_disagreement(self):
  c=self.pair();c[0]=self.claim(0,request_sha256=h(b"opposed"))
  self.check(self.append(c),"RETAINED_TRANSCRIPT_DISPUTE_HOLD")
 def test_27_source_growth(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"LOCAL_REMOTE_TRANSCRIPT_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_28_source_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append()
  self.check(self.append(self.pair(2,[old,old]),[old,old]),"TRANSCRIPT_SOURCE_ROLLBACK_HOLD")
 def test_29_missing_copies(self):
  self.check(self.reg.record(self.pair(),[self.source],expected_head=ZERO),
    "TWO_EXACT_SOURCE_READBACK_COPIES_REQUIRED_HOLD")
 def test_30_corrupt_source(self):
  self.check(self.append(self.pair(),[self.source,b"bad\n"]),"INVALID_SIGNED_524_HISTORY_HOLD")
 def test_31_truncated_source(self):
  self.check(self.append(self.pair(),[self.source,self.source[:-1]]),"INVALID_SIGNED_524_HISTORY_HOLD")
 def test_32_torn_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_TRANSCRIPT_JOURNAL_HOLD")
 def test_33_corrupt_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_TRANSCRIPT_JOURNAL_HOLD")
 def test_34_digest_tampering(self):
  self.append();row=json.loads(self.path.read_text());row["digest"]=h(b"changed")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"TRANSCRIPT_DIGEST_FORK_HOLD")
 def test_35_no_repair(self):
  self.path.write_bytes(b"bad\n");raw=self.path.read_bytes()
  self.check(self.reg.record(self.pair(),[self.source]*2,expected_head=ZERO),
    "CORRUPTED_TRANSCRIPT_JOURNAL_HOLD")
  self.assertEqual(raw,self.path.read_bytes())
 def test_36_missing_directory(self):
  r=TranscriptLedger(self.path.parent/"missing"/"journal",self.f.operators,
   collector_pin=self.reg.collector_pin,original_zip_sha256=self.reg.original,
   frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_37_determinism(self):
  self.append();self.assertEqual(self.reg.inspect(),self.open().inspect())
 def test_38_concurrent_process_single_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  claims=self.pair();copies=[self.source]*2;head=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,claims,copies,head,q))
  b=ctx.Process(target=race,args=(self.reg,claims,copies,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
    {"LOCAL_REMOTE_TRANSCRIPT_MIRROR_CUSTODY_UNPROVEN_HOLD","EXPECTED_TRANSCRIPT_HEAD_FORK_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
