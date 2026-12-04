import dataclasses,hashlib,json,multiprocessing,sys,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID,ExtendedKeyUsageOID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"527"))
import test_tls527 as predecessor
from pki528 import Acquisition,AcquisitionLedger,CertificateEvidence,history,canonical,ZERO,Quarantine
def h(x):return hashlib.sha256(x).hexdigest()
def certificates(host="fixture.example",expired=False):
 root_key=ec.generate_private_key(ec.SECP256R1())
 root_name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"LOCAL UNTRUSTED ROOT")])
 start=datetime(2025,1,1,tzinfo=timezone.utc)
 stop=datetime(2026,1,1,tzinfo=timezone.utc) if expired else datetime(2035,1,1,tzinfo=timezone.utc)
 root=(x509.CertificateBuilder().subject_name(root_name).issuer_name(root_name)
  .public_key(root_key.public_key()).serial_number(x509.random_serial_number())
  .not_valid_before(start).not_valid_after(datetime(2036,1,1,tzinfo=timezone.utc))
  .add_extension(x509.BasicConstraints(ca=True,path_length=0),critical=True)
  .add_extension(x509.SubjectKeyIdentifier.from_public_key(root_key.public_key()),critical=False)
  .add_extension(x509.KeyUsage(digital_signature=True,key_encipherment=False,
    content_commitment=False,data_encipherment=False,key_agreement=False,
    key_cert_sign=True,crl_sign=True,encipher_only=False,decipher_only=False),critical=True)
  .sign(root_key,hashes.SHA256()))
 key=ec.generate_private_key(ec.SECP256R1())
 leaf=(x509.CertificateBuilder()
  .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,host)]))
  .issuer_name(root_name).public_key(key.public_key())
  .serial_number(x509.random_serial_number()).not_valid_before(start)
  .not_valid_after(stop)
  .add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
  .add_extension(x509.SubjectAlternativeName([x509.DNSName(host)]),critical=False)
  .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(root_key.public_key()),critical=False)
  .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()),critical=False)
  .add_extension(x509.KeyUsage(digital_signature=True,key_encipherment=True,
   content_commitment=False,data_encipherment=False,key_agreement=False,
   key_cert_sign=False,crl_sign=False,encipher_only=False,decipher_only=False),critical=True)
  .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),critical=False)
  .sign(root_key,hashes.SHA256()))
 return leaf.public_bytes(serialization.Encoding.PEM),root.public_bytes(serialization.Encoding.PEM)
def race(reg,claims,sources,bodies,evidence,tip,q):
 q.put(reg.submit(claims,sources,bodies,evidence,expected_tip=tip)["classification"])
class PKITests(unittest.TestCase):
 def setUp(self):
  p=predecessor.TLS527Tests("test_01_empty")
  p.setUp();self.addCleanup(p.doCleanups)
  self.p=p;p.append();self.source=p.path.read_bytes()
  self.leaf,self.root=certificates()
  self.cert=CertificateEvidence("fixture.example",self.leaf,self.root,"2026-12-04T12:00:00+00:00")
  self.payload=b"LOCALLY INJECTED 528 ACQUISITION, NOT A NETWORK FETCH"
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  self.path=Path(temp.name)/"pki528.jsonl";self.reg=self.open()
 def open(self):
  return AcquisitionLedger(self.path,self.p.p.f.f.operators,
   original_zip_claim=self.p.reg.original,frozen_sha256=self.p.reg.frozen)
 def inputs(self,sources=None,bodies=None,evidence=None):
  return ([self.source,self.source] if sources is None else sources,
   [self.payload,self.payload] if bodies is None else bodies,
   [self.cert,self.cert] if evidence is None else evidence)
 def claim(self,i=0,epoch=1,source=None,body=None,cert=None,**changes):
  if source is None:source=self.source
  if body is None:body=self.payload
  if cert is None:cert=self.cert
  sh,n,tip,disputes=history(source,self.reg.ops,self.reg.original,self.reg.frozen)
  leaf,root=cert.verify()
  a=Acquisition(self.reg.ops[i].identity,"https://fixture.example/operator-"+str(i),
    "nonce-"+str(i)+"-"+str(epoch)+"-abcdefghijklmnopqrst",epoch,
    self.reg.inspect()["tip"],sh,n,tip,disputes,h(body),len(body),leaf,root,
    h(b"unverified off-host highwater"),self.reg.original,self.reg.frozen,b"")
  a=dataclasses.replace(a,**changes)
  return dataclasses.replace(a,signature=self.p.p.f.f.keys[i].sign(canonical(a.payload())))
 def pair(self,epoch=1,inputs=None):
  if inputs is None:inputs=self.inputs()
  return [self.claim(i,epoch,*[x[i] for x in inputs]) for i in range(2)]
 def append(self,claims=None,inputs=None,epoch=1):
  if inputs is None:inputs=self.inputs()
  if claims is None:claims=self.pair(epoch,inputs)
  return self.reg.submit(claims,*inputs,expected_tip=self.reg.inspect()["tip"])
 def check(self,r,code):
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD")
  self.assertEqual(r["live_network_acquisitions"],0)
  self.assertFalse(r["independently_trusted_cert_path"])
  self.assertFalse(r["offhost_retention_verified"])
  self.assertFalse(r["original_444_zip_observed"])
  self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["recovery_authorized"])
  self.assertFalse(r["historical_repair_authorized"])
  self.assertEqual(len(r["unresolved_evidence_gaps"]),5)
  return r
 def test_01_empty(self):self.check(self.reg.inspect(),"LOCAL_528_REPLAY_HOLD")
 def test_02_valid_local_ca_remains_hold(self):
  self.assertEqual(self.check(self.append(),"CALLER_TRUSTED_PKI_MIRROR_NO_EXTERNAL_CUSTODY_HOLD")["records"],1)
 def test_03_cert_path_verifies_under_local_root(self):
  self.assertEqual(self.cert.verify(),(h(self.leaf),h(self.root)))
 def test_04_restart(self):
  r=self.append();self.check(self.open().inspect(expected_tip=r["tip"]),"LOCAL_528_REPLAY_HOLD")
 def test_05_next_epoch(self):
  self.append();self.assertEqual(self.check(self.append(epoch=2),"CALLER_TRUSTED_PKI_MIRROR_NO_EXTERNAL_CUSTODY_HOLD")["consumed_challenges"],2)
 def test_06_repeat_epoch(self):
  self.append();self.check(self.append(),"REPLAYED_OR_ALIASED_528_CHALLENGE_HOLD")
 def test_07_lower_epoch(self):
  self.append(epoch=2);self.check(self.append(epoch=1),"REPLAYED_OR_ALIASED_528_CHALLENGE_HOLD")
 def test_08_repeat_nonce(self):
  self.append();c=self.pair(2);c[0]=self.claim(0,2,nonce=self.claim(0).nonce)
  self.check(self.append(c),"REPLAYED_OR_ALIASED_528_CHALLENGE_HOLD")
 def test_09_replay_after_restart(self):
  self.append();self.reg=self.open()
  self.check(self.append(),"REPLAYED_OR_ALIASED_528_CHALLENGE_HOLD")
 def test_10_duplicate_operator(self):
  self.check(self.append([self.claim(),self.claim()]),"TWO_528_OPERATORS_REQUIRED_HOLD")
 def test_11_duplicate_endpoint(self):
  c=self.pair();c[1]=self.claim(1,endpoint_claim=c[0].endpoint_claim)
  self.check(self.append(c),"REPLAYED_OR_ALIASED_528_CHALLENGE_HOLD")
 def test_12_forged_signature(self):
  c=self.pair();c[0]=dataclasses.replace(c[0],signature=b"bad")
  self.check(self.append(c),"TWO_SIGNED_528_CLAIMS_REQUIRED_HOLD")
 def test_13_wrong_original_zip_claim(self):
  c=self.pair();c[0]=self.claim(0,original_zip_claim=h(b"wrong"))
  self.check(self.append(c),"TWO_SIGNED_528_CLAIMS_REQUIRED_HOLD")
 def test_14_wrong_frozen_pin(self):
  c=self.pair();c[0]=self.claim(0,frozen_sha256=h(b"wrong"))
  self.check(self.append(c),"TWO_SIGNED_528_CLAIMS_REQUIRED_HOLD")
 def test_15_wrong_parent(self):
  c=self.pair();c[0]=self.claim(0,prior_tip=h(b"wrong"))
  self.check(self.append(c),"SIGNED_528_PARENT_FORK_HOLD")
 def test_16_missing_expected_tip(self):
  self.check(self.reg.submit(self.pair(),*self.inputs(),expected_tip=None),
    "EXPECTED_528_TIP_REQUIRED_HOLD")
 def test_17_stale_expected_tip(self):
  self.append();self.check(self.reg.submit(self.pair(2),*self.inputs(),expected_tip=ZERO),
    "STALE_528_EXPECTED_TIP_HOLD")
 def test_18_source_digest_substitution(self):
  c=self.pair();c[0]=self.claim(0,source_sha256=h(b"bad"))
  self.check(self.append(c),"SIGNED_528_SOURCE_OR_CERT_FORK_HOLD")
 def test_19_source_count_substitution(self):
  c=self.pair();c[0]=self.claim(0,source_count=3)
  self.check(self.append(c),"SIGNED_528_SOURCE_OR_CERT_FORK_HOLD")
 def test_20_source_tip_substitution(self):
  c=self.pair();c[0]=self.claim(0,source_tip=h(b"bad"))
  self.check(self.append(c),"SIGNED_528_SOURCE_OR_CERT_FORK_HOLD")
 def test_21_source_dispute_substitution(self):
  c=self.pair();c[0]=self.claim(0,source_disputes=4)
  self.check(self.append(c),"SIGNED_528_SOURCE_OR_CERT_FORK_HOLD")
 def test_22_payload_digest_substitution(self):
  c=self.pair();c[0]=self.claim(0,payload_sha256=h(b"bad"))
  self.check(self.append(c),"SIGNED_528_SOURCE_OR_CERT_FORK_HOLD")
 def test_23_payload_length_substitution(self):
  c=self.pair();c[0]=self.claim(0,payload_length=1)
  self.check(self.append(c),"SIGNED_528_SOURCE_OR_CERT_FORK_HOLD")
 def test_24_leaf_digest_substitution(self):
  c=self.pair();c[0]=self.claim(0,leaf_sha256=h(b"bad"))
  self.check(self.append(c),"SIGNED_528_SOURCE_OR_CERT_FORK_HOLD")
 def test_25_root_digest_substitution(self):
  c=self.pair();c[0]=self.claim(0,root_sha256=h(b"bad"))
  self.check(self.append(c),"SIGNED_528_SOURCE_OR_CERT_FORK_HOLD")
 def test_26_wrong_certificate_hostname(self):
  cert=dataclasses.replace(self.cert,hostname="other.example")
  self.check(self.append(claims=self.pair(),inputs=self.inputs(evidence=[self.cert,cert])),
   "SIGNED_528_CERT_ENDPOINT_MISMATCH_HOLD")
 def test_27_missing_certificate_bytes(self):
  cert=dataclasses.replace(self.cert,leaf_pem=b"")
  self.check(self.append(claims=self.pair(),inputs=self.inputs(evidence=[self.cert,cert])),
   "INVALID_CERTIFICATE_INPUT_HOLD")
 def test_28_invalid_certificate_bytes(self):
  cert=dataclasses.replace(self.cert,leaf_pem=b"not a certificate")
  self.check(self.append(claims=self.pair(),inputs=self.inputs(evidence=[self.cert,cert])),
   "CERTIFICATE_PATH_OR_HOSTNAME_HOLD")
 def test_29_expired_certificate(self):
  leaf,root=certificates(expired=True)
  cert=CertificateEvidence("fixture.example",leaf,root,self.cert.acquired_at_utc)
  self.check(self.append(claims=self.pair(),inputs=self.inputs(evidence=[self.cert,cert])),
   "CERTIFICATE_PATH_OR_HOSTNAME_HOLD")
 def test_30_unknown_root(self):
  _,root=certificates()
  cert=dataclasses.replace(self.cert,root_pem=root)
  self.check(self.append(claims=self.pair(),inputs=self.inputs(evidence=[self.cert,cert])),
   "CERTIFICATE_PATH_OR_HOSTNAME_HOLD")
 def test_31_matching_source_divergent_payload(self):
  inputs=self.inputs(bodies=[self.payload,b"OTHER SYNTHETIC ACQUISITION"])
  r=self.check(self.append(inputs=inputs),"RETAINED_528_DISPUTE_HOLD")
  self.assertEqual(r["retained_disputes"],1)
 def test_32_divergent_highwater_claim(self):
  c=self.pair();c[0]=self.claim(0,claimed_external_highwater=h(b"other"))
  self.check(self.append(c),"RETAINED_528_DISPUTE_HOLD")
 def test_33_dispute_survives_restart(self):
  inputs=self.inputs(bodies=[self.payload,b"OTHER SYNTHETIC ACQUISITION"])
  self.append(inputs=inputs)
  self.check(self.open().inspect(),"RETAINED_528_DISPUTE_HOLD")
 def test_34_dispute_survives_later_match(self):
  inputs=self.inputs(bodies=[self.payload,b"OTHER SYNTHETIC ACQUISITION"])
  self.append(inputs=inputs);self.append(epoch=2)
  self.check(self.open().inspect(),"RETAINED_528_DISPUTE_HOLD")
 def test_35_corrupt_signed_source(self):
  inputs=self.inputs(sources=[self.source,b"bad\n"])
  self.check(self.append(claims=self.pair(),inputs=inputs),"INVALID_527_SIGNED_HISTORY_HOLD")
 def test_36_truncated_signed_source(self):
  inputs=self.inputs(sources=[self.source,self.source[:-1]])
  self.check(self.append(claims=self.pair(),inputs=inputs),"INVALID_527_SIGNED_HISTORY_HOLD")
 def test_37_missing_evidence_copy(self):
  inputs=list(self.inputs());inputs[1]=[self.payload]
  self.check(self.reg.submit(self.pair(),*inputs,expected_tip=ZERO),
   "TWO_528_EVIDENCE_COPIES_REQUIRED_HOLD")
 def test_38_truncated_journal(self):
  self.append();self.path.write_bytes(self.path.read_bytes()[:-1])
  self.check(self.open().inspect(),"TRUNCATED_528_JOURNAL_HOLD")
 def test_39_corrupt_journal(self):
  self.path.write_bytes(b"bad\n")
  self.check(self.open().inspect(),"CORRUPTED_528_JOURNAL_HOLD")
 def test_40_digest_mutation(self):
  self.append();row=json.loads(self.path.read_text());row["digest"]=h(b"altered")
  self.path.write_bytes(canonical(row)+b"\n")
  self.check(self.open().inspect(),"528_DIGEST_FORK_HOLD")
 def test_41_no_repair(self):
  self.path.write_bytes(b"bad\n");original=self.path.read_bytes()
  self.check(self.reg.submit(self.pair(),*self.inputs(),expected_tip=ZERO),
   "CORRUPTED_528_JOURNAL_HOLD")
  self.assertEqual(self.path.read_bytes(),original)
 def test_42_missing_storage(self):
  other=AcquisitionLedger(self.path.parent/"missing"/"receipt",self.p.p.f.f.operators,
   original_zip_claim=self.reg.original,frozen_sha256=self.reg.frozen)
  self.check(other.inspect(),"528_STORAGE_OR_INPUT_QUARANTINE_HOLD")
 def test_43_deterministic_reopen(self):
  self.append();self.assertEqual(self.open().inspect(),self.reg.inspect())
 def test_44_cross_process_single_challenge(self):
  ctx=multiprocessing.get_context("fork");q=ctx.Queue()
  claims=self.pair();inputs=self.inputs();head=self.reg.inspect()["tip"]
  a=ctx.Process(target=race,args=(self.reg,claims,*inputs,head,q))
  b=ctx.Process(target=race,args=(self.reg,claims,*inputs,head,q))
  a.start();b.start();a.join(10);b.join(10)
  self.assertEqual(a.exitcode,0);self.assertEqual(b.exitcode,0)
  self.assertEqual({q.get(timeout=3),q.get(timeout=3)},
   {"CALLER_TRUSTED_PKI_MIRROR_NO_EXTERNAL_CUSTODY_HOLD","STALE_528_EXPECTED_TIP_HOLD"})
  self.assertEqual(self.reg.inspect()["records"],1)
if __name__=="__main__":unittest.main()
