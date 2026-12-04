import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"525"))
import test_transcript525 as predecessor
from exchange526 import Exchange,ExchangeLedger,source_state,frame_state,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,sources,requests,responses,anchors,head,q):
 q.put(reg.consume(claims,sources,requests,responses,anchors,expected_head=head)["classification"])
class Exchange526Tests(unittest.TestCase):
 def setUp(self):
  f=predecessor.Transcript525Tests("test_01_empty")
  f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.request=b"GET /fake-source HTTP/1.1\r\nHost: simulated.example\r\n\r\n"
  self.response=b"HTTP/1.1 200 OK\r\nContent-Length: 8\r\n\r\nSIMULATE"
  self.anchor=b"synthetic historical highwater, not remotely read"
  temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
  self.path=Path(temporary.name)/"exchanges.jsonl"
  self.registry=self.open()
 def open(self):
  return ExchangeLedger(self.path,self.f.f.operators,
    operator_enrollment_pin=self.f.reg.enrollment_pin,
    original_zip_claim=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def proof(self,i=0,epoch=1,source=None,request=None,response=None,anchor=None,**changes):
  if source is None:source=self.source
  if request is None:request=self.request
  if response is None:response=self.response
  if anchor is None:anchor=self.anchor
  state=source_state(source,self.registry.ops,self.registry.pin,self.registry.original,self.registry.frozen)
  q=frame_state(request,131072);r=frame_state(response,131072);a=frame_state(anchor,16384)
  e=Exchange(self.registry.ops[i].identity,
    "https://simulated-"+str(i)+".example/readback",
    "challenge-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
    self.registry.inspect()["head"],self.registry.pin,
    *state,*q,*r,*a,self.registry.original,self.registry.frozen,b"")
  e=dataclasses.replace(e,**changes)
  return dataclasses.replace(e,signature=self.f.f.keys[i].sign(canonical(e.payload())))
 def copies(self,sources=None,requests=None,responses=None,anchors=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.request,self.request] if requests is None else requests,
   [self.response,self.response] if responses is None else responses,
   [self.anchor,self.anchor] if anchors is None else anchors)
 def pair(self,epoch=1,sources=None,requests=None,responses=None,anchors=None):
  inputs=self.copies(sources,requests,responses,anchors)
  return [self.proof(i,epoch,*[a[i] for a in inputs]) for i in range(2)]
 def append(self,claims=None,sources=None,requests=None,responses=None,anchors=None,epoch=1):
  inputs=self.copies(sources,requests,responses,anchors)
  if claims is None:claims=self.pair(epoch,*inputs)
  return self.registry.consume(claims,*inputs,expected_head=self.registry.inspect()["head"])
 def check(self,r,expected):
  self.assertEqual(r["classification"],expected)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["real_remote_http_exchanges"],0)
  self.assertFalse(r["remote_tls_peer_authenticated"])
  self.assertFalse(r["independent_external_anchor_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.registry.inspect(),"LOCAL_EXCHANGE_REPLAY_HOLD")
 def test_02_matching_frames_are_local_mirror(self):
  self.assertEqual(self.check(self.append(),"SIGNED_LOCAL_HTTP_MIRROR_CUSTODY_UNPROVEN_HOLD")["records"],1)
 def test_03_restart(self):
  r=self.append();self.check(self.open().inspect(expected_head=r["head"]),"LOCAL_EXCHANGE_REPLAY_HOLD")
 def test_04_new_epoch(self):
  self.append()
  self.assertEqual(self.check(self.append(epoch=2),"SIGNED_LOCAL_HTTP_MIRROR_CUSTODY_UNPROVEN_HOLD")["consumed_challenges"],2)
 def test_05_repeated_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_EXCHANGE_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_EXCHANGE_HOLD")
 def test_07_repeated_nonce(self):
  self.append();c=self.pair(2)
  c[0]=self.proof(0,2,challenge_nonce=self.proof().challenge_nonce)
  self.check(self.append(claims=c),"REPLAYED_OR_ALIASED_EXCHANGE_HOLD")
 def test_08_replay_after_restart(self):
  self.append();self.registry=self.open()
  self.check(self.append(),"REPLAYED_OR_ALIASED_EXCHANGE_HOLD")
 def test_09_duplicate_operator(self):
  self.check(self.append(claims=[self.proof(),self.proof()]),"TWO_EXCHANGE_OPERATORS_REQUIRED_HOLD")
 def test_10_duplicate_uri(self):
  c=self.pair();c[1]=self.proof(1,endpoint_claim=c[0].endpoint_claim)
  self.check(self.append(claims=c),"REPLAYED_OR_ALIASED_EXCHANGE_HOLD")
 def test_11_forged_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"forged")
  self.check(self.append(claims=c),"TWO_SIGNED_EXCHANGES_REQUIRED_HOLD")
 def test_12_wrong_enrollment(self):
  c=self.pair();c[0]=self.proof(0,operator_enrollment_pin=h(b"wrong"))
  self.check(self.append(claims=c),"TWO_SIGNED_EXCHANGES_REQUIRED_HOLD")
 def test_13_wrong_original_pin(self):
  c=self.pair();c[0]=self.proof(0,original_zip_claim=h(b"wrong"))
  self.check(self.append(claims=c),"TWO_SIGNED_EXCHANGES_REQUIRED_HOLD")
 def test_14_wrong_frozen_pin(self):
  c=self.pair();c[0]=self.proof(0,frozen_sha256=h(b"wrong"))
  self.check(self.append(claims=c),"TWO_SIGNED_EXCHANGES_REQUIRED_HOLD")
 def test_15_signed_wrong_parent(self):
  c=self.pair();c[0]=self.proof(0,previous_head=h(b"wrong"))
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_PARENT_FORK_HOLD")
 def test_16_missing_tip(self):
  inp=self.copies()
  self.check(self.registry.consume(self.pair(),*inp,expected_head=None),
   "EXPECTED_EXCHANGE_HEAD_REQUIRED_HOLD")
 def test_17_stale_tip(self):
  self.append();inp=self.copies()
  self.check(self.registry.consume(self.pair(2),*inp,expected_head=ZERO),
   "EXPECTED_EXCHANGE_HEAD_FORK_HOLD")
 def test_18_wrong_source_sha(self):
  c=self.pair();c[0]=self.proof(0,source_sha256=h(b"wrong"))
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_19_wrong_source_count(self):
  c=self.pair();c[0]=self.proof(0,source_count=3)
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_20_wrong_source_tip(self):
  c=self.pair();c[0]=self.proof(0,source_tip=h(b"wrong"))
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_21_wrong_dispute_count(self):
  c=self.pair();c[0]=self.proof(0,source_disputes=10)
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_22_wrong_request_sha(self):
  c=self.pair();c[0]=self.proof(0,request_sha256=h(b"wrong"))
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_23_wrong_request_length(self):
  c=self.pair();c[0]=self.proof(0,request_length=1)
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_24_wrong_response_sha(self):
  c=self.pair();c[0]=self.proof(0,response_sha256=h(b"wrong"))
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_25_wrong_response_length(self):
  c=self.pair();c[0]=self.proof(0,response_length=1)
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_26_wrong_anchor_sha(self):
  c=self.pair();c[0]=self.proof(0,highwater_sha256=h(b"wrong"))
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_27_wrong_anchor_length(self):
  c=self.pair();c[0]=self.proof(0,highwater_length=1)
  self.check(self.append(claims=c),"SIGNED_EXCHANGE_BYTE_MISMATCH_HOLD")
 def test_28_distinct_signed_response_bytes(self):
  copies=[self.response,b"HTTP/1.1 404 Not Found\r\n\r\n"]
  r=self.check(self.append(responses=copies),"RETAINED_EXCHANGE_DISPUTE_HOLD")
  self.assertEqual(r["retained_disputes"],1)
 def test_29_dispute_survives_restart(self):
  self.append(responses=[self.response,b"HTTP/1.1 404 Not Found\r\n\r\n"])
  self.check(self.open().inspect(),"RETAINED_EXCHANGE_DISPUTE_HOLD")
 def test_30_dispute_survives_new_mirror(self):
  self.append(responses=[self.response,b"HTTP/1.1 404 Not Found\r\n\r\n"])
  self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_EXCHANGE_DISPUTE_HOLD")
 def test_31_disputed_anchor_bytes(self):
  r=self.check(self.append(anchors=[self.anchor,b"another claimed highwater"]),
   "RETAINED_EXCHANGE_DISPUTE_HOLD")
  self.assertEqual(r["retained_disputes"],1)
 def test_32_disputed_request_bytes(self):
  self.check(self.append(requests=[self.request,b"POST /fixture HTTP/1.1\r\n\r\n"]),
    "RETAINED_EXCHANGE_DISPUTE_HOLD")
 def test_33_source_growth(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"SIGNED_LOCAL_HTTP_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_34_source_population_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append()
  self.check(self.append(claims=self.pair(2,sources=[old,old]),sources=[old,old]),
   "EXCHANGE_SOURCE_ROLLBACK_HOLD")
 def test_35_corrupt_predecessor(self):
  self.check(self.append(claims=self.pair(),sources=[self.source,b"bad\n"]),
   "INVALID_SIGNED_525_HISTORY_HOLD")
 def test_36_truncated_predecessor(self):
  self.check(self.append(claims=self.pair(),sources=[self.source,self.source[:-1]]),
   "INVALID_SIGNED_525_HISTORY_HOLD")
 def test_37_missing_source_or_frame(self):
  inp=self.copies()
  self.check(self.registry.consume(self.pair(),inp[0][:1],*inp[1:],expected_head=ZERO),
   "EXACT_TWO_SOURCES_AND_FRAMES_REQUIRED_HOLD")
 def test_38_torn_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_EXCHANGE_JOURNAL_HOLD")
 def test_39_corrupt_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_EXCHANGE_JOURNAL_HOLD")
 def test_40_digest_fork(self):
  self.append();row=json.loads(self.path.read_text());row["digest"]=h(b"wrong")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"EXCHANGE_DIGEST_FORK_HOLD")
 def test_41_no_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.registry.consume(self.pair(),*self.copies(),expected_head=ZERO),
   "CORRUPTED_EXCHANGE_JOURNAL_HOLD")
  self.assertEqual(before,self.path.read_bytes())
 def test_42_missing_storage(self):
  reg=ExchangeLedger(self.path.parent/"missing"/"journal",self.f.f.operators,
   operator_enrollment_pin=self.registry.pin,original_zip_claim=self.registry.original,
   frozen_sha256=self.registry.frozen)
  self.check(reg.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_43_deterministic_readback(self):
  self.append();self.assertEqual(self.open().inspect(),self.registry.inspect())
 def test_44_two_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  claims=self.pair();inp=self.copies();head=self.registry.inspect()["head"]
  a=ctx.Process(target=race,args=(self.registry,claims,*inp,head,q))
  b=ctx.Process(target=race,args=(self.registry,claims,*inp,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
    {"SIGNED_LOCAL_HTTP_MIRROR_CUSTODY_UNPROVEN_HOLD","EXPECTED_EXCHANGE_HEAD_FORK_HOLD"})
  self.assertEqual(self.registry.inspect()["records"],1)
if __name__=="__main__":unittest.main()
