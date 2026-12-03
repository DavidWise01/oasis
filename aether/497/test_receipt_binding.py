import dataclasses,hashlib,io,unittest,zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from receipt_binding import Enrollment,Receipt,Readback,canonical,qualify

def h(x):return hashlib.sha256(x.encode()).hexdigest()
FROZEN=h("frozen historical anchor")
class ReceiptBinding(unittest.TestCase):
 def setUp(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("original.txt","offline fixture archive")
  self.data=b.getvalue();self.original=hashlib.sha256(self.data).hexdigest()
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.enrollments=[]
  self.challenges={}
  for i,key in enumerate(self.keys):
   e=Enrollment("keeper-"+str(i),"archive-"+str(i)+".example","key-"+str(i),
      key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.enrollments.append(dataclasses.replace(e,enrollment_sha256=e.digest()))
   self.challenges[e.custodian]=("session-"+str(i)+"-123456789",
      "nonce-"+str(i)+"-abcdefghijklmnopqrst")
 def signed(self,e,session,nonce,**changed):
  i=int(e.custodian[-1])
  r=Receipt(e.custodian,e.host,e.key_id,15633242795,self.original,len(self.data),
     FROZEN,session,nonce,"8.8.8.8" if i==0 else "1.1.1.1",True,b"")
  r=dataclasses.replace(r,**changed)
  return dataclasses.replace(r,signature=self.keys[i].sign(canonical(r.payload())))
 def acquire(self,e,session,nonce):
  return Readback(self.data,self.signed(e,session,nonce),
      "8.8.8.8" if e.custodian=="keeper-0" else "1.1.1.1",True,False,False)
 def check(self,expected="SIGNED_BYTE_RECEIPTS_CUSTODY_UNPROVEN_HOLD",
           enrollments=None,challenges=None,acquire=None,**kw):
  params=dict(artifact_id=15633242795,original_zip_sha256=self.original,
      frozen_checkpoint=FROZEN);params.update(kw)
  r=qualify(self.enrollments if enrollments is None else enrollments,
    self.challenges if challenges is None else challenges,
    self.acquire if acquire is None else acquire,**params)
  self.assertEqual(r["classification"],expected)
  self.assertEqual(r["authority"],"HOLD");self.assertEqual(r["accepted_witnesses"],0)
  for name in ("live_socket_observed","real_original_zip_observed",
     "independent_custody_verified","externally_retained_checkpoint_verified",
     "recovery_authorized","historical_repair_authorized"):
   self.assertFalse(r[name])
  return r
 def modify(self,**kw):
  def acquisition(e,s,n):return dataclasses.replace(self.acquire(e,s,n),**kw)
  return acquisition
 def test_01_valid_two_custodian_fixture(self):
  r=self.check();self.assertEqual(r["signed_readbacks_verified"],2)
 def test_02_deterministic_checkpoint(self):
  self.assertEqual(self.check()["readback_checkpoint"],self.check()["readback_checkpoint"])
 def test_03_prior_checkpoint_match(self):
  prior=self.check()["readback_checkpoint"];self.check(prior_observed_checkpoint=prior)
 def test_04_prior_checkpoint_fork(self):
  self.check("PRIOR_ACQUISITION_CHECKPOINT_FORK_HOLD",prior_observed_checkpoint=h("wrong"))
 def test_05_missing_second_custodian(self):
  self.check("TWO_CUSTODIANS_REQUIRED_HOLD",enrollments=self.enrollments[:1])
 def test_06_cloned_signer(self):
  e=dataclasses.replace(self.enrollments[1],public_key=self.enrollments[0].public_key,enrollment_sha256="")
  e=dataclasses.replace(e,enrollment_sha256=e.digest())
  self.check("CLONED_CUSTODIAN_OR_KEY_HOLD",enrollments=[self.enrollments[0],e])
 def test_07_invalid_enrollment(self):
  e=dataclasses.replace(self.enrollments[0],enrollment_sha256=h("substituted"))
  self.check("INVALID_ENROLLMENT_HOLD",enrollments=[e,self.enrollments[1]])
 def test_08_duplicate_nonce(self):
  c=dict(self.challenges);c["keeper-1"]=(c["keeper-1"][0],c["keeper-0"][1])
  self.check("MISSING_OR_REPLAYED_CHALLENGES_HOLD",challenges=c)
 def test_09_missing_challenge(self):
  self.check("MISSING_OR_REPLAYED_CHALLENGES_HOLD",challenges={"keeper-0":self.challenges["keeper-0"]})
 def test_10_unconfigured_acquisition(self):
  self.check("ACQUISITION_NOT_CONFIGURED_HOLD",acquire="unconfigured")
 def test_11_interrupted_acquisition(self):
  def bad(*_):raise TimeoutError("no receipt")
  self.check("ACQUISITION_INTERRUPTED_HOLD",acquire=bad)
 def test_12_redirect_denied(self):
  self.check("TLS_OR_REDIRECT_REFUSAL_HOLD",acquire=self.modify(redirected=True))
 def test_13_proxy_denied(self):
  self.check("TLS_OR_REDIRECT_REFUSAL_HOLD",acquire=self.modify(proxy_used=True))
 def test_14_unverified_tls_denied(self):
  self.check("TLS_OR_REDIRECT_REFUSAL_HOLD",acquire=self.modify(tls_hostname_verified=False))
 def test_15_truncated_zip(self):
  self.check("ZIP_INVALID_OR_TRUNCATED_HOLD",acquire=self.modify(data=self.data[:-15]))
 def test_16_different_valid_zip(self):
  self.check("ORIGINAL_ZIP_BYTES_FORK_HOLD",acquire=self.modify(data=self.data+b"fork"))
 def test_17_missing_receipt(self):
  self.check("SIGNED_RECEIPT_MISSING_HOLD",acquire=self.modify(receipt=None))
 def test_18_signer_identity_fork(self):
  def changed(e,s,n):return dataclasses.replace(self.acquire(e,s,n),receipt=self.signed(e,s,n,custodian="other"))
  self.check("CUSTODIAN_IDENTITY_FORK_HOLD",acquire=changed)
 def test_19_byte_length_fork(self):
  def changed(e,s,n):return dataclasses.replace(self.acquire(e,s,n),receipt=self.signed(e,s,n,byte_count=len(self.data)+1))
  self.check("RECEIPT_ANCESTRY_FORK_HOLD",acquire=changed)
 def test_20_frozen_commitment_fork(self):
  def changed(e,s,n):return dataclasses.replace(self.acquire(e,s,n),receipt=self.signed(e,s,n,frozen_checkpoint=h("other")))
  self.check("RECEIPT_ANCESTRY_FORK_HOLD",acquire=changed)
 def test_21_stale_receipt_nonce(self):
  def changed(e,s,n):return dataclasses.replace(self.acquire(e,s,n),receipt=self.signed(e,s,"stale-0123456789"))
  self.check("RECEIPT_NONCE_REPLAY_HOLD",acquire=changed)
 def test_22_socket_peer_receipt_fork(self):
  def changed(e,s,n):return dataclasses.replace(self.acquire(e,s,n),receipt=self.signed(e,s,n,socket_peer="9.9.9.9"))
  self.check("RECEIPT_SOCKET_CLAIM_FORK_HOLD",acquire=changed)
 def test_23_signature_forgery(self):
  def changed(e,s,n):
   rb=self.acquire(e,s,n)
   return dataclasses.replace(rb,receipt=dataclasses.replace(rb.receipt,signature=b"bad"))
  self.check("RECEIPT_SIGNATURE_INVALID_HOLD",acquire=changed)
 def test_24_missing_socket_claim(self):
  self.check("RECEIPT_SOCKET_CLAIM_FORK_HOLD",acquire=self.modify(declared_peer=""))
 def test_25_bad_original_target(self):
  with self.assertRaises(ValueError):
   qualify(self.enrollments,self.challenges,self.acquire,artifact_id=0,
       original_zip_sha256=self.original,frozen_checkpoint=FROZEN)
if __name__=="__main__":unittest.main()
