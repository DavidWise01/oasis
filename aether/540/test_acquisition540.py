import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"539"))
import test_publication539 as predecessor
from acquisition540 import (AcquisitionLedger,Observation,acquire,immutable_url,source_state,
 checkpoint_at,canonical,ZERO,Quarantine,HOST,_path)
def h(b):return hashlib.sha256(b).hexdigest()
COMMIT="12d09006176c64a4d5093d78edce98486d1bc346"
URL_A=immutable_url("DavidWise01","oasis",COMMIT,"aether/539/README.md")
URL_B=immutable_url("DavidWise01","oasis",COMMIT,"aether/539/publication539.py")
class Sock:
 def getpeercert(self,binary_form=False):return b"TEST CERTIFICATE DER"
 def version(self):return "TLSv1.3"
class Response:
 status=200
 def __init__(self,data=b"EXACT BOUNDED SOURCE",status=200,encoding="identity",length=None):
  self.data=data;self.status=status;self.encoding=encoding;self.length=length
 def getheader(self,key,default=None):
  if key=="Content-Encoding":return self.encoding
  if key=="Content-Length":return str(self.length) if self.length is not None else default
  return default
 def read(self,n):return self.data[:n]
class Conn:
 def __init__(self,data=b"EXACT BOUNDED SOURCE",status=200,encoding="identity",length=None):
  self.sock=Sock();self.data=data;self.status=status;self.encoding=encoding;self.length=length
 def connect(self):pass
 def request(self,*args,**kwargs):pass
 def getresponse(self):return Response(self.data,self.status,self.encoding,self.length)
 def close(self):pass
def race(reg,source,observations,nonce,count,head,q):
 q.put(reg.consume(source,observations,nonce,count,expected_head=head)["classification"])
class Acquisition540Tests(unittest.TestCase):
 def setUp(self):
  f=predecessor.Publication539Tests("test_01_empty");f.setUp();self.addCleanup(f.doCleanups)
  self.f=f;f.append();self.source=f.path.read_bytes()
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"acquisitions.jsonl";self.reg=self.open()
  self.obs=[Observation(URL_A,h(b"EXACT BOUNDED SOURCE"),20,h(b"TEST CERTIFICATE DER"),"TLSv1.3",200,True),
            Observation(URL_B,h(b"EXACT BOUNDED SOURCE"),20,h(b"TEST CERTIFICATE DER"),"TLSv1.3",200,True)]
 def open(self):
  return AcquisitionLedger(self.path,self.f.publishers,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
 def use(self,nonce="nonce-abcdefghijklmnopqrst-001",count=1,source=None,observations=None,head=None):
  return self.reg.consume(self.source if source is None else source,
   self.obs if observations is None else observations,nonce,count,
   expected_head=self.reg.inspect()["head"] if head is None else head)
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["historical_external_publications_verified"],0)
  self.assertEqual(r["independently_administered_enrollments"],0)
  self.assertFalse(r["externally_anchored_finality"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_540_REPLAY_HOLD")
 def test_02_bounded_immutable_url(self):
  self.assertEqual(_path(URL_A),"/DavidWise01/oasis/"+COMMIT+"/aether/539/README.md")
 def test_03_branch_alias_rejected(self):
  with self.assertRaises(Quarantine):_path(URL_A.replace(COMMIT,"main"))
 def test_04_invalid_scheme_rejected(self):
  with self.assertRaises(Quarantine):_path(URL_A.replace("https","http"))
 def test_05_redirect_origin_rejected(self):
  with self.assertRaises(Quarantine):_path("https://evil.example/"+URL_A)
 def test_06_query_rejected(self):
  with self.assertRaises(Quarantine):_path(URL_A+"?ref=main")
 def test_07_path_traversal_rejected(self):
  with self.assertRaises(Quarantine):immutable_url("DavidWise01","oasis",COMMIT,"../README.md")
 def test_08_tls_verified_simulation(self):
  with patch("acquisition540.http.client.HTTPSConnection",return_value=Conn()):
   o,data=acquire(URL_A,h(b"EXACT BOUNDED SOURCE"))
  self.assertEqual(data,b"EXACT BOUNDED SOURCE")
  self.assertEqual(o.body_sha256,h(data));self.assertTrue(o.transport_verified)
 def test_09_bad_digest_fails(self):
  with patch("acquisition540.http.client.HTTPSConnection",return_value=Conn()):
   with self.assertRaisesRegex(Quarantine,"540_PINNED_SOURCE_HASH_MISMATCH"):
    acquire(URL_A,h(b"not the right byte stream"))
 def test_10_http_redirect_fails(self):
  with patch("acquisition540.http.client.HTTPSConnection",return_value=Conn(status=302)):
   with self.assertRaisesRegex(Quarantine,"540_HTTP_NON_200"):
    acquire(URL_A,h(b"EXACT BOUNDED SOURCE"))
 def test_11_encoded_response_fails(self):
  with patch("acquisition540.http.client.HTTPSConnection",return_value=Conn(encoding="gzip")):
   with self.assertRaisesRegex(Quarantine,"540_ENCODED_RESPONSE"):
    acquire(URL_A,h(b"EXACT BOUNDED SOURCE"))
 def test_12_content_length_fork_fails(self):
  with patch("acquisition540.http.client.HTTPSConnection",return_value=Conn(length=999)):
   with self.assertRaisesRegex(Quarantine,"540_BODY_LENGTH_FORK"):
    acquire(URL_A,h(b"EXACT BOUNDED SOURCE"))
 def test_13_maximum_size_fails(self):
  with patch("acquisition540.http.client.HTTPSConnection",return_value=Conn(data=b"A"*40)):
   with self.assertRaisesRegex(Quarantine,"540_BODY_SIZE"):
    acquire(URL_A,h(b"A"*40),max_bytes=20)
 def test_14_no_unbounded_timeout(self):
  with self.assertRaises(Quarantine):acquire(URL_A,h(b"EXACT BOUNDED SOURCE"),timeout=999)
 def test_15_local_mirror_not_custody(self):
  self.check(self.use(),"TLS_SOURCE_READBACK_NOT_CUSTODY_HOLD")
 def test_16_persistent_restart(self):
  self.use();self.check(self.open().inspect(),"LOCAL_540_REPLAY_HOLD")
 def test_17_one_use_nonce(self):
  self.use();self.check(self.use(),"REPLAYED_540_NONCE_HOLD")
 def test_18_new_nonce(self):
  self.use();self.check(self.use("nonce-abcdefghijklmnopqrst-002"),"TLS_SOURCE_READBACK_NOT_CUSTODY_HOLD")
 def test_19_duplicate_url_fails(self):
  self.check(self.use(observations=[self.obs[0],self.obs[0]]),"540_DUPLICATE_ACQUISITION_URL_HOLD")
 def test_20_fake_unverified_transport_fails(self):
  other=dataclasses.replace(self.obs[0],transport_verified=False)
  self.check(self.use(observations=[other,self.obs[1]]),"540_UNAUTHENTICATED_TRANSPORT_CLAIM_HOLD")
 def test_21_bad_signed_539_source(self):
  self.check(self.use(source=b"bad\n"),"INVALID_SIGNED_539_ANCESTRY_HOLD")
 def test_22_bad_checkpoint_count(self):
  self.check(self.use(count=3),"INVALID_540_CHECKPOINT_COUNT_HOLD")
 def test_23_diff_observation_preserved(self):
  other=dataclasses.replace(self.obs[1],body_sha256=h(b"CHANGED RESPONSE"))
  self.check(self.use(observations=[self.obs[0],other]),"RETAINED_540_DISPUTE_HOLD")
 def test_24_dispute_after_restart_and_mirror(self):
  other=dataclasses.replace(self.obs[1],body_sha256=h(b"CHANGED RESPONSE"))
  self.use(observations=[self.obs[0],other])
  self.check(self.open().inspect(),"RETAINED_540_DISPUTE_HOLD")
  self.use("nonce-abcdefghijklmnopqrst-002")
  self.check(self.reg.inspect(),"RETAINED_540_DISPUTE_HOLD")
 def test_25_stale_head(self):
  self.use();self.check(self.use("nonce-abcdefghijklmnopqrst-002",head=ZERO),"STALE_540_HEAD_HOLD")
 def test_26_corrupt_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.reg.inspect(),"CORRUPTED_540_JOURNAL_HOLD")
 def test_27_truncated_journal(self):
  self.use();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.reg.inspect(),"TRUNCATED_540_JOURNAL_HOLD")
 def test_28_tampered_digest(self):
  self.use();r=json.loads(self.path.read_text());r["digest"]=h(b"evil")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.reg.inspect(),"540_DIGEST_FORK_HOLD")
 def test_29_historical_nonrepair(self):
  self.path.write_bytes(b"bad\n");original=self.path.read_bytes()
  self.check(self.use(),"CORRUPTED_540_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),original)
 def test_30_missing_storage(self):
  r=AcquisitionLedger(self.path.parent/"missing"/"journal",self.f.publishers,
   original_zip_pin=self.f.reg.original,frozen_sha256=self.f.reg.frozen)
  self.check(r.inspect(),"540_STORAGE_OR_INPUT_HOLD")
 def test_31_source_growth(self):
  self.use();self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.check(self.use("nonce-abcdefghijklmnopqrst-002",count=2),"TLS_SOURCE_READBACK_NOT_CUSTODY_HOLD")
 def test_32_source_rollback(self):
  old=self.source;self.f.append(epoch=2);self.source=self.f.path.read_bytes()
  self.use(count=2);self.check(self.use("nonce-abcdefghijklmnopqrst-002",source=old),"540_HISTORICAL_SOURCE_ROLLBACK_HOLD")
 def test_33_two_process_one_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  nonce="nonce-abcdefghijklmnopqrst-003";head=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,self.source,self.obs,nonce,1,head,q))
  b=ctx.Process(target=race,args=(self.reg,self.source,self.obs,nonce,1,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"TLS_SOURCE_READBACK_NOT_CUSTODY_HOLD","STALE_540_HEAD_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
