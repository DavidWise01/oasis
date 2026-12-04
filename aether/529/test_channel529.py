import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"528"))
import test_pki528 as predecessor
from channel529 import Channel,ChannelLedger,canonical,ZERO
def h(x):return hashlib.sha256(x).hexdigest()
def race(reg,claims,inputs,head,q):
 q.put(reg.consume(claims,*inputs,expected_head=head)["classification"])
class ChannelTests(unittest.TestCase):
 def setUp(self):
  p=predecessor.PKITests("test_01_empty");p.setUp();self.addCleanup(p.doCleanups)
  self.p=p;p.append();self.source=p.path.read_bytes()
  self.archive=b"OFFLINE ARCHIVE CANDIDATE, NOT ORIGINAL ZIP"
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.path=Path(tmp.name)/"channel.jsonl";self.reg=self.open()
 def open(self):
  return ChannelLedger(self.path,self.p.reg.ops,
   pinned_root_hashes={h(self.p.root)},original_zip_pin=self.p.reg.original,
   frozen_sha256=self.p.reg.frozen)
 def inputs(self,sources=None,archives=None,certificates=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.archive,self.archive] if archives is None else archives,
   [self.p.cert,self.p.cert] if certificates is None else certificates)
 def claim(self,i=0,epoch=1,source=None,archive=None,cert=None,**changes):
  if source is None:source=self.source
  if archive is None:archive=self.archive
  if cert is None:cert=self.p.cert
  from channel529 import history
  sha,n,tip,disputes=history(source,self.reg.ops,self.reg.original,self.reg.frozen)
  c=Channel(self.reg.ops[i].identity,"https://fixture.example/operator-"+str(i),
   "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
   self.reg.inspect()["head"],sha,n,tip,disputes,h(archive),len(archive),
   h(cert.root_pem),h(b"CLAIMED OFF-HOST HIGHWATER"),self.reg.original,self.reg.frozen,b"")
  c=dataclasses.replace(c,**changes)
  return dataclasses.replace(c,signature=self.p.p.p.f.f.keys[i].sign(canonical(c.payload())))
 def pair(self,epoch=1,inputs=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,*[v[i] for v in inputs]) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs)
  return self.reg.consume(claims,*inputs,expected_head=self.reg.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["real_network_connections"],0)
  self.assertFalse(r["independently_pinned_root_verified"])
  self.assertFalse(r["remote_retention_authenticated"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_529_REPLAY_HOLD")
 def test_02_pinned_local_root_still_hold(self):self.check(self.append(),"PINNED_LOCAL_CHANNEL_NO_INDEPENDENT_CUSTODY_HOLD")
 def test_03_restart(self):
  self.append();self.check(self.open().inspect(),"LOCAL_529_REPLAY_HOLD")
 def test_04_fresh_epoch(self):
  self.append();self.check(self.append(epoch=2),"PINNED_LOCAL_CHANNEL_NO_INDEPENDENT_CUSTODY_HOLD")
 def test_05_duplicate_epoch(self):
  self.append();self.check(self.append(),"529_REPLAYED_CHALLENGE_HOLD")
 def test_06_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"529_REPLAYED_CHALLENGE_HOLD")
 def test_07_reused_nonce(self):
  self.append();c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(c),"529_REPLAYED_CHALLENGE_HOLD")
 def test_08_duplicate_operator(self):
  self.check(self.append([self.claim(),self.claim()]),"529_OPERATOR_ALIAS_HOLD")
 def test_09_duplicate_endpoint(self):
  c=self.pair();c[1]=self.claim(1,endpoint=c[0].endpoint)
  self.check(self.append(c),"529_REPLAYED_CHALLENGE_HOLD")
 def test_10_bad_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"bad")
  self.check(self.append(c),"TWO_SIGNED_529_CHANNELS_REQUIRED_HOLD")
 def test_11_wrong_archive_pin(self):
  c=self.pair();c[0]=self.claim(0,original_zip_pin=h(b"wrong"))
  self.check(self.append(c),"TWO_SIGNED_529_CHANNELS_REQUIRED_HOLD")
 def test_12_signed_parent_fork(self):
  c=self.pair();c[0]=self.claim(0,parent=h(b"wrong"))
  self.check(self.append(c),"529_SIGNED_PARENT_FORK_HOLD")
 def test_13_stale_expected_head(self):
  self.append();self.check(self.reg.consume(self.pair(2),*self.inputs(),expected_head=ZERO),"STALE_529_HEAD_HOLD")
 def test_14_missing_expected_head(self):
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_head=None),"529_EXPECTED_HEAD_REQUIRED_HOLD")
 def test_15_wrong_source_digest(self):
  c=self.pair();c[0]=self.claim(0,source_sha256=h(b"wrong"))
  self.check(self.append(c),"529_SIGNED_EVIDENCE_FORK_HOLD")
 def test_16_wrong_source_count(self):
  c=self.pair();c[0]=self.claim(0,source_count=3)
  self.check(self.append(c),"529_SIGNED_EVIDENCE_FORK_HOLD")
 def test_17_wrong_archive_digest(self):
  c=self.pair();c[0]=self.claim(0,archive_sha256=h(b"wrong"))
  self.check(self.append(c),"529_SIGNED_EVIDENCE_FORK_HOLD")
 def test_18_wrong_archive_length(self):
  c=self.pair();c[0]=self.claim(0,archive_length=1)
  self.check(self.append(c),"529_SIGNED_EVIDENCE_FORK_HOLD")
 def test_19_signed_root_not_allowlisted(self):
  c=self.pair();c[0]=self.claim(0,tls_root_sha256=h(b"wrong"))
  self.check(self.append(c),"TWO_SIGNED_529_CHANNELS_REQUIRED_HOLD")
 def test_20_untrusted_root_rejected(self):
  from pki528 import CertificateEvidence
  leaf,root=predecessor.certificates()
  bad=CertificateEvidence("fixture.example",leaf,root,self.p.cert.acquired_at_utc)
  inputs=self.inputs(certificates=[self.p.cert,bad])
  self.check(self.append(claims=self.pair(),inputs=inputs),"529_ROOT_NOT_PINNED_HOLD")
 def test_21_endpoint_hostname_fork(self):
  from pki528 import CertificateEvidence
  bad=dataclasses.replace(self.p.cert,hostname="other.example")
  self.check(self.append(claims=self.pair(),inputs=self.inputs(certificates=[self.p.cert,bad])),
   "529_CERT_HOSTNAME_FORK_HOLD")
 def test_22_source_corruption(self):
  self.check(self.append(claims=self.pair(),inputs=self.inputs(sources=[self.source,b"bad\n"])),
   "INVALID_527_SIGNED_HISTORY_HOLD")
 def test_23_missing_archive_copy(self):
  inputs=list(self.inputs());inputs[1]=[self.archive]
  self.check(self.reg.consume(self.pair(),*inputs,expected_head=ZERO),"TWO_EXACT_529_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_24_differing_archive_bytes(self):
  inputs=self.inputs(archives=[self.archive,b"DIFFERENT OFFLINE ARCHIVE"])
  self.check(self.append(inputs=inputs),"RETAINED_529_DISPUTE_HOLD")
 def test_25_claimed_retention_disagreement(self):
  c=self.pair();c[0]=self.claim(0,claimed_retention_tip=h(b"other"))
  self.check(self.append(c),"RETAINED_529_DISPUTE_HOLD")
 def test_26_dispute_restart(self):
  c=self.pair();c[0]=self.claim(0,claimed_retention_tip=h(b"other"))
  self.append(c);self.check(self.open().inspect(),"RETAINED_529_DISPUTE_HOLD")
 def test_27_dispute_not_repaired(self):
  c=self.pair();c[0]=self.claim(0,claimed_retention_tip=h(b"other"))
  self.append(c);self.append(epoch=2)
  self.check(self.reg.inspect(),"RETAINED_529_DISPUTE_HOLD")
 def test_28_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_529_JOURNAL_HOLD")
 def test_29_corrupted_journal(self):
  self.path.write_bytes(b"bad\n");self.check(self.open().inspect(),"CORRUPTED_529_JOURNAL_HOLD")
 def test_30_digest_fork(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h(b"other")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"529_DIGEST_FORK_HOLD")
 def test_31_do_not_repair(self):
  self.path.write_bytes(b"bad\n");old=self.path.read_bytes()
  self.check(self.reg.consume(self.pair(),*self.inputs(),expected_head=ZERO),"CORRUPTED_529_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),old)
 def test_32_missing_storage(self):
  r=ChannelLedger(self.path.parent/"missing"/"journal",self.reg.ops,
   pinned_root_hashes={h(self.p.root)},original_zip_pin=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(r.inspect(),"529_STORAGE_OR_INPUT_HOLD")
 def test_33_deterministic_restart(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_34_cross_process_single_use(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  claims=self.pair();inputs=self.inputs();tip=self.reg.inspect()["head"]
  a=ctx.Process(target=race,args=(self.reg,claims,inputs,tip,q))
  b=ctx.Process(target=race,args=(self.reg,claims,inputs,tip,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"PINNED_LOCAL_CHANNEL_NO_INDEPENDENT_CUSTODY_HOLD","STALE_529_HEAD_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
