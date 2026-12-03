import dataclasses, hashlib, json, tempfile, unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from readback import Source,Readback,ArchiveReadbacks,canonical,digest,ZERO
from certificates import Keeper,Claim,GAPS

def h(v):return hashlib.sha256(v.encode()).hexdigest()
ORIGINAL=h("unobserved original ZIP");FROZEN=h("historical frozen head")
class Checks(unittest.TestCase):
 def setUp(self):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"readbacks.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.sources=[];self.keepers=[]
  for i,key in enumerate(self.keys):
   keybytes=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
   s=Source("keeper-"+str(i),"domain-"+str(i),"key-"+str(i),keybytes,"")
   self.sources.append(dataclasses.replace(s,enrollment_sha256=s.enrollment()))
   k=Keeper(s.custodian,s.domain,s.key_id,keybytes,"")
   self.keepers.append(dataclasses.replace(k,enrollment_sha256=k.digest()))
  self.registry=self.open()
  self.certificate=self.make_certificate()
 def open(self):
  return ArchiveReadbacks(self.path,self.sources,artifact_id=15633242795,
    original_zip_sha256=ORIGINAL,frozen_head_sha256=FROZEN)
 def make_certificate(self,round_no=1):
  claims=[]
  for i,k in enumerate(self.keepers):
   c=Claim(k.custodian,k.domain,k.key_id,
      "round-"+str(round_no)+"-abcdefghijklmnop",
      "session-"+str(i)+"-"+str(round_no)+"-abcdefghi",
      "nonce-"+str(i)+"-"+str(round_no)+"-abcdefghijklmnopqrst",
      15633242795,ORIGINAL,FROZEN,ZERO,0,GAPS,"ABSENCE_NOT_AUTHORITY",b"")
   c=dataclasses.replace(c,signature=self.keys[i].sign(canonical(c.payload())))
   claims.append({"payload":c.payload(),"signature_hex":c.signature.hex()})
  body={"index":0,"previous":ZERO,"kind":"ABSENCE",
    "round_id":"round-"+str(round_no)+"-abcdefghijklmnop","claims":claims}
  record={**body,"digest":digest(body)}
  return canonical(record)+b"\n",record["digest"]
 def attest(self,i,session_no=1,certificate=None,**changes):
  if certificate is None:certificate=self.certificate
  blob,tip=certificate
  s=self.sources[i]
  a=Readback(s.custodian,s.domain,s.key_id,
    "readback-"+str(i)+"-"+str(session_no)+"-abcdefghijkl",
    "challenge-"+str(i)+"-"+str(session_no)+"-abcdefghijklmnopqrst",
    hashlib.sha256(blob).hexdigest(),len(blob),tip,1,ORIGINAL,FROZEN,b"")
  a=dataclasses.replace(a,**changes)
  return dataclasses.replace(a,signature=self.keys[i].sign(canonical(a.payload())))
 def pair(self,n=1,certs=None):
  if certs is None:certs=[self.certificate,self.certificate]
  return [self.attest(i,n,certs[i]) for i in range(2)]
 def commit(self,att=None,certs=None):
  if certs is None:certs=[self.certificate,self.certificate]
  if att is None:att=self.pair(certs=certs)
  return self.registry.record(att,[v[0] for v in certs],expected_head=self.registry.inspect()["history_tip"])
 def check(self,r,expected):
  self.assertEqual(r["classification"],expected)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["independent_endpoint_custody_verified"])
  self.assertEqual(r["external_network_readbacks"],0)
  self.assertFalse(r["original_444_zip_observed"])
  self.assertFalse(r["recovery_authorized"]);self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.registry.inspect(),"LOCAL_READBACK_PARITY_HOLD")
 def test_02_two_matching_certificates(self):
  r=self.check(self.commit(),"SYNTHETIC_CERTIFICATE_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["records"],1)
 def test_03_restart_same_head(self):
  old=self.commit()
  self.assertEqual(self.open().inspect(expected_head=old["history_tip"])["history_tip"],old["history_tip"])
 def test_04_second_session(self):
  self.commit()
  r=self.check(self.commit(self.pair(2)),"SYNTHETIC_CERTIFICATE_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["records"],2)
 def test_05_duplicate_session(self):
  self.commit();self.check(self.commit(),"REPLAYED_READBACK_CHALLENGE_HOLD")
 def test_06_repeat_nonce_with_new_session(self):
  self.commit()
  modified=self.attest(0,2,nonce=self.attest(0).nonce)
  self.check(self.commit([modified,self.attest(1,2)]),"REPLAYED_READBACK_CHALLENGE_HOLD")
 def test_07_repeat_session_with_new_nonce(self):
  self.commit()
  modified=self.attest(0,2,session=self.attest(0).session)
  self.check(self.commit([modified,self.attest(1,2)]),"REPLAYED_READBACK_CHALLENGE_HOLD")
 def test_08_two_valid_but_conflicting_certificates(self):
  c2=self.make_certificate(2)
  certs=[self.certificate,c2]
  r=self.check(self.commit(self.pair(certs=certs),certs),"RETAINED_SIGNED_READBACK_FORK_HOLD")
  self.assertEqual(r["forks"],1)
 def test_09_fork_survives_restart(self):
  certs=[self.certificate,self.make_certificate(2)]
  self.commit(self.pair(certs=certs),certs)
  self.check(self.open().inspect(),"RETAINED_SIGNED_READBACK_FORK_HOLD")
 def test_10_matching_after_fork_still_hold(self):
  certs=[self.certificate,self.make_certificate(2)]
  self.commit(self.pair(certs=certs),certs)
  self.commit(self.pair(2))
  self.check(self.open().inspect(),"RETAINED_SIGNED_READBACK_FORK_HOLD")
 def test_11_wrong_byte_count(self):
  a=self.attest(0,certificate_length=2)
  self.check(self.commit([a,self.attest(1)]),"SIGNED_READBACK_BYTES_MISMATCH_HOLD")
 def test_12_wrong_sha(self):
  a=self.attest(0,certificate_sha256=h("wrong"))
  self.check(self.commit([a,self.attest(1)]),"SIGNED_READBACK_BYTES_MISMATCH_HOLD")
 def test_13_wrong_tip(self):
  a=self.attest(0,certificate_tip=h("wrong"))
  self.check(self.commit([a,self.attest(1)]),"SIGNED_READBACK_BYTES_MISMATCH_HOLD")
 def test_14_wrong_record_count(self):
  a=self.attest(0,certificate_records=2)
  self.check(self.commit([a,self.attest(1)]),"SIGNED_READBACK_BYTES_MISMATCH_HOLD")
 def test_15_forged_readback_signature(self):
  a=dataclasses.replace(self.attest(0),signature=b"bad")
  self.check(self.commit([a,self.attest(1)]),"TWO_VALID_SIGNED_READBACKS_REQUIRED_HOLD")
 def test_16_wrong_original_hash(self):
  a=self.attest(0,original_zip_sha256=h("fork"))
  self.check(self.commit([a,self.attest(1)]),"TWO_VALID_SIGNED_READBACKS_REQUIRED_HOLD")
 def test_17_wrong_frozen_hash(self):
  a=self.attest(0,frozen_head_sha256=h("fork"))
  self.check(self.commit([a,self.attest(1)]),"TWO_VALID_SIGNED_READBACKS_REQUIRED_HOLD")
 def test_18_missing_second_signed_custodian(self):
  self.check(self.commit([self.attest(0),self.attest(0)]),"TWO_CUSTODIANS_REQUIRED_HOLD")
 def test_19_missing_readback_bytes(self):
  self.check(self.registry.record(self.pair(),[self.certificate[0]],expected_head=ZERO),
    "TWO_CERTIFICATE_BYTE_READBACKS_REQUIRED_HOLD")
 def test_20_corrupt_certificate_source(self):
  self.check(self.registry.record(self.pair(),[b"garbled\n",self.certificate[0]],expected_head=ZERO),
    "CORRUPTED_CERTIFICATE_SOURCE_HOLD")
 def test_21_invalid_source_enrollment(self):
  bad=dataclasses.replace(self.sources[0],enrollment_sha256=h("other"))
  with self.assertRaises(ValueError):
   ArchiveReadbacks(self.path,[bad,self.sources[1]],artifact_id=15633242795,
      original_zip_sha256=ORIGINAL,frozen_head_sha256=FROZEN)
 def test_22_stale_expected_head(self):
  self.commit()
  self.check(self.registry.record(self.pair(2),[self.certificate[0]]*2,expected_head=ZERO),
    "EXPECTED_READBACK_ANCHOR_FORK_HOLD")
 def test_23_truncated_history(self):
  self.commit();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_HISTORICAL_LINE_HOLD")
 def test_24_corrupted_history(self):
  self.path.write_bytes(b"broken\n")
  self.check(self.open().inspect(),"CORRUPTED_HISTORICAL_READBACK_HOLD")
 def test_25_immutable_no_repair(self):
  self.path.write_bytes(b"broken\n");before=self.path.read_bytes()
  self.check(self.registry.record(self.pair(),[self.certificate[0]]*2,expected_head=ZERO),
    "CORRUPTED_HISTORICAL_READBACK_HOLD")
  self.assertEqual(before,self.path.read_bytes())
 def test_26_historical_digest_fork(self):
  self.commit();r=json.loads(self.path.read_text());r["digest"]=h("forged")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"HISTORICAL_DIGEST_FORK_HOLD")
 def test_27_storage_failure(self):
  d=ArchiveReadbacks(self.path.parent/"missing"/"ledger.jsonl",self.sources,
      artifact_id=15633242795,original_zip_sha256=ORIGINAL,frozen_head_sha256=FROZEN)
  self.check(d.inspect(),"STORAGE_QUARANTINE_HOLD")
if __name__=="__main__":unittest.main()
