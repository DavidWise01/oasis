import dataclasses,hashlib,json,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from certificates import Keeper,Claim,Certificates,canonical,digest,ZERO,GAPS

def h(v):return hashlib.sha256(v.encode()).hexdigest()
ORIGINAL=h("original-444-claim-not-observed");FROZEN=h("frozen-history")
class AbsenceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/"absence.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.keepers=[]
  for i,key in enumerate(self.keys):
   k=Keeper("keeper-"+str(i),"domain-"+str(i),"key-"+str(i),
    key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.keepers.append(dataclasses.replace(k,enrollment_sha256=k.digest()))
  self.register=self.open()
 def open(self):return Certificates(self.path,self.keepers,artifact_id=15633242795,original_sha256=ORIGINAL,frozen_sha256=FROZEN)
 def claim(self,i=0,n=1,**changes):
  k=self.keepers[i]
  r=Claim(k.custodian,k.domain,k.key_id,
    "round-"+str(n)+"-abcdefghijklmnop",
    "session-"+str(i)+"-"+str(n)+"-abcdefghijkl",
    "nonce-"+str(i)+"-"+str(n)+"-abcdefghijklmnopqrst",
    15633242795,ORIGINAL,FROZEN,ZERO,0,GAPS,"ABSENCE_NOT_AUTHORITY",b"")
  r=dataclasses.replace(r,**changes)
  return dataclasses.replace(r,signature=self.keys[i].sign(canonical(r.payload())))
 def pair(self,n=1):return [self.claim(0,n),self.claim(1,n)]
 def check(self,value,code):
  self.assertEqual(value["classification"],code)
  self.assertEqual(value["authority"],"HOLD")
  self.assertEqual(value["accepted_witnesses"],0)
  self.assertFalse(value["external_custody_admitted"])
  self.assertFalse(value["independently_retained_anchor_verified"])
  self.assertFalse(value["original_444_zip_observed"])
  self.assertFalse(value["recovery_authorized"])
  self.assertFalse(value["historical_repair_authorized"])
  self.assertEqual(value["unresolved_evidence_gaps"],list(GAPS))
  return value
 def add(self,claims=None,expected_head=None,gap_bytes=b""):
  if expected_head is None:expected_head=self.register.inspect()["ledger_tip"]
  return self.register.certify(self.pair() if claims is None else claims,
       gap_bytes=gap_bytes,expected_head=expected_head)
 def test_01_empty_holds(self):self.check(self.register.inspect(),"LOCAL_ABSENCE_CERTIFICATE_PARITY_HOLD")
 def test_02_dual_signed_absence(self):
  r=self.check(self.add(),"DUAL_SIGNED_ABSENCE_RETAINED_HOLD")
  self.assertEqual(r["absence_certificates"],1)
 def test_03_restart_replays(self):
  r=self.add()
  self.check(self.open().inspect(expected_head=r["ledger_tip"]),"LOCAL_ABSENCE_CERTIFICATE_PARITY_HOLD")
 def test_04_two_rounds(self):
  self.add();r=self.check(self.add(self.pair(2)),"DUAL_SIGNED_ABSENCE_RETAINED_HOLD")
  self.assertEqual(r["absence_certificates"],2)
 def test_05_duplicate_round_refused(self):
  self.add();self.check(self.add(),"CONSUMED_ABSENCE_CHALLENGE_HOLD")
 def test_06_replayed_session_new_nonce(self):
  self.add()
  a=self.claim(0,2,session=self.claim(0,1).session)
  self.check(self.add([a,self.claim(1,2)]),"CONSUMED_ABSENCE_CHALLENGE_HOLD")
 def test_07_replayed_nonce_new_session(self):
  self.add()
  a=self.claim(0,2,nonce=self.claim(0,1).nonce)
  self.check(self.add([a,self.claim(1,2)]),"CONSUMED_ABSENCE_CHALLENGE_HOLD")
 def test_08_duplicate_keeper(self):
  self.check(self.add([self.claim(0),self.claim(0)]),"TWO_CUSTODIANS_REQUIRED_HOLD")
 def test_09_changed_domain(self):
  self.check(self.add([self.claim(0,domain="forged"),self.claim(1)]),"TWO_VALID_ABSENCE_SIGNATURES_REQUIRED_HOLD")
 def test_10_forged_signature(self):
  bad=dataclasses.replace(self.claim(0),signature=b"bad")
  self.check(self.add([bad,self.claim(1)]),"TWO_VALID_ABSENCE_SIGNATURES_REQUIRED_HOLD")
 def test_11_wrong_original_zip(self):
  self.check(self.add([self.claim(0,original_sha256=h("other")),self.claim(1)]),"TWO_VALID_ABSENCE_SIGNATURES_REQUIRED_HOLD")
 def test_12_wrong_frozen_head(self):
  self.check(self.add([self.claim(0,frozen_sha256=h("other")),self.claim(1)]),"TWO_VALID_ABSENCE_SIGNATURES_REQUIRED_HOLD")
 def test_13_false_authority(self):
  self.check(self.add([self.claim(0,assertion="CUSTODY_ACCEPTED"),self.claim(1)]),"TWO_VALID_ABSENCE_SIGNATURES_REQUIRED_HOLD")
 def test_14_erase_missing_gap(self):
  self.check(self.add([self.claim(0,unresolved_gaps=GAPS[:-1]),self.claim(1)]),"TWO_VALID_ABSENCE_SIGNATURES_REQUIRED_HOLD")
 def test_15_signed_conflicting_tip(self):
  r=self.check(self.add([self.claim(0,gap_ledger_tip=h("fork")),self.claim(1)]),
    "RETAINED_CERTIFICATE_CONFLICT_HOLD")
  self.assertEqual(r["retained_conflicts"],1)
 def test_16_signed_conflicting_count(self):
  r=self.check(self.add([self.claim(0,gap_ledger_count=1),self.claim(1)]),
    "RETAINED_CERTIFICATE_CONFLICT_HOLD")
  self.assertEqual(r["retained_conflicts"],1)
 def test_17_retained_conflict_restart(self):
  self.add([self.claim(0,gap_ledger_tip=h("fork")),self.claim(1)])
  self.check(self.open().inspect(),"RETAINED_CERTIFICATE_CONFLICT_HOLD")
 def test_18_retained_conflict_followed_by_matching(self):
  self.add([self.claim(0,gap_ledger_tip=h("fork")),self.claim(1)])
  self.add(self.pair(2))
  self.check(self.open().inspect(),"RETAINED_CERTIFICATE_CONFLICT_HOLD")
 def test_19_cross_round_mismatch(self):
  self.check(self.add([self.claim(0,1),self.claim(1,2)]),"CROSS_CUSTODIAN_ROUND_FORK_HOLD")
 def test_20_missing_gap_bytes(self):
  self.check(self.register.certify(self.pair(),gap_bytes=None,expected_head=ZERO),"EVIDENCE_GAP_BYTES_REQUIRED_HOLD")
 def test_21_corrupt_gap_bytes(self):
  self.check(self.add(gap_bytes=b"bad\n"),"CORRUPTED_EVIDENCE_GAP_HISTORY_HOLD")
 def test_22_stale_local_head(self):
  self.add()
  self.check(self.register.certify(self.pair(2),gap_bytes=b"",expected_head=ZERO),"EXPECTED_CERTIFICATE_HEAD_FORK_HOLD")
 def test_23_partial_record(self):
  self.add();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_CERTIFICATE_LINE_HOLD")
 def test_24_blank_line(self):
  self.add();self.path.write_bytes(self.path.read_bytes()+b"\n")
  self.check(self.open().inspect(),"INVALID_CERTIFICATE_LINE_HOLD")
 def test_25_corrupt_signature_historical(self):
  self.add();row=json.loads(self.path.read_text())
  row["claims"][0]["signature_hex"]="00"*64
  row["digest"]=digest({k:row[k] for k in ("index","previous","kind","round_id","claims")})
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"INVALID_HISTORICAL_CERTIFICATE_SIGNATURE_HOLD")
 def test_26_modified_digest(self):
  self.add();row=json.loads(self.path.read_text());row["digest"]=h("other")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"CERTIFICATE_DIGEST_FORK_HOLD")
 def test_27_missing_directory(self):
  missing=Certificates(self.path.parent/"missing"/"certificates.jsonl",self.keepers,
   artifact_id=15633242795,original_sha256=ORIGINAL,frozen_sha256=FROZEN)
  self.check(missing.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_28_no_repair_after_corruption(self):
  self.add();self.path.write_bytes(b"corrupt\n");prior=self.path.read_bytes()
  self.check(self.register.certify(self.pair(2),gap_bytes=b"",expected_head=ZERO),"CORRUPTED_CERTIFICATE_LEDGER_HOLD")
  self.assertEqual(self.path.read_bytes(),prior)
 def test_29_deterministic_replay(self):
  self.add()
  self.assertEqual(self.open().inspect(),self.register.inspect())
 def test_30_invalid_keeper_enrollment(self):
  bad=dataclasses.replace(self.keepers[0],enrollment_sha256=h("forged"))
  with self.assertRaises(ValueError):
   Certificates(self.path,[bad,self.keepers[1]],artifact_id=15633242795,original_sha256=ORIGINAL,frozen_sha256=FROZEN)
if __name__=="__main__":unittest.main()
