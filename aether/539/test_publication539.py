import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"538"))
import test_origin538 as predecessor
from publication539 import Publisher,PublicationClaim,PublicationLedger,source_state,prefix_at,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,inputs,head,q):q.put(reg.consume(claims,*inputs,expected_head=head)["classification"])
class Publication539Tests(unittest.TestCase):
 def setUp(self):
  f=predecessor.Origin538Tests("test_01_empty")
  f.setUp();self.addCleanup(f.doCleanups);self.f=f
  f.append();self.source=f.path.read_bytes()
  self.publication=b"LOCAL PUBLICATION FIXTURE: NOT HISTORICAL EXTERNAL PROOF"
  self.enrollment=b"LOCAL OUT OF BAND ENROLLMENT CLAIM"
  self.archive=b"LOCAL ARCHIVE READBACK, NOT ORIGINAL AETHER-444"
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"publication.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.publishers=[]
  for i,key in enumerate(self.keys):
   p=Publisher("publisher-539-"+str(i),"claimed-publisher-domain-"+str(i),
    key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.publishers.append(dataclasses.replace(p,enrollment_sha256=p.enrollment()))
  self.reg=self.open()
 def open(self):
  return PublicationLedger(self.path,self.publishers,self.f.reg.witnesses,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def inputs(self,sources=None,publications=None,enrollments=None,archives=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.publication,self.publication] if publications is None else publications,
   [self.enrollment,self.enrollment] if enrollments is None else enrollments,
   [self.archive,self.archive] if archives is None else archives)
 def claim(self,i=0,epoch=1,source=None,publication=None,enrollment=None,archive=None,count=None,**changes):
  if source is None:source=self.source
  if publication is None:publication=self.publication
  if enrollment is None:enrollment=self.enrollment
  if archive is None:archive=self.archive
  sha,n,tip,disputes=source_state(source,self.reg.witnesses,self.reg.witness_pin,self.reg.original,self.reg.frozen)
  if count is None:count=n
  c=PublicationClaim(self.publishers[i].identity,
   "https://claimed-publication-"+str(i)+".example/source",
   epoch,"nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
   self.reg.inspect()["head"],sha,n,tip,disputes,count,prefix_at(source,count),
   h(publication),len(publication),h(enrollment),len(enrollment),
   h(archive),len(archive),self.reg.pin,self.reg.original,self.reg.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,inputs=None,count=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,*[x[i] for x in inputs],count=count) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1,count=None):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs,count)
  return self.reg.consume(claims,*inputs,expected_head=self.reg.inspect()["head"])
 def check(self,result,code):
  self.assertEqual(result["classification"],code)
  self.assertEqual(result["authority"],"HOLD")
  self.assertFalse(result["out_of_band_witness_enrollment_authenticated"])
  self.assertEqual(result["historical_external_publications_verified"],0)
  self.assertEqual(result["externally_acquired_archive_readbacks"],0)
  self.assertFalse(result["original_444_zip_observed"])
  self.assertEqual(result["accepted_witnesses"],0)
  self.assertFalse(result["recovery_authorized"])
  self.assertFalse(result["historical_repair_authorized"])
  self.assertEqual(len(result["unresolved_evidence_gaps"]),5)
  return result
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_539_REPLAY_HOLD")
 def test_02_local_mirror(self):self.check(self.append(),"LOCAL_PUBLICATION_CUSTODY_UNPROVEN_HOLD")
 def test_03_highwater(self):self.assertEqual(self.append()["retained_highwater"],1)
 def test_04_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_539_REPLAY_HOLD")
 def test_05_new_epoch(self):
  self.append();self.check(self.append(epoch=2),"LOCAL_PUBLICATION_CUSTODY_UNPROVEN_HOLD")
 def test_06_epoch_replay(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_539_CHALLENGE_HOLD")
 def test_07_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_539_CHALLENGE_HOLD")
 def test_08_nonce_replay(self):
  self.append();c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(claims=c),"REPLAYED_OR_ALIASED_539_CHALLENGE_HOLD")
 def test_09_duplicate_publisher(self):
  self.check(self.append(claims=[self.claim(),self.claim()]),"TWO_539_PUBLISHERS_REQUIRED_HOLD")
 def test_10_duplicate_publication_uri(self):
  c=self.pair();c[1]=self.claim(1,claimed_publication_uri=c[0].claimed_publication_uri)
  self.check(self.append(claims=c),"REPLAYED_OR_ALIASED_539_CHALLENGE_HOLD")
 def test_11_bad_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"bad")
  self.check(self.append(claims=c),"TWO_SIGNED_539_PUBLICATIONS_REQUIRED_HOLD")
 def test_12_bad_original_pin(self):
  c=self.pair();c[0]=self.claim(0,original_zip_pin=h(b"bad"))
  self.check(self.append(claims=c),"TWO_SIGNED_539_PUBLICATIONS_REQUIRED_HOLD")
 def test_13_bad_publisher_pin(self):
  c=self.pair();c[0]=self.claim(0,publisher_set_pin=h(b"bad"))
  self.check(self.append(claims=c),"TWO_SIGNED_539_PUBLICATIONS_REQUIRED_HOLD")
 def test_14_signed_parent_fork(self):
  c=self.pair();c[0]=self.claim(0,parent=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_539_PARENT_FORK_HOLD")
 def test_15_expected_head_required(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_head=None),"539_EXPECTED_HEAD_REQUIRED_HOLD")
 def test_16_stale_expected_head(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_head=ZERO),"STALE_539_EXPECTED_HEAD_HOLD")
 def test_17_wrong_source_sha(self):
  c=self.pair();c[0]=self.claim(0,source_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_539_EVIDENCE_FORK_HOLD")
 def test_18_wrong_source_count(self):
  c=self.pair();c[0]=self.claim(0,source_count=3)
  self.check(self.append(claims=c),"SIGNED_539_EVIDENCE_FORK_HOLD")
 def test_19_wrong_prefix(self):
  c=self.pair();c[0]=self.claim(0,checkpoint_digest=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_539_PREFIX_FORK_HOLD")
 def test_20_wrong_publication_sha(self):
  c=self.pair();c[0]=self.claim(0,publication_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_539_EVIDENCE_FORK_HOLD")
 def test_21_wrong_enrollment_sha(self):
  c=self.pair();c[0]=self.claim(0,witness_enrollment_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_539_EVIDENCE_FORK_HOLD")
 def test_22_wrong_archive_sha(self):
  c=self.pair();c[0]=self.claim(0,archive_readback_sha256=h(b"bad"))
  self.check(self.append(claims=c),"SIGNED_539_EVIDENCE_FORK_HOLD")
 def test_23_publication_dispute(self):
  i=self.inputs(publications=[self.publication,b"DIFFERENT LOCAL PUBLICATION"])
  self.check(self.append(inputs=i),"RETAINED_539_DISPUTE_HOLD")
 def test_24_enrollment_dispute(self):
  i=self.inputs(enrollments=[self.enrollment,b"DIFFERENT LOCAL ENROLLMENT"])
  self.check(self.append(inputs=i),"RETAINED_539_DISPUTE_HOLD")
 def test_25_archive_dispute(self):
  i=self.inputs(archives=[self.archive,b"DIFFERENT LOCAL ARCHIVE"])
  self.check(self.append(inputs=i),"RETAINED_539_DISPUTE_HOLD")
 def test_26_dispute_survives_restart(self):
  self.append(inputs=self.inputs(publications=[self.publication,b"OTHER PUBLICATION"]))
  self.check(self.open().inspect(),"RETAINED_539_DISPUTE_HOLD")
 def test_27_dispute_survives_mirror(self):
  self.append(inputs=self.inputs(archives=[self.archive,b"OTHER ARCHIVE"]))
  self.append(epoch=2);self.check(self.reg.inspect(),"RETAINED_539_DISPUTE_HOLD")
 def test_28_source_growth(self):
  self.append();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.append(epoch=2),"LOCAL_PUBLICATION_CUSTODY_UNPROVEN_HOLD")
 def test_29_source_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.append();i=self.inputs(sources=[old,old])
  self.check(self.append(claims=self.pair(2,i),inputs=i),"539_HISTORICAL_SOURCE_ROLLBACK_HOLD")
 def test_30_corrupt_source(self):
  i=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=i),"INVALID_SIGNED_538_ANCESTRY_HOLD")
 def test_31_missing_evidence(self):
  i=list(self.inputs());i[3]=[self.archive]
  self.check(self.reg.consume(self.pair(),*i,expected_head=ZERO),"TWO_EXACT_539_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_32_torn_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_539_JOURNAL_HOLD")
 def test_33_bad_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_539_JOURNAL_HOLD")
 def test_34_digest_tamper(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"bad")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"539_DIGEST_FORK_HOLD")
 def test_35_no_historical_repair(self):
  c=self.pair();i=self.inputs();self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(c,*i,expected_head=ZERO),"CORRUPTED_539_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),old)
 def test_36_missing_storage(self):
  r=PublicationLedger(self.path.parent/"missing"/"ledger",self.publishers,self.f.reg.witnesses,
   original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"539_STORAGE_OR_INPUT_HOLD")
 def test_37_cloned_publisher_key(self):
  p=dataclasses.replace(self.publishers[1],public_key=self.publishers[0].public_key,enrollment_sha256="")
  p=dataclasses.replace(p,enrollment_sha256=p.enrollment())
  with self.assertRaises(ValueError):
   PublicationLedger(self.path,[self.publishers[0],p],self.f.reg.witnesses,
    original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
 def test_38_two_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  c=self.pair();inputs=self.inputs();head=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,c,inputs,head,q))
  b=ctx.Process(target=race,args=(self.reg,c,inputs,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"LOCAL_PUBLICATION_CUSTODY_UNPROVEN_HOLD","STALE_539_EXPECTED_HEAD_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
