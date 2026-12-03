import dataclasses,hashlib,io,unittest,zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from endpoint_guard import Endpoint,Transfer,canonical,qualify,public_ip
def h(v):return hashlib.sha256(v.encode()).hexdigest()
def make_zip():
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("original.txt","offline fixture")
    return b.getvalue()
HEAD=h("historical frozen head")
class Tests(unittest.TestCase):
 def setUp(self):
    self.data=make_zip();self.digest=hashlib.sha256(self.data).hexdigest()
    self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
    self.endpoints=[]
    for i,key in enumerate(self.keys):
        hostname="custodian-"+str(i)+".example"
        e=Endpoint("keeper-"+str(i),hostname,"https://"+hostname+"/original.zip","key-"+str(i),
             key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
        self.endpoints.append(dataclasses.replace(e,enrollment_sha256=e.enrollment()))
    self.nonces={"keeper-0":"challenge-0-abcdefghijklmnop",
                 "keeper-1":"challenge-1-abcdefghijklmnop"}
    self.ips={"custodian-0.example":["8.8.8.8"],"custodian-1.example":["1.1.1.1"]}
 def resolver(self,host,phase):return self.ips[host]
 def transport(self,endpoint,addresses,nonce,size):
    i=int(endpoint.custodian[-1])
    response=Transfer(self.ips[endpoint.hostname][0],self.data,b"",self.digest,HEAD,nonce)
    signature=self.keys[i].sign(canonical(response.message(endpoint,15633242795)))
    return dataclasses.replace(response,receipt_signature=signature)
 def check(self,code="TWO_PINNED_TRANSFERS_CUSTODY_UNPROVEN_HOLD",
           endpoints=None,nonces=None,resolver=None,transport=None,**kw):
    args=dict(artifact_id=15633242795,original_zip_sha256=self.digest,
              frozen_head_sha256=HEAD);args.update(kw)
    r=qualify(self.endpoints if endpoints is None else endpoints,
        self.nonces if nonces is None else nonces,
        self.resolver if resolver is None else resolver,
        self.transport if transport is None else transport,**args)
    self.assertEqual(r["classification"],code)
    self.assertEqual(r["authority"],"HOLD")
    self.assertEqual(r["accepted_witnesses"],0)
    for field in ("socket_peer_independently_verified","dns_rebinding_resistance_proven",
                  "independent_key_custody_verified","external_archive_custody_verified",
                  "recovery_authorized","historical_repair_authorized"):
        self.assertFalse(r[field])
    return r
 def test_01_fixture_consensus(self):self.assertEqual(self.check()["synthetic_transfers_checked"],2)
 def test_02_loopback_rejected(self):self.assertFalse(public_ip("127.0.0.1"))
 def test_03_private_rejected(self):self.assertFalse(public_ip("10.0.0.1"))
 def test_04_ipv6_loopback_rejected(self):self.assertFalse(public_ip("::1"))
 def test_05_ipv6_linklocal_rejected(self):self.assertFalse(public_ip("fe80::1"))
 def test_06_non_ip_rejected(self):self.assertFalse(public_ip("invalid"))
 def test_07_missing_endpoint(self):self.check("TWO_ARCHIVE_ENDPOINTS_REQUIRED_HOLD",endpoints=self.endpoints[:1])
 def test_08_bad_enrollment(self):
    p=dataclasses.replace(self.endpoints[0],enrollment_sha256=h("bad"))
    self.check("INVALID_ENDPOINT_ALLOWLIST_HOLD",endpoints=[p,self.endpoints[1]])
 def test_09_non_https(self):
    p=dataclasses.replace(self.endpoints[0],url="http://custodian-0.example/original.zip",enrollment_sha256="")
    p=dataclasses.replace(p,enrollment_sha256=p.enrollment())
    self.check("INVALID_ENDPOINT_ALLOWLIST_HOLD",endpoints=[p,self.endpoints[1]])
 def test_10_credentials(self):
    p=dataclasses.replace(self.endpoints[0],url="https://user:pass@custodian-0.example/original.zip",enrollment_sha256="")
    p=dataclasses.replace(p,enrollment_sha256=p.enrollment())
    self.check("INVALID_ENDPOINT_ALLOWLIST_HOLD",endpoints=[p,self.endpoints[1]])
 def test_11_cloned_signer(self):
    p=dataclasses.replace(self.endpoints[1],public_key=self.endpoints[0].public_key,enrollment_sha256="")
    p=dataclasses.replace(p,enrollment_sha256=p.enrollment())
    self.check("CLONED_ARCHIVE_ENDPOINT_HOLD",endpoints=[self.endpoints[0],p])
 def test_12_challenge_replay(self):
    self.check("SOURCE_CHALLENGE_REPLAY_HOLD",nonces={"keeper-0":self.nonces["keeper-0"],"keeper-1":self.nonces["keeper-0"]})
 def test_13_no_resolver(self):self.check("RESOLVER_OR_TRANSPORT_UNCONFIGURED_HOLD",resolver="missing")
 def test_14_private_dns(self):
    self.check("UNSAFE_OR_UNAVAILABLE_DNS_HOLD",resolver=lambda host,phase:["192.168.1.1"])
 def test_15_mixed_public_private(self):
    self.check("UNSAFE_OR_UNAVAILABLE_DNS_HOLD",resolver=lambda host,phase:["8.8.8.8","127.0.0.1"])
 def test_16_dns_rebinding(self):
    def changing(host,phase):
        return ["9.9.9.9"] if phase=="after" else self.ips[host]
    self.check("DNS_REBINDING_OR_DRIFT_HOLD",resolver=changing)
 def test_17_unpinned_peer(self):
    def wrong(p,ips,nonce,size):
        return dataclasses.replace(self.transport(p,ips,nonce,size),peer_ip="8.8.4.4")
    self.check("UNPINNED_CONNECTION_PEER_HOLD",transport=wrong)
 def test_18_private_peer(self):
    def wrong(p,ips,nonce,size):
        return dataclasses.replace(self.transport(p,ips,nonce,size),peer_ip="10.0.0.2")
    self.check("UNPINNED_CONNECTION_PEER_HOLD",transport=wrong)
 def test_19_shared_ip(self):
    self.check("SHARED_CONNECTION_PEER_HOLD",resolver=lambda host,phase:["8.8.8.8"],
      transport=lambda p,ips,n,s:dataclasses.replace(self.transport(p,ips,n,s),peer_ip="8.8.8.8"))
 def test_20_transport_timeout(self):
    def fail(*args):raise TimeoutError()
    self.check("ZIP_TRANSPORT_UNAVAILABLE_HOLD",transport=fail)
 def test_21_truncated_zip(self):
    def wrong(p,ips,n,s):return dataclasses.replace(self.transport(p,ips,n,s),zip_bytes=self.data[:-12])
    self.check("INVALID_OR_INTERRUPTED_ZIP_HOLD",transport=wrong)
 def test_22_wrong_zip(self):
    def wrong(p,ips,n,s):return dataclasses.replace(self.transport(p,ips,n,s),zip_bytes=self.data+b"altered")
    self.check("ORIGINAL_ZIP_BYTES_FORK_HOLD",transport=wrong)
 def test_23_wrong_signed_head(self):
    def wrong(p,ips,n,s):return dataclasses.replace(self.transport(p,ips,n,s),frozen_head_sha256=h("other"))
    self.check("SIGNED_ARCHIVE_ANCESTRY_FORK_HOLD",transport=wrong)
 def test_24_stale_nonce(self):
    def wrong(p,ips,n,s):return dataclasses.replace(self.transport(p,ips,n,s),challenge_nonce="stale")
    self.check("STALE_SOURCE_NONCE_HOLD",transport=wrong)
 def test_25_bad_signature(self):
    def wrong(p,ips,n,s):return dataclasses.replace(self.transport(p,ips,n,s),receipt_signature=b"bad")
    self.check("INVALID_TRANSFER_SIGNATURE_HOLD",transport=wrong)
 def test_26_deterministic(self):self.assertEqual(self.check(),self.check())
 def test_27_bad_original(self):
    with self.assertRaises(ValueError):
        qualify(self.endpoints,self.nonces,self.resolver,self.transport,
          artifact_id=0,original_zip_sha256=self.digest,frozen_head_sha256=HEAD)
if __name__=="__main__":unittest.main()
