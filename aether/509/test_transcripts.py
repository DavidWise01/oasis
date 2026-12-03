import dataclasses,hashlib,json,sys,tempfile,unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"508"))
import test_tls_boundary as base508
from tls_boundary import Endpoint
from transcripts import (Operator, Capture, SignedClaim, TranscriptLedger,
  synthetic_capture, tls_capture,Quarantine, canonical,digest,ZERO)
def h(x):return hashlib.sha256(x.encode()).hexdigest()
class TranscriptTests(unittest.TestCase):
 def setUp(self):
  p=base508.TLSBoundaryTests("test_01_empty");p.setUp();self.addCleanup(p.doCleanups)
  self.base=p;p.submit()
  self.source=p.path.read_bytes()
  self.endpoints=[dataclasses.replace(e,expected_sha256=hashlib.sha256(self.source).hexdigest()) for e in p.pins]
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/"tls-transcripts.jsonl"
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.operators=[]
  for i,key in enumerate(self.keys):
   o=Operator(p.pins[i].witness_id,"operator-"+str(i),"key-"+str(i),
      key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.operators.append(dataclasses.replace(o,enrollment_sha256=o.enrollment()))
  self.ledger=self.open()
 def open(self):return TranscriptLedger(self.path,self.operators,
   original_zip_sha256=self.base.f.fixture.original,
   frozen_head_sha256=self.base.f.fixture.frozen)
 def captures(self,endpoints=None,bodies=None,certs=None):
  if endpoints is None:endpoints=self.endpoints
  if bodies is None:bodies=[self.source,self.source]
  if certs is None:certs=[b"shared synthetic certificate",b"shared synthetic certificate"]
  return [synthetic_capture(endpoints[i],bodies[i],certs[i]) for i in range(2)]
 def claims(self,captures=None,epoch=1,**changes):
  if captures is None:captures=self.captures()
  from tls_boundary import scan_journal
  n,tip,_,_=scan_journal(self.source)
  out=[]
  for i,capture in enumerate(captures):
   op=self.operators[i]
   claim=SignedClaim(op.identity,op.key_id,
    "epoch-"+str(i)+"-"+str(epoch)+"-abcdefg",
    "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",
    self.base.f.fixture.original,self.base.f.fixture.frozen,tip,n,
    digest(capture.payload()),b"")
   if i==0 and changes:claim=dataclasses.replace(claim,**changes)
   out.append(dataclasses.replace(claim,signature=self.keys[i].sign(canonical(claim.payload()))))
  return out
 def append(self,claims=None,captures=None,endpoints=None,source=None,epoch=1):
  if endpoints is None:endpoints=self.endpoints
  if captures is None:captures=self.captures(endpoints)
  if claims is None:claims=self.claims(captures,epoch)
  if source is None:source=self.source
  return self.ledger.append(claims,captures,endpoints,source,
      expected_head=self.ledger.inspect()["head"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["operator_independence_verified"])
  self.assertFalse(r["historical_external_retention_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.ledger.inspect(),"LOCAL_TRANSCRIPT_REPLAY_HOLD")
 def test_02_matching_fixture_captures(self):
  r=self.check(self.append(),"SYNTHETIC_TRANSCRIPT_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["records"],1)
 def test_03_restart(self):
  r=self.append()
  self.check(self.open().inspect(expected_head=r["head"]),"LOCAL_TRANSCRIPT_REPLAY_HOLD")
 def test_04_two_epochs(self):
  self.append()
  r=self.check(self.append(epoch=2),"SYNTHETIC_TRANSCRIPT_PARITY_CUSTODY_UNPROVEN_HOLD")
  self.assertEqual(r["records"],2)
 def test_05_replay_epoch(self):
  self.append()
  self.check(self.append(),"CONSUMED_SIGNED_TRANSCRIPT_HOLD")
 def test_06_nonce_replay_new_epoch(self):
  self.append()
  c=self.claims(epoch=2)
  c[0]=dataclasses.replace(c[0],nonce=self.claims()[0].nonce)
  c[0]=dataclasses.replace(c[0],signature=self.keys[0].sign(canonical(c[0].payload())))
  self.check(self.append(c),"CONSUMED_SIGNED_TRANSCRIPT_HOLD")
 def test_07_replay_after_restart(self):
  self.append()
  other=self.open()
  self.check(other.append(self.claims(),self.captures(),self.endpoints,
      self.source,expected_head=other.inspect()["head"]),"CONSUMED_SIGNED_TRANSCRIPT_HOLD")
 def test_08_forged_signature(self):
  c=self.claims();c[0]=dataclasses.replace(c[0],signature=b"invalid")
  self.check(self.append(c),"TWO_VALID_SIGNED_TRANSCRIPTS_REQUIRED_HOLD")
 def test_09_original_sha_substitution(self):
  self.check(self.append(self.claims(original_zip_sha256=h("substitute"))),
     "TWO_VALID_SIGNED_TRANSCRIPTS_REQUIRED_HOLD")
 def test_10_frozen_head_substitution(self):
  self.check(self.append(self.claims(frozen_head_sha256=h("substitute"))),
     "TWO_VALID_SIGNED_TRANSCRIPTS_REQUIRED_HOLD")
 def test_11_signed_capture_digest_substitution(self):
  self.check(self.append(self.claims(transcript_sha256=h("wrong"))),
    "SIGNED_TRANSCRIPT_DIGEST_FORK_HOLD")
 def test_12_certificate_digest_is_bound(self):
  captures=self.captures()
  c=self.claims(captures)
  captures[0]=dataclasses.replace(captures[0],certificate_sha256=h("forged"))
  self.check(self.append(c,captures),"SIGNED_TRANSCRIPT_DIGEST_FORK_HOLD")
 def test_13_two_different_tls_certificates_can_attest_same_bytes(self):
  captures=self.captures(certs=[b"cert-A",b"cert-B"])
  self.check(self.append(self.claims(captures),captures),
    "SYNTHETIC_TRANSCRIPT_PARITY_CUSTODY_UNPROVEN_HOLD")
 def test_14_same_admin_claim_refused(self):
  operators=self.operators
  other=dataclasses.replace(operators[1],claimed_administrator=operators[0].claimed_administrator,enrollment_sha256="")
  other=dataclasses.replace(other,enrollment_sha256=other.enrollment())
  ledger=TranscriptLedger(self.path,[operators[0],other],
   original_zip_sha256=self.base.f.fixture.original,
   frozen_head_sha256=self.base.f.fixture.frozen)
  self.check(ledger.append(self.claims(),self.captures(),self.endpoints,
     self.source,expected_head=ZERO),"COMMON_OPERATOR_CONTROL_CLAIM_HOLD")
 def test_15_mirrored_hostnames_denied(self):
  e=[self.endpoints[0],dataclasses.replace(self.endpoints[1],hostname=self.endpoints[0].hostname)]
  self.check(self.append(endpoints=e),"ENDPOINT_OR_OPERATOR_ALIAS_HOLD")
 def test_16_operator_alias_denied(self):
  e=[self.endpoints[0],dataclasses.replace(self.endpoints[1],witness_id=self.endpoints[0].witness_id)]
  self.check(self.append(endpoints=e),"ENDPOINT_OR_OPERATOR_ALIAS_HOLD")
 def test_17_capture_host_substitution(self):
  caps=self.captures()
  caps[0]=dataclasses.replace(caps[0],hostname="wrong.example")
  self.check(self.append(captures=caps),"ENDPOINT_HOST_OR_PATH_FORK_HOLD")
 def test_18_untrusted_http_redirect(self):
  caps=self.captures()
  caps[0]=dataclasses.replace(caps[0],redirect=True)
  self.check(self.append(captures=caps),"UNTRUSTED_TLS_TRANSCRIPT_METADATA_HOLD")
 def test_19_wrong_pinned_content_digest(self):
  e=[dataclasses.replace(self.endpoints[0],expected_sha256=h("incorrect")),self.endpoints[1]]
  self.check(self.append(endpoints=e),"UNTRUSTED_TLS_TRANSCRIPT_METADATA_HOLD")
 def test_20_historical_acquisition_tip_substitution(self):
  self.check(self.append(self.claims(acquisition_tip=h("different"))),
   "ORIGINAL_ACQUISITION_ANCESTRY_FORK_HOLD")
 def test_21_corrupt_acquisition_bytes(self):
  self.check(self.append(source=b"invalid\n"),"INVALID_ACQUISITION_HISTORY_HOLD")
 def test_22_valid_competing_content_fork(self):
  bodies=[self.source,b"different captured bytes"]
  e=[self.endpoints[0],dataclasses.replace(self.endpoints[1],expected_sha256=hashlib.sha256(bodies[1]).hexdigest())]
  caps=self.captures(e,bodies)
  r=self.check(self.append(self.claims(caps),caps,e),"RETAINED_TRANSCRIPT_FORK_HOLD")
  self.assertEqual(r["historical_forks"],1)
 def test_23_fork_survives_restart(self):
  bodies=[self.source,b"different captured bytes"]
  e=[self.endpoints[0],dataclasses.replace(self.endpoints[1],expected_sha256=hashlib.sha256(bodies[1]).hexdigest())]
  caps=self.captures(e,bodies)
  self.append(self.claims(caps),caps,e)
  self.check(self.open().inspect(),"RETAINED_TRANSCRIPT_FORK_HOLD")
 def test_24_later_parity_retains_fork(self):
  bodies=[self.source,b"different captured bytes"]
  e=[self.endpoints[0],dataclasses.replace(self.endpoints[1],expected_sha256=hashlib.sha256(bodies[1]).hexdigest())]
  caps=self.captures(e,bodies)
  self.append(self.claims(caps),caps,e)
  self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_TRANSCRIPT_FORK_HOLD")
 def test_25_local_head_fork(self):
  self.append()
  self.check(self.ledger.append(self.claims(epoch=2),self.captures(),
    self.endpoints,self.source,expected_head=ZERO),"EXPECTED_TRANSCRIPT_HEAD_FORK_HOLD")
 def test_26_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"INTERRUPTED_TRANSCRIPT_JOURNAL_HOLD")
 def test_27_corrupted_json(self):
  self.path.write_bytes(b"not-json\n")
  self.check(self.open().inspect(),"CORRUPTED_TRANSCRIPT_JOURNAL_HOLD")
 def test_28_modified_digest(self):
  self.append();r=json.loads(self.path.read_text());r["digest"]=h("tampered")
  self.path.write_bytes(canonical(r)+b"\n")
  self.check(self.open().inspect(),"TRANSCRIPT_DIGEST_FORK_HOLD")
 def test_29_no_auto_repair(self):
  self.path.write_bytes(b"corrupted\n");before=self.path.read_bytes()
  self.check(self.ledger.append(self.claims(),self.captures(),self.endpoints,
    self.source,expected_head=ZERO),"CORRUPTED_TRANSCRIPT_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),before)
 def test_30_missing_folder(self):
  other=TranscriptLedger(self.path.parent/"missing"/"journal",
    self.operators,original_zip_sha256=self.base.f.fixture.original,
    frozen_head_sha256=self.base.f.fixture.frozen)
  self.check(other.inspect(),"STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_31_reject_tls_endpoint_before_network(self):
  with self.assertRaises(Quarantine) as e:
   tls_capture(dataclasses.replace(self.endpoints[0],path="/has?query"),
     expected_cert_sha256="0"*64)
  self.assertEqual(e.exception.code,"INVALID_TLS_ENDPOINT_HOLD")
 def test_32_reject_bad_certificate_pin_before_network(self):
  with self.assertRaises(Quarantine) as e:
   tls_capture(self.endpoints[0],expected_cert_sha256="invalid")
  self.assertEqual(e.exception.code,"PINNED_CERTIFICATE_DIGEST_REQUIRED_HOLD")
 def test_33_invalid_timeout_no_network(self):
  with self.assertRaises(Quarantine) as e:
   tls_capture(self.endpoints[0],expected_cert_sha256="0"*64,timeout=0)
  self.assertEqual(e.exception.code,"INVALID_TIMEOUT_HOLD")
 def test_34_deterministic(self):
  self.append();self.assertEqual(self.open().inspect(),self.ledger.inspect())
if __name__=="__main__":unittest.main()
