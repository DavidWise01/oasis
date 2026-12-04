import dataclasses,hashlib,io,json,multiprocessing,sys,tempfile,unittest,zipfile
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"523"))
import test_collection523 as previous
from manifest524 import Operator,Manifest,ManifestLedger,source_state,zip_state,canonical,ZERO
def h(v):return hashlib.sha256(v).hexdigest()
def zip_fixture(data=b"SYNTHETIC ARCHIVE; NOT HISTORICAL"):
 b=io.BytesIO()
 with zipfile.ZipFile(b,"w") as z:z.writestr("synthetic-only.txt",data)
 return b.getvalue()
def worker(reg,claims,copies,zips,head,q):
 q.put(reg.consume(claims,copies,zips,expected_head=head)["classification"])
class Manifest524Tests(unittest.TestCase):
 def setUp(self):
  f=previous.CollectionTests("test_01_empty");f.setUp()
  self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  self.zip=zip_fixture()
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"manifest.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.operators=[]
  for i,key in enumerate(self.keys):
   o=Operator("manifest-operator-"+str(i),"claimed-domain-"+str(i),
     key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.operators.append(dataclasses.replace(o,enrollment_sha256=o.enrollment()))
  self.reg=self.open()
 def open(self):
  return ManifestLedger(self.path,self.operators,self.f.collectors,
    original_zip_sha256=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def claim(self,i=0,epoch=1,source=None,archive=None,**changes):
  if source is None:source=self.source
  if archive is None:archive=self.zip
  sha,length,count,tip,disputes=source_state(source,self.f.collectors,self.reg.original,self.reg.frozen)
  archive_sha,archive_length=zip_state(archive)
  m=Manifest(self.operators[i].identity,"https://claim-"+str(i)+".example/acquisition",
    epoch,"nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
    self.reg.inspect()["head"],self.reg.collector_pin,sha,length,count,tip,disputes,
    archive_sha,archive_length,self.reg.original,
    h(b"locally-claimed-remote-highwater"),self.reg.frozen,b"")
  m=dataclasses.replace(m,**changes)
  return dataclasses.replace(m,signature=self.keys[i].sign(canonical(m.payload())))
 def pair(self,epoch=1,copies=None,zips=None):
  if copies is None:copies=[self.source,self.source]
  if zips is None:zips=[self.zip,self.zip]
  return [self.claim(i,epoch,copies[i],zips[i]) for i in range(2)]
 def append(self,claims=None,copies=None,zips=None,epoch=1):
  if copies is None:copies=[self.source,self.source]
  if zips is None:zips=[self.zip,self.zip]
  if claims is None:claims=self.pair(epoch,copies,zips)
  return self.reg.consume(claims,copies,zips,expected_head=self.reg.inspect()["head"])
 def check(self,r,label):
  self.assertEqual(r["classification"],label)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["external_manifest_readbacks"],0)
  self.assertFalse(r["independent_operator_control_verified"])
  self.assertFalse(r["historically_original_archive_verified"])
  self.assertFalse(r["externally_retained_highwater_verified"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def grow(self):
  self.f.append(epoch=2);self.source=self.f.path.read_bytes()
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_MANIFEST_REPLAY_HOLD")
 def test_02_matching_archive_remains_hold(self):
  self.assertEqual(self.check(self.append(),"LOCAL_OPERATOR_MIRROR_CUSTODY_UNPROVEN_HOLD")["retained_mirrors"],1)
 def test_03_restart(self):
  r=self.append()
  self.check(self.open().inspect(expected_head=r["head"]),"LOCAL_MANIFEST_REPLAY_HOLD")
 def test_04_new_challenge(self):
  self.append()
  self.assertEqual(self.check(self.append(epoch=2),"LOCAL_OPERATOR_MIRROR_CUSTODY_UNPROVEN_HOLD")["consumed_challenges"],2)
 def test_05_replay_epoch(self):
  self.append();self.check(self.append(),"ALIASED_OR_CONSUMED_MANIFEST_CHALLENGE_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"ALIASED_OR_CONSUMED_MANIFEST_CHALLENGE_HOLD")
 def test_07_reuse_nonce(self):
  self.append();claims=self.pair(2)
  claims[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(claims),"ALIASED_OR_CONSUMED_MANIFEST_CHALLENGE_HOLD")
 def test_08_restart_replay(self):
  self.append();self.reg=self.open()
  self.check(self.append(),"ALIASED_OR_CONSUMED_MANIFEST_CHALLENGE_HOLD")
 def test_09_duplicate_operator(self):
  self.check(self.append([self.claim(),self.claim()]),"TWO_OPERATOR_IDENTITIES_REQUIRED_HOLD")
 def test_10_duplicate_endpoint(self):
  claims=self.pair()
  claims[1]=self.claim(1,endpoint_claim=claims[0].endpoint_claim)
  self.check(self.append(claims),"ALIASED_OR_CONSUMED_MANIFEST_CHALLENGE_HOLD")
 def test_11_bad_signature(self):
  claims=self.pair();claims[0]=dataclasses.replace(claims[0],signature=b"forged")
  self.check(self.append(claims),"TWO_SIGNED_OPERATOR_MANIFESTS_REQUIRED_HOLD")
 def test_12_wrong_collector_enrollment(self):
  claims=self.pair();claims[0]=self.claim(0,collector_enrollment_sha256=h(b"bad"))
  self.check(self.append(claims),"TWO_SIGNED_OPERATOR_MANIFESTS_REQUIRED_HOLD")
 def test_13_wrong_original_pin(self):
  claims=self.pair();claims[0]=self.claim(0,claimed_historical_zip_sha256=h(b"bad"))
  self.check(self.append(claims),"TWO_SIGNED_OPERATOR_MANIFESTS_REQUIRED_HOLD")
 def test_14_wrong_frozen_pin(self):
  claims=self.pair();claims[0]=self.claim(0,frozen_sha256=h(b"bad"))
  self.check(self.append(claims),"TWO_SIGNED_OPERATOR_MANIFESTS_REQUIRED_HOLD")
 def test_15_signed_prior_head_fork(self):
  claims=self.pair();claims[0]=self.claim(0,parent=h(b"bad"))
  self.check(self.append(claims),"SIGNED_MANIFEST_PARENT_FORK_HOLD")
 def test_16_expected_head_missing(self):
  self.check(self.reg.consume(self.pair(),[self.source]*2,[self.zip]*2,expected_head=None),
    "EXPECTED_MANIFEST_HEAD_REQUIRED_HOLD")
 def test_17_stale_expected_head(self):
  self.append()
  self.check(self.reg.consume(self.pair(2),[self.source]*2,[self.zip]*2,expected_head=ZERO),
    "EXPECTED_MANIFEST_HEAD_FORK_HOLD")
 def test_18_false_source_sha(self):
  claims=self.pair();claims[0]=self.claim(0,acquired_source_sha256=h(b"bad"))
  self.check(self.append(claims),"SIGNED_MANIFEST_EVIDENCE_MISMATCH_HOLD")
 def test_19_false_source_length(self):
  claims=self.pair();claims[0]=self.claim(0,acquired_source_length=1)
  self.check(self.append(claims),"SIGNED_MANIFEST_EVIDENCE_MISMATCH_HOLD")
 def test_20_false_source_count(self):
  claims=self.pair();claims[0]=self.claim(0,acquired_source_count=3)
  self.check(self.append(claims),"SIGNED_MANIFEST_EVIDENCE_MISMATCH_HOLD")
 def test_21_false_source_tip(self):
  claims=self.pair();claims[0]=self.claim(0,acquired_source_tip=h(b"bad"))
  self.check(self.append(claims),"SIGNED_MANIFEST_EVIDENCE_MISMATCH_HOLD")
 def test_22_false_source_dispute_count(self):
  claims=self.pair();claims[0]=self.claim(0,acquired_source_disputes=9)
  self.check(self.append(claims),"SIGNED_MANIFEST_EVIDENCE_MISMATCH_HOLD")
 def test_23_false_archive_sha(self):
  claims=self.pair();claims[0]=self.claim(0,candidate_zip_sha256=h(b"bad"))
  self.check(self.append(claims),"SIGNED_MANIFEST_EVIDENCE_MISMATCH_HOLD")
 def test_24_false_archive_length(self):
  claims=self.pair();claims[0]=self.claim(0,candidate_zip_length=1)
  self.check(self.append(claims),"SIGNED_MANIFEST_EVIDENCE_MISMATCH_HOLD")
 def test_25_claimed_remote_highwater_dispute(self):
  claims=self.pair();claims[0]=self.claim(0,claimed_remote_highwater=h(b"disagree"))
  r=self.check(self.append(claims),"RETAINED_MANIFEST_DISPUTE_HOLD")
  self.assertEqual(r["retained_disputes"],1)
 def test_26_dispute_survives_restart(self):
  claims=self.pair();claims[0]=self.claim(0,claimed_remote_highwater=h(b"disagree"))
  self.append(claims);self.check(self.open().inspect(),"RETAINED_MANIFEST_DISPUTE_HOLD")
 def test_27_dispute_survives_parity(self):
  claims=self.pair();claims[0]=self.claim(0,claimed_remote_highwater=h(b"disagree"))
  self.append(claims);self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_MANIFEST_DISPUTE_HOLD")
 def test_28_different_zip_archives(self):
  second=zip_fixture(b"DIFFERENT SYNTHETIC COPY")
  r=self.check(self.append(zips=[self.zip,second]),"RETAINED_MANIFEST_DISPUTE_HOLD")
  self.assertEqual(r["retained_disputes"],1)
 def test_29_source_growth(self):
  self.append();self.grow()
  self.check(self.append(epoch=2),"LOCAL_OPERATOR_MIRROR_CUSTODY_UNPROVEN_HOLD")
 def test_30_source_rollback(self):
  old=self.source;self.grow();self.append()
  self.check(self.append(self.pair(2,[old,old]),[old,old]),
    "HISTORICAL_SOURCE_POPULATION_ROLLBACK_HOLD")
 def test_31_missing_sources(self):
  self.check(self.reg.consume(self.pair(),[self.source],[self.zip]*2,expected_head=ZERO),
    "TWO_SOURCES_AND_CANDIDATE_ARCHIVES_REQUIRED_HOLD")
 def test_32_missing_zip(self):
  self.check(self.reg.consume(self.pair(),[self.source]*2,[self.zip],expected_head=ZERO),
    "TWO_SOURCES_AND_CANDIDATE_ARCHIVES_REQUIRED_HOLD")
 def test_33_corrupt_source(self):
  self.check(self.append(self.pair(),[self.source,b"bad\n"]),
    "INVALID_SIGNED_523_HISTORY_HOLD")
 def test_34_truncated_source(self):
  self.check(self.append(self.pair(),[self.source,self.source[:-1]]),
    "INVALID_SIGNED_523_HISTORY_HOLD")
 def test_35_invalid_zip(self):
  self.check(self.append(self.pair(),[self.source]*2,[self.zip,b"notzip"]),
    "INVALID_CANDIDATE_ZIP_HOLD")
 def test_36_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_MANIFEST_JOURNAL_HOLD")
 def test_37_corrupt_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_MANIFEST_JOURNAL_HOLD")
 def test_38_tampered_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"modified")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"MANIFEST_DIGEST_FORK_HOLD")
 def test_39_no_repair(self):
  self.path.write_bytes(b"bad\n");before=self.path.read_bytes()
  self.check(self.reg.consume(self.pair(),[self.source]*2,[self.zip]*2,expected_head=ZERO),
    "CORRUPTED_MANIFEST_JOURNAL_HOLD")
  self.assertEqual(before,self.path.read_bytes())
 def test_40_missing_storage(self):
  x=ManifestLedger(self.path.parent/"missing"/"manifest",self.operators,self.f.collectors,
    original_zip_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(x.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_41_clone_operator_key(self):
  o=dataclasses.replace(self.operators[1],public_key=self.operators[0].public_key,enrollment_sha256="")
  o=dataclasses.replace(o,enrollment_sha256=o.enrollment())
  with self.assertRaises(ValueError):
   ManifestLedger(self.path,[self.operators[0],o],self.f.collectors,
    original_zip_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_42_reenroll_collector_identity(self):
  o=dataclasses.replace(self.operators[0],identity=self.f.collectors[0].identity,enrollment_sha256="")
  o=dataclasses.replace(o,enrollment_sha256=o.enrollment())
  with self.assertRaises(ValueError):
   ManifestLedger(self.path,[o,self.operators[1]],self.f.collectors,
    original_zip_sha256=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_43_deterministic_replay(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_44_cross_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  claims=self.pair();copies=[self.source]*2;zips=[self.zip]*2;head=self.reg.inspect()["head"]
  a=ctx.Process(target=worker,args=(self.reg,claims,copies,zips,head,q))
  b=ctx.Process(target=worker,args=(self.reg,claims,copies,zips,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
    {"LOCAL_OPERATOR_MIRROR_CUSTODY_UNPROVEN_HOLD","EXPECTED_MANIFEST_HEAD_FORK_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
