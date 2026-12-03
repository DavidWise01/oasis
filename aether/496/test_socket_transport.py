import dataclasses,hashlib,io,unittest,zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from socket_transport import Endpoint,Transfer,canonical,qualify,pinned_https_get,public_ip,valid_zip
def h(x):return hashlib.sha256(x.encode()).hexdigest()
HEAD=h("frozen")
class Qualification(unittest.TestCase):
 def setUp(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("original.txt","synthetic original")
  self.data=b.getvalue();self.zip_hash=hashlib.sha256(self.data).hexdigest()
  self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
  self.endpoints=[]
  for i,k in enumerate(self.keys):
   e=Endpoint("keeper-"+str(i),"keeper-"+str(i)+".example","/original.zip","key-"+str(i),k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
   self.endpoints.append(dataclasses.replace(e,enrollment_hash=e.digest()))
  self.nonces={"keeper-0":"nonce-a-abcdefghijklmnopqrst","keeper-1":"nonce-b-abcdefghijklmnopqrst"}
  self.ips={"keeper-0.example":{"8.8.8.8"},"keeper-1.example":{"1.1.1.1"}}
 def resolver(self,host):return self.ips[host]
 def transport(self,e,ip,nonce,**changes):
  t=Transfer(ip,self.data,True,200,0,False,nonce,self.zip_hash,HEAD,b"")
  t=dataclasses.replace(t,**changes)
  i=int(e.custodian[-1])
  return dataclasses.replace(t,signature=self.keys[i].sign(canonical(t.payload(e,15633242795))))
 def normal(self,e,ip,nonce):return self.transport(e,ip,nonce)
 def check(self,code="TWO_SOCKET_CLAIMS_CUSTODY_UNPROVEN_HOLD",endpoints=None,nonces=None,resolver=None,transport=None):
  r=qualify(self.endpoints if endpoints is None else endpoints,self.nonces if nonces is None else nonces,
    self.resolver if resolver is None else resolver,self.normal if transport is None else transport,
    artifact_id=15633242795,original_sha256=self.zip_hash,frozen_sha256=HEAD)
  self.assertEqual(r["classification"],code)
  self.assertEqual(r["authority"],"HOLD");self.assertEqual(r["accepted_witnesses"],0)
  self.assertFalse(r["live_tls_peer_identity_verified"]);self.assertFalse(r["independent_custody_verified"])
  self.assertFalse(r["recovery_authorized"]);self.assertFalse(r["historical_repair_authorized"])
  return r
 def test_01_two_fixture_transfers(self):self.assertEqual(self.check()["fixture_transfers_checked"],2)
 def test_02_network_default_disabled(self):
  with self.assertRaises(RuntimeError):pinned_https_get(self.endpoints[0],"8.8.8.8")
 def test_03_loopback_ip_refused(self):self.assertFalse(public_ip("127.0.0.1"))
 def test_04_linklocal_ip_refused(self):self.assertFalse(public_ip("169.254.0.1"))
 def test_05_private_ip_refused(self):self.assertFalse(public_ip("10.2.3.4"))
 def test_06_bad_endpoint_pin(self):
  e=dataclasses.replace(self.endpoints[0],enrollment_hash=h("bad"))
  self.check("ENDPOINT_PIN_INVALID_HOLD",endpoints=[e,self.endpoints[1]])
 def test_07_duplicate_endpoint_key(self):
  e=dataclasses.replace(self.endpoints[1],public_key=self.endpoints[0].public_key,enrollment_hash="")
  e=dataclasses.replace(e,enrollment_hash=e.digest())
  self.check("CLONED_ENDPOINT_HOLD",endpoints=[self.endpoints[0],e])
 def test_08_missing_endpoint(self):self.check("TWO_ENDPOINTS_REQUIRED_HOLD",endpoints=self.endpoints[:1])
 def test_09_nonce_reuse(self):
  self.check("CHALLENGE_REPLAY_HOLD",nonces={"keeper-0":self.nonces["keeper-0"],"keeper-1":self.nonces["keeper-0"]})
 def test_10_bad_dns(self):self.check("DNS_NON_PUBLIC_HOLD",resolver=lambda host:{"127.0.0.1"})
 def test_11_no_resolver(self):self.check("TRANSPORT_NOT_CONFIGURED_HOLD",resolver=None if False else "invalid")
 def test_12_dns_failure(self):
  def bad(_):raise OSError("DNS down")
  self.check("DNS_UNAVAILABLE_HOLD",resolver=bad)
 def test_13_connection_failure(self):
  def bad(*_):raise TimeoutError()
  self.check("SOCKET_OR_TLS_UNAVAILABLE_HOLD",transport=bad)
 def test_14_wrong_peer(self):
  self.check("ACTUAL_PEER_CLAIM_MISMATCH_HOLD",transport=lambda e,p,n:self.transport(e,p,n,peer_ip="8.8.4.4"))
 def test_15_unverified_tls(self):
  self.check("TLS_PROXY_OR_REDIRECT_REFUSAL_HOLD",transport=lambda e,p,n:self.transport(e,p,n,tls_verified=False))
 def test_16_proxy_refused(self):
  self.check("TLS_PROXY_OR_REDIRECT_REFUSAL_HOLD",transport=lambda e,p,n:self.transport(e,p,n,proxy_used=True))
 def test_17_redirect_refused(self):
  self.check("TLS_PROXY_OR_REDIRECT_REFUSAL_HOLD",transport=lambda e,p,n:self.transport(e,p,n,redirect_count=1))
 def test_18_http_error(self):
  self.check("TLS_PROXY_OR_REDIRECT_REFUSAL_HOLD",transport=lambda e,p,n:self.transport(e,p,n,http_status=302))
 def test_19_truncated_zip(self):
  self.check("INVALID_ZIP_BYTES_HOLD",transport=lambda e,p,n:self.transport(e,p,n,zip_bytes=self.data[:-15]))
 def test_20_modified_zip(self):
  self.check("ORIGINAL_BYTES_FORK_HOLD",transport=lambda e,p,n:self.transport(e,p,n,zip_bytes=self.data+b"changed"))
 def test_21_stale_nonce(self):
  self.check("CHALLENGE_NONCE_REPLAY_HOLD",transport=lambda e,p,n:self.transport(e,p,n,nonce="old"))
 def test_22_archive_fork(self):
  self.check("SIGNED_ORIGINAL_ANCESTRY_FORK_HOLD",transport=lambda e,p,n:self.transport(e,p,n,original_sha256=h("fork")))
 def test_23_frozen_head_fork(self):
  self.check("SIGNED_ORIGINAL_ANCESTRY_FORK_HOLD",transport=lambda e,p,n:self.transport(e,p,n,frozen_sha256=h("fork")))
 def test_24_forged_signature(self):
  self.check("SIGNATURE_INVALID_HOLD",transport=lambda e,p,n:dataclasses.replace(self.transport(e,p,n),signature=b"fake"))
 def test_25_invalid_transfer(self):self.check("TRANSFER_INVALID_HOLD",transport=lambda e,p,n:None)
 def test_26_invalid_original(self):
  with self.assertRaises(ValueError):qualify(self.endpoints,self.nonces,self.resolver,self.normal,artifact_id=0,original_sha256=self.zip_hash,frozen_sha256=HEAD)
 def test_27_deterministic(self):self.assertEqual(self.check(),self.check())
if __name__=="__main__":unittest.main()
