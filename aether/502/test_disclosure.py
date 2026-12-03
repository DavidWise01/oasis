import dataclasses,hashlib,json,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from disclosure import Pin,Claim,Disclosure,canonical,hashobj,ZERO
def h(x):return hashlib.sha256(x.encode()).hexdigest()
ZIP=h("original");FROZEN=h("frozen")
class DisclosureTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/"disclosure.jsonl";self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.pins=[]
  for i,k in enumerate(self.keys):
   p=Pin("custodian-"+str(i),"domain-"+str(i),"key-"+str(i),
    k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.pins.append(dataclasses.replace(p,enrollment_sha256=p.enrollment()))
  self.d=self.open()
 def open(self):return Disclosure(self.path,self.pins,artifact_id=15633242795,original_sha256=ZIP,frozen_sha256=FROZEN)
 def signed(self,i=0,session="session-0000001",nonce="nonce-abcdefghijklmnopqrst",**kw):
  p=self.pins[i]
  c=Claim(p.custodian,p.domain,p.key_id,session,nonce,15633242795,ZIP,FROZEN,ZERO,0,0,b"")
  c=dataclasses.replace(c,**kw)
  return dataclasses.replace(c,signature=self.keys[i].sign(canonical(c.payload())))
 def check(self,r,code):
  self.assertEqual(r["classification"],code);self.assertEqual(r["authority"],"HOLD")
  self.assertFalse(r["independently_retained_checkpoint"]);self.assertEqual(r["external_custodians_verified"],0)
  self.assertEqual(r["accepted_witnesses"],0);self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"]);return r
 def append(self,c=None,registry_bytes=b"",**kw):
  head=self.d.inspect()["disclosure_tip"]
  return self.d.append(c or self.signed(),expected_head=head,registry_bytes=registry_bytes,**kw)
 def test_01_empty(self):self.check(self.d.inspect(),"LOCAL_DISCLOSURE_REPLAY_HOLD")
 def test_02_first_matching_signed_disclosure(self):
  self.check(self.append(),"SIGNED_DISCLOSURE_RETAINED_CUSTODY_UNPROVEN_HOLD")
 def test_03_restart(self):
  r=self.append()
  self.check(self.open().inspect(expected_head=r["disclosure_tip"]),"LOCAL_DISCLOSURE_REPLAY_HOLD")
 def test_04_deterministic_restart(self):
  self.append();self.assertEqual(self.d.inspect(),self.open().inspect())
 def test_05_second_custodian(self):
  self.append()
  r=self.append(self.signed(1,"session-0000002","nonce2-abcdefghijklmnopqrst"))
  self.assertEqual(r["disclosures"],2)
 def test_06_signed_tip_fork_persisted(self):
  r=self.append(self.signed(registry_head=h("competing")))
  self.check(r,"HISTORICAL_FORK_DISCLOSED_HOLD")
  self.assertEqual(r["conflicts"],1)
  self.check(self.open().inspect(),"HISTORICAL_FORK_DISCLOSED_HOLD")
 def test_07_fork_survives_matching_followup(self):
  self.append(self.signed(registry_head=h("competing")))
  r=self.append(self.signed(1,"session-0000002","nonce2-abcdefghijklmnopqrst"))
  self.check(r,"SIGNED_DISCLOSURE_RETAINED_CUSTODY_UNPROVEN_HOLD")
  self.check(self.d.inspect(),"HISTORICAL_FORK_DISCLOSED_HOLD")
 def test_08_replay_same_session(self):
  self.append()
  self.check(self.append(self.signed(nonce="nonce2-abcdefghijklmnopqrst")),"CONSUMED_DISCLOSURE_REPLAY_HOLD")
 def test_09_replay_same_nonce(self):
  self.append()
  self.check(self.append(self.signed(session="session-0000002")),"CONSUMED_DISCLOSURE_REPLAY_HOLD")
 def test_10_replay_after_restart(self):
  self.append()
  d=self.open();head=d.inspect()["disclosure_tip"]
  self.check(d.append(self.signed(),expected_head=head,registry_bytes=b""),"CONSUMED_DISCLOSURE_REPLAY_HOLD")
 def test_11_stale_disclosure_anchor(self):
  self.append()
  self.check(self.d.append(self.signed(1,"session-0000002","nonce2-abcdefghijklmnopqrst"),expected_head=ZERO,registry_bytes=b""),"EXPECTED_DISCLOSURE_TIP_FORK_HOLD")
 def test_12_stale_registry_anchor(self):
  self.check(self.append(expected_registry_head=h("not actual")),"EXTERNALLY_CLAIMED_REGISTRY_FORK_HOLD")
 def test_13_missing_registry_bytes(self):
  self.check(self.d.append(self.signed(),expected_head=ZERO,registry_bytes=None),"REGISTRY_BYTES_REQUIRED_HOLD")
 def test_14_corrupt_registry(self):
  self.check(self.append(registry_bytes=b"invalid\n"),"INVALID_OR_CORRUPTED_REGISTRY_HOLD")
 def test_15_forged_signature(self):
  self.check(self.append(dataclasses.replace(self.signed(),signature=b"fake")),"INVALID_SIGNED_DISCLOSURE_HOLD")
 def test_16_original_archive_fork(self):
  self.check(self.append(self.signed(original_sha256=h("changed"))),"INVALID_SIGNED_DISCLOSURE_HOLD")
 def test_17_frozen_archive_fork(self):
  self.check(self.append(self.signed(frozen_sha256=h("changed"))),"INVALID_SIGNED_DISCLOSURE_HOLD")
 def test_18_wrong_key(self):
  self.check(self.append(self.signed(key_id="substitute")),"INVALID_SIGNED_DISCLOSURE_HOLD")
 def test_19_wrong_artifact(self):
  self.check(self.append(self.signed(artifact_id=5)),"INVALID_SIGNED_DISCLOSURE_HOLD")
 def test_20_truncated_record(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.d.inspect(),"TRUNCATED_DISCLOSURE_LINE_HOLD")
 def test_21_extra_blank_line(self):
  self.append();self.path.write_bytes(self.path.read_bytes()+b"\n")
  self.check(self.d.inspect(),"INVALID_DISCLOSURE_SIZE_HOLD")
 def test_22_corrupt_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h("wrong")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.d.inspect(),"DISCLOSURE_DIGEST_FORK_HOLD")
 def test_23_reordered_index(self):
  self.append();r=json.loads(self.path.read_text());r["index"]=5
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.d.inspect(),"DISCLOSURE_INDEX_FORK_HOLD")
 def test_24_corrupt_signature_in_history(self):
  self.append();r=json.loads(self.path.read_text());r["signature_hex"]="00"*64
  r["digest"]=hashobj({k:r[k] for k in ("index","previous","kind","claim","signature_hex")})
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.d.inspect(),"INVALID_SIGNED_DISCLOSURE_HOLD")
 def test_25_mutation_no_repair(self):
  self.append();self.path.write_bytes(b"broken\n");before=self.path.read_bytes()
  self.check(self.d.append(self.signed(1,"session-0000002","nonce2-abcdefghijklmnopqrst"),expected_head=ZERO,registry_bytes=b""),"CORRUPTED_DISCLOSURE_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_26_missing_folder(self):
  d=Disclosure(self.path.parent/"missing"/"journal",self.pins,artifact_id=15633242795,original_sha256=ZIP,frozen_sha256=FROZEN)
  self.check(d.inspect(),"STORAGE_QUARANTINE_HOLD")
 def test_27_bad_enrollment(self):
  with self.assertRaises(ValueError):
   p=dataclasses.replace(self.pins[0],enrollment_sha256=h("forged"))
   Disclosure(self.path,[p,self.pins[1]],artifact_id=15633242795,original_sha256=ZIP,frozen_sha256=FROZEN)
if __name__=="__main__":unittest.main()
