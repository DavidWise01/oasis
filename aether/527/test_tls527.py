import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"526"))
import test_exchange526 as predecessor
from tls527 import TLSClaim,TLSLedger,state,frame,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,inputs,head,q):
 q.put(reg.record(claims,*inputs,expected_tip=head)["classification"])
class TLS527Tests(unittest.TestCase):
 def setUp(self):
  p=predecessor.Exchange526Tests("test_01_empty");p.setUp();self.addCleanup(p.doCleanups)
  self.p=p;p.append()
  self.source=p.path.read_bytes()
  self.handshake=b"SYNTHETIC_TLS_NOT_NETWORK\x00\x01"
  self.certificate=b"SYNTHETIC_CERTIFICATE_CLAIM"
  self.receipt=b"SYNTHETIC_OFFHOST_RETENTION_CLAIM"
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"tls.jsonl"
  self.reg=self.open()
 def open(self):
  return TLSLedger(self.path,self.p.f.f.operators,
   enrollment_pin=self.p.registry.pin,original_zip_claim=self.p.registry.original,
   frozen_sha256=self.p.registry.frozen)
 def inputs(self,sources=None,handshakes=None,certificates=None,receipts=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.handshake,self.handshake] if handshakes is None else handshakes,
   [self.certificate,self.certificate] if certificates is None else certificates,
   [self.receipt,self.receipt] if receipts is None else receipts)
 def claim(self,i=0,epoch=1,source=None,tls=None,certificate=None,receipt=None,**changes):
  if source is None:source=self.source
  if tls is None:tls=self.handshake
  if certificate is None:certificate=self.certificate
  if receipt is None:receipt=self.receipt
  s=state(source,self.reg.ops,self.reg.pin,self.reg.original,self.reg.frozen)
  t=frame(tls);c=frame(certificate);r=frame(receipt)
  x=TLSClaim(self.reg.ops[i].identity,"https://claimed-"+str(i)+".example/handshake",
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
   self.reg.inspect()["tip"],*s,*t,*c,*r,h(b"claimed-remote-archive-tip"),
   self.reg.original,self.reg.frozen,b"")
  x=dataclasses.replace(x,**changes)
  return dataclasses.replace(x,signature=self.p.f.f.keys[i].sign(canonical(x.payload())))
 def pair(self,epoch=1,inputs=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,*[a[i] for a in inputs]) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs)
  return self.reg.record(claims,*inputs,expected_tip=self.reg.inspect()["tip"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["real_tls_handshakes"],0)
  self.assertFalse(r["independent_certificate_verification"])
  self.assertFalse(r["offhost_archive_retention_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_TLS_REPLAY_HOLD")
 def test_02_synthetic_tls_mirror(self):
  self.assertEqual(self.check(self.append(),"LOCAL_TLS_MIRROR_NOT_EXTERNAL_CUSTODY_HOLD")["records"],1)
 def test_03_reopen(self):
  r=self.append();self.check(self.open().inspect(expected_tip=r["tip"]),"LOCAL_TLS_REPLAY_HOLD")
 def test_04_new_epoch(self):
  self.append()
  self.assertEqual(self.check(self.append(epoch=2),"LOCAL_TLS_MIRROR_NOT_EXTERNAL_CUSTODY_HOLD")["consumed_challenges"],2)
 def test_05_duplicate_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_TLS_CHALLENGE_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_TLS_CHALLENGE_HOLD")
 def test_07_reused_nonce(self):
  self.append();x=self.pair(2)
  x[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(x),"REPLAYED_OR_ALIASED_TLS_CHALLENGE_HOLD")
 def test_08_restart_nonce_replay(self):
  self.append();self.reg=self.open()
  self.check(self.append(),"REPLAYED_OR_ALIASED_TLS_CHALLENGE_HOLD")
 def test_09_same_operator(self):
  self.check(self.append([self.claim(),self.claim()]),"TWO_TLS_OPERATORS_REQUIRED_HOLD")
 def test_10_same_endpoint(self):
  x=self.pair();x[1]=self.claim(1,endpoint_claim=x[0].endpoint_claim)
  self.check(self.append(x),"REPLAYED_OR_ALIASED_TLS_CHALLENGE_HOLD")
 def test_11_bad_signature(self):
  x=self.pair();x[0]=dataclasses.replace(x[0],signature=b"forged")
  self.check(self.append(x),"TWO_SIGNED_TLS_CLAIMS_REQUIRED_HOLD")
 def test_12_wrong_original_pin(self):
  x=self.pair();x[0]=self.claim(0,original_zip_claim=h(b"wrong"))
  self.check(self.append(x),"TWO_SIGNED_TLS_CLAIMS_REQUIRED_HOLD")
 def test_13_wrong_frozen_pin(self):
  x=self.pair();x[0]=self.claim(0,frozen_sha256=h(b"wrong"))
  self.check(self.append(x),"TWO_SIGNED_TLS_CLAIMS_REQUIRED_HOLD")
 def test_14_wrong_parent_signature(self):
  x=self.pair();x[0]=self.claim(0,prior_tip=h(b"wrong"))
  self.check(self.append(x),"SIGNED_TLS_PARENT_FORK_HOLD")
 def test_15_missing_expected_tip(self):
  self.check(self.reg.record(self.pair(),*self.inputs(),expected_tip=None),
    "EXPECTED_TLS_TIP_REQUIRED_HOLD")
 def test_16_stale_expected_tip(self):
  self.append()
  self.check(self.reg.record(self.pair(2),*self.inputs(),expected_tip=ZERO),
    "STALE_EXPECTED_TLS_TIP_HOLD")
 def test_17_wrong_source_sha(self):
  x=self.pair();x[0]=self.claim(0,source_sha256=h(b"wrong"))
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_18_wrong_source_length(self):
  x=self.pair();x[0]=self.claim(0,source_length=1)
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_19_wrong_source_count(self):
  x=self.pair();x[0]=self.claim(0,source_count=3)
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_20_wrong_source_tip(self):
  x=self.pair();x[0]=self.claim(0,source_head=h(b"wrong"))
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_21_wrong_disputes(self):
  x=self.pair();x[0]=self.claim(0,source_disputes=3)
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_22_wrong_tls_sha(self):
  x=self.pair();x[0]=self.claim(0,tls_transcript_sha256=h(b"wrong"))
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_23_wrong_tls_length(self):
  x=self.pair();x[0]=self.claim(0,tls_transcript_length=1)
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_24_wrong_certificate_sha(self):
  x=self.pair();x[0]=self.claim(0,certificate_claim_sha256=h(b"wrong"))
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_25_wrong_certificate_length(self):
  x=self.pair();x[0]=self.claim(0,certificate_claim_length=1)
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_26_wrong_retention_sha(self):
  x=self.pair();x[0]=self.claim(0,retention_receipt_sha256=h(b"wrong"))
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_27_wrong_retention_length(self):
  x=self.pair();x[0]=self.claim(0,retention_receipt_length=1)
  self.check(self.append(x),"SIGNED_TLS_EVIDENCE_BYTE_MISMATCH_HOLD")
 def test_28_differing_tls_transcript(self):
  inputs=self.inputs(handshakes=[self.handshake,b"OTHER SYNTHETIC TLS"])
  self.assertEqual(self.check(self.append(inputs=inputs),"RETAINED_TLS_DISPUTE_HOLD")["retained_disputes"],1)
 def test_29_differing_certificates(self):
  inputs=self.inputs(certificates=[self.certificate,b"OTHER CERT"])
  self.check(self.append(inputs=inputs),"RETAINED_TLS_DISPUTE_HOLD")
 def test_30_differing_receipts(self):
  inputs=self.inputs(receipts=[self.receipt,b"OTHER RECEIPT"])
  self.check(self.append(inputs=inputs),"RETAINED_TLS_DISPUTE_HOLD")
 def test_31_differing_external_tip_claim(self):
  x=self.pair();x[0]=self.claim(0,claimed_remote_highwater=h(b"opposed"))
  self.check(self.append(x),"RETAINED_TLS_DISPUTE_HOLD")
 def test_32_dispute_survives_restart(self):
  inputs=self.inputs(receipts=[self.receipt,b"OTHER RECEIPT"])
  self.append(inputs=inputs)
  self.check(self.open().inspect(),"RETAINED_TLS_DISPUTE_HOLD")
 def test_33_dispute_survives_match(self):
  inputs=self.inputs(receipts=[self.receipt,b"OTHER RECEIPT"])
  self.append(inputs=inputs);self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_TLS_DISPUTE_HOLD")
 def test_34_corrupt_526_source(self):
  inputs=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=inputs),"INVALID_526_SOURCE_ANCESTRY_HOLD")
 def test_35_truncated_526_source(self):
  inputs=self.inputs(sources=[self.source,self.source[:-1]])
  self.check(self.append(claims=self.pair(),inputs=inputs),"INVALID_526_SOURCE_ANCESTRY_HOLD")
 def test_36_missing_frame_copy(self):
  i=list(self.inputs());i[2]=[self.certificate]
  self.check(self.reg.record(self.pair(),*i,expected_tip=ZERO),
   "TWO_COMPLETE_TLS_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_37_truncated_local_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_TLS_LEDGER_HOLD")
 def test_38_corrupt_local_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_TLS_LEDGER_HOLD")
 def test_39_digest_tamper(self):
  self.append();row=json.loads(self.path.read_text());row["digest"]=h(b"tampered")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"TLS_DIGEST_FORK_HOLD")
 def test_40_no_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.reg.record(self.pair(),*self.inputs(),expected_tip=ZERO),
    "CORRUPTED_TLS_LEDGER_HOLD")
  self.assertEqual(before,self.path.read_bytes())
 def test_41_missing_directory(self):
  reg=TLSLedger(self.path.parent/"missing"/"ledger",self.p.f.f.operators,
   enrollment_pin=self.reg.pin,original_zip_claim=self.reg.original,
   frozen_sha256=self.reg.frozen)
  self.check(reg.inspect(),"TLS_STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_42_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_43_two_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  claims=self.pair();i=self.inputs();tip=self.reg.inspect()["tip"]
  a=ctx.Process(target=race,args=(self.reg,claims,i,tip,q))
  b=ctx.Process(target=race,args=(self.reg,claims,i,tip,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_TLS_MIRROR_NOT_EXTERNAL_CUSTODY_HOLD","STALE_EXPECTED_TLS_TIP_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
