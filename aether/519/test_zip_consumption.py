import dataclasses,hashlib,io,json,sys,tempfile,unittest,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"518"))
import test_responses as predecessor
from zip_consumption import ZipConsumption,ZipWitness,canonical,source_state,ZERO

def h(x):return hashlib.sha256(x).hexdigest()
def fixture_zip(payload=b"SIMULATED NOT HISTORICAL"):
 b=io.BytesIO()
 with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_STORED) as z:
  z.writestr("SIMULATED-ONLY.txt",payload)
 return b.getvalue()
class ZipTests(unittest.TestCase):
 def setUp(self):
  f=predecessor.ResponseTests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.record();self.source=f.path.read_bytes()
  self.zip=fixture_zip()
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  self.path=Path(t.name)/"zip-receipts.jsonl"
  self.ledger=self.open()
 def open(self,pin=None):
  return ZipConsumption(self.path,self.f.respondents,
   source_original_sha256=self.f.reg.original,frozen_sha256=self.f.reg.frozen,
   claimed_original_zip_sha256=pin or h(self.zip))
 def witness(self,i=0,epoch=1,zipbytes=None,**changes):
  if zipbytes is None:zipbytes=self.zip
  count,tip=source_state(self.source,self.f.respondents,self.ledger.source_original,
    self.ledger.frozen)[1:]
  w=self.f.respondents[i]
  v=ZipWitness(w.identity,"https://claimed-"+str(i)+".example/zip",
   "challenge-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnop",epoch,
   self.ledger.inspect()["head"],h(self.source),count,tip,h(zipbytes),len(zipbytes),
   self.ledger.claimed_zip,h(b"claimed-external-tip"),self.ledger.frozen,b"")
  v=dataclasses.replace(v,**changes)
  return dataclasses.replace(v,signature=self.f.keys[i].sign(canonical(v.payload())))
 def pair(self,epoch=1,copies=None):
  if copies is None:copies=[self.zip,self.zip]
  return [self.witness(i,epoch,copies[i]) for i in range(2)]
 def append(self,claims=None,copies=None,epoch=1,source=None):
  if copies is None:copies=[self.zip,self.zip]
  if claims is None:claims=self.pair(epoch,copies)
  return self.ledger.consume(claims,self.source if source is None else source,
    copies,expected_tip=self.ledger.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["real_external_zip_acquisitions"],0)
  self.assertFalse(r["independently_held_tip_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["independent_custodians"],0)
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.ledger.inspect(),"LOCAL_ZIP_CONSUMPTION_REPLAY_HOLD")
 def test_02_matching_simulated_zip_not_custody(self):
  r=self.check(self.append(),"LOCAL_MATCHED_ZIP_FIXTURE_CUSTODY_UNVERIFIED_HOLD")
  self.assertEqual(r["consumed_challenges"],1)
 def test_03_restart(self):
  r=self.append()
  self.check(self.open().inspect(expected_tip=r["head"]),"LOCAL_ZIP_CONSUMPTION_REPLAY_HOLD")
 def test_04_second_epoch(self):
  self.append()
  self.assertEqual(self.check(self.append(epoch=2),
   "LOCAL_MATCHED_ZIP_FIXTURE_CUSTODY_UNVERIFIED_HOLD")["consumed_challenges"],2)
 def test_05_replayed_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_ZIP_CHALLENGE_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2)
  self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_ZIP_CHALLENGE_HOLD")
 def test_07_same_nonce_different_epoch(self):
  self.append();w=self.pair(2)
  w[0]=self.witness(0,2,nonce=self.witness(0).nonce)
  self.check(self.append(w),"REPLAYED_OR_ALIASED_ZIP_CHALLENGE_HOLD")
 def test_08_cross_restart_replay(self):
  self.append();self.ledger=self.open()
  self.check(self.append(),"REPLAYED_OR_ALIASED_ZIP_CHALLENGE_HOLD")
 def test_09_duplicate_respondent(self):
  self.check(self.append([self.witness(),self.witness()]),"DUPLICATE_ZIP_RESPONDENT_HOLD")
 def test_10_endpoint_alias(self):
  w=self.pair();w[1]=self.witness(1,endpoint_claim=w[0].endpoint_claim)
  self.check(self.append(w),"REPLAYED_OR_ALIASED_ZIP_CHALLENGE_HOLD")
 def test_11_bad_signature(self):
  w=self.pair();w[0]=dataclasses.replace(w[0],signature=b"invalid")
  self.check(self.append(w),"TWO_SIGNED_ZIP_RESPONSES_REQUIRED_HOLD")
 def test_12_frozen_head_forged(self):
  w=self.pair();w[0]=self.witness(0,frozen_sha256=h(b"wrong"))
  self.check(self.append(w),"TWO_SIGNED_ZIP_RESPONSES_REQUIRED_HOLD")
 def test_13_unenrolled_zip_identity(self):
  w=self.pair();w[0]=self.witness(0,claimed_original_zip_sha256=h(b"wrong"))
  self.check(self.append(w),"UNENROLLED_ZIP_IDENTITY_HOLD")
 def test_14_previous_tip_replaced(self):
  w=self.pair();w[0]=self.witness(0,parent=h(b"wrong"))
  self.check(self.append(w),"SIGNED_ZIP_PARENT_FORK_HOLD")
 def test_15_missing_expected_tip(self):
  self.check(self.ledger.consume(self.pair(),self.source,[self.zip]*2,expected_tip=None),
    "EXPECTED_ZIP_TIP_REQUIRED_HOLD")
 def test_16_stale_expected_tip(self):
  self.append()
  self.check(self.ledger.consume(self.pair(2),self.source,[self.zip]*2,expected_tip=ZERO),
    "STALE_ZIP_HIGHWATER_TIP_HOLD")
 def test_17_forged_source_digest(self):
  w=self.pair();w[0]=self.witness(0,source_digest=h(b"wrong"))
  self.check(self.append(w),"SIGNED_ZIP_SOURCE_BYTE_FORK_HOLD")
 def test_18_forged_source_count(self):
  w=self.pair();w[0]=self.witness(0,source_count=4)
  self.check(self.append(w),"SIGNED_ZIP_SOURCE_BYTE_FORK_HOLD")
 def test_19_forged_source_tip(self):
  w=self.pair();w[0]=self.witness(0,source_tip=h(b"wrong"))
  self.check(self.append(w),"SIGNED_ZIP_SOURCE_BYTE_FORK_HOLD")
 def test_20_wrong_zip_digest(self):
  w=self.pair();w[0]=self.witness(0,observed_zip_sha256=h(b"wrong"))
  self.check(self.append(w),"SIGNED_ZIP_SOURCE_BYTE_FORK_HOLD")
 def test_21_wrong_zip_length(self):
  w=self.pair();w[0]=self.witness(0,observed_zip_length=1)
  self.check(self.append(w),"SIGNED_ZIP_SOURCE_BYTE_FORK_HOLD")
 def test_22_genuine_simulated_zip_mismatch(self):
  other=fixture_zip(b"DIFFERENT SIMULATED BYTES")
  copies=[self.zip,other]
  r=self.check(self.append(copies=copies),"PERSISTENT_ZIP_MISMATCH_HOLD")
  self.assertEqual(r["retained_mismatches"],1)
 def test_23_mismatch_restart(self):
  self.append(copies=[self.zip,fixture_zip(b"another")])
  self.check(self.open().inspect(),"PERSISTENT_ZIP_MISMATCH_HOLD")
 def test_24_mismatch_not_erased_by_later_matching(self):
  self.append(copies=[self.zip,fixture_zip(b"another")])
  self.append(epoch=2)
  self.check(self.open().inspect(),"PERSISTENT_ZIP_MISMATCH_HOLD")
 def test_25_mismatch_to_claimed_original_pin(self):
  self.ledger=self.open(h(b"claimed-unseen-original"))
  w=self.pair()
  self.check(self.append(w),"PERSISTENT_ZIP_MISMATCH_HOLD")
 def test_26_invalid_zip_bytes(self):
  self.check(self.append(self.pair(),[self.zip,b"not-a-zip"]),
     "MALFORMED_ZIP_BYTES_HOLD")
 def test_27_zip_path_traversal(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,"w") as z:z.writestr("../evil",b"evil")
  bad=b.getvalue()
  self.check(self.append(self.pair(),[self.zip,bad]),"UNSAFE_OR_ENCRYPTED_ZIP_HOLD")
 def test_28_zip_bomb_bounded(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
   z.writestr("over-limit",b"x"*(2*1024*1024+1))
  self.check(self.append(self.pair(),[self.zip,b.getvalue()]),"UNSAFE_OR_ENCRYPTED_ZIP_HOLD")
 def test_29_missing_second_zip(self):
  self.check(self.ledger.consume(self.pair(),self.source,[self.zip],expected_tip=ZERO),
    "TWO_EXACT_ZIP_COPIES_REQUIRED_HOLD")
 def test_30_corrupt_predecessor_history(self):
  self.check(self.append(source=b"bad\n"),"INVALID_SIGNED_RESPONSE_HISTORY_HOLD")
 def test_31_truncated_predecessor_history(self):
  self.check(self.append(source=self.source[:-1]),"INVALID_SIGNED_RESPONSE_HISTORY_HOLD")
 def test_32_local_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_ZIP_CONSUMPTION_HOLD")
 def test_33_local_corrupt_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_ZIP_CONSUMPTION_JOURNAL_HOLD")
 def test_34_local_digest_tampering(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"forged")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"ZIP_RECEIPT_DIGEST_FORK_HOLD")
 def test_35_no_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.ledger.consume(self.pair(),self.source,[self.zip]*2,expected_tip=ZERO),
    "CORRUPTED_ZIP_CONSUMPTION_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_36_storage_failure(self):
  x=ZipConsumption(self.path.parent/"missing"/"log",self.f.respondents,
    source_original_sha256=self.ledger.source_original,frozen_sha256=self.ledger.frozen,
    claimed_original_zip_sha256=self.ledger.claimed_zip)
  self.check(x.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_37_determinism(self):
  self.append();self.assertEqual(self.open().inspect(),self.ledger.inspect())
if __name__=="__main__":unittest.main()
