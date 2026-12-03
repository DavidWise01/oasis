import dataclasses,hashlib,io,unittest,zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from dual_transport import Source,Receipt,canonical,qualify,network_fetch,valid_zip,MAX_BYTES

def h(s):return hashlib.sha256(s.encode()).hexdigest()
HEAD=h("frozen-head")
def archive():
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("original.txt","synthetic original archive")
    return buf.getvalue()

class DualTransport(unittest.TestCase):
    def setUp(self):
        self.zip=archive();self.digest=hashlib.sha256(self.zip).hexdigest()
        self.keys=[Ed25519PrivateKey.generate() for _ in range(2)]
        self.sources=[]
        for i,key in enumerate(self.keys):
            host="keeper-"+str(i)+".example"
            s=Source("keeper-"+str(i),host,"https://"+host+"/original.zip",
                "key-"+str(i),key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),"")
            self.sources.append(dataclasses.replace(s,enrollment_sha256=s.enrollment_digest()))
        self.nonces={"keeper-0":"nonce-0-0123456789abcdefghijk",
                     "keeper-1":"nonce-1-0123456789abcdefghijk"}
    def receipt(self,source,nonce,**changes):
        i=int(source.custodian[-1])
        r=Receipt(source.custodian,source.hostname,source.key_id,15633242795,
            self.digest,HEAD,len(self.zip),nonce,b"")
        r=dataclasses.replace(r,**changes)
        return dataclasses.replace(r,signature=self.keys[i].sign(canonical(r.payload())))
    def fetch(self,source):return self.zip
    def read(self,source,nonce):return self.receipt(source,nonce)
    def check(self,code="DUAL_HTTPS_SOURCE_PARITY_CUSTODY_UNPROVEN_HOLD",
              sources=None,nonces=None,fetch=None,read=None,**kw):
        args=dict(artifact_id=15633242795,original_zip_sha256=self.digest,
             frozen_head_sha256=HEAD);args.update(kw)
        out=qualify(self.sources if sources is None else sources,
            self.nonces if nonces is None else nonces,
            self.fetch if fetch is None else fetch,
            self.read if read is None else read,**args)
        self.assertEqual(out["classification"],code)
        self.assertEqual(out["authority"],"HOLD")
        self.assertEqual(out["accepted_witnesses"],0)
        for field in ("independently_controlled_endpoints_verified",
                      "independently_retained_original_zip_verified",
                      "recovery_authorized","historical_repair_authorized"):
            self.assertFalse(out[field])
        return out
    def test_01_two_matching_signed_sources(self):
        self.assertEqual(self.check()["synthetic_sources_verified"],2)
    def test_02_no_real_custody(self):self.check()
    def test_03_network_off_by_default(self):
        with self.assertRaises(RuntimeError):network_fetch(self.sources[0])
    def test_04_missing_second_source(self):
        self.check("DUAL_SOURCES_REQUIRED_HOLD",sources=self.sources[:1])
    def test_05_bad_enrollment_digest(self):
        a=dataclasses.replace(self.sources[0],enrollment_sha256=h("bad"))
        self.check("SOURCE_PIN_OR_HTTPS_INVALID_HOLD",sources=[a,self.sources[1]])
    def test_06_plaintext_http_denied(self):
        a=dataclasses.replace(self.sources[0],url="http://keeper-0.example/original.zip",enrollment_sha256="")
        a=dataclasses.replace(a,enrollment_sha256=a.enrollment_digest())
        self.check("SOURCE_PIN_OR_HTTPS_INVALID_HOLD",sources=[a,self.sources[1]])
    def test_07_cross_host_url_denied(self):
        a=dataclasses.replace(self.sources[0],url="https://keeper-1.example/original.zip",enrollment_sha256="")
        a=dataclasses.replace(a,enrollment_sha256=a.enrollment_digest())
        self.check("SOURCE_PIN_OR_HTTPS_INVALID_HOLD",sources=[a,self.sources[1]])
    def test_08_embedded_credentials_denied(self):
        a=dataclasses.replace(self.sources[0],url="https://user:secret@keeper-0.example/original.zip",enrollment_sha256="")
        a=dataclasses.replace(a,enrollment_sha256=a.enrollment_digest())
        self.check("SOURCE_PIN_OR_HTTPS_INVALID_HOLD",sources=[a,self.sources[1]])
    def test_09_cloned_source_key(self):
        a=dataclasses.replace(self.sources[1],public_key=self.sources[0].public_key,enrollment_sha256="")
        a=dataclasses.replace(a,enrollment_sha256=a.enrollment_digest())
        self.check("CLONED_SOURCE_IDENTITY_HOLD",sources=[self.sources[0],a])
    def test_10_cloned_hostname(self):
        a=dataclasses.replace(self.sources[1],hostname=self.sources[0].hostname,
            url=self.sources[0].url,enrollment_sha256="")
        a=dataclasses.replace(a,enrollment_sha256=a.enrollment_digest())
        self.check("CLONED_SOURCE_IDENTITY_HOLD",sources=[self.sources[0],a])
    def test_11_missing_source_nonce(self):
        self.check("FRESH_SOURCE_CHALLENGES_REQUIRED_HOLD",nonces={"keeper-0":self.nonces["keeper-0"]})
    def test_12_replayed_nonce(self):
        self.check("FRESH_SOURCE_CHALLENGES_REQUIRED_HOLD",
            nonces={"keeper-0":self.nonces["keeper-0"],"keeper-1":self.nonces["keeper-0"]})
    def test_13_unconfigured_transport(self):
        self.check("NETWORK_OR_RECEIPT_TRANSPORT_UNCONFIGURED_HOLD",fetch="none")
    def test_14_network_timeout(self):
        def fail(_):raise TimeoutError()
        self.check("ZIP_TRANSPORT_UNAVAILABLE_HOLD",fetch=fail)
    def test_15_truncated_zip(self):
        self.check("ZIP_INVALID_OR_INTERRUPTED_HOLD",fetch=lambda _:self.zip[:-15])
    def test_16_oversized_zip(self):
        self.check("ZIP_INVALID_OR_INTERRUPTED_HOLD",fetch=lambda _:b"x"*(MAX_BYTES+1))
    def test_17_substituted_zip(self):
        self.check("ORIGINAL_ZIP_SHA256_FORK_HOLD",fetch=lambda _:self.zip+b"changed")
    def test_18_forged_receipt_signature(self):
        self.check("INVALID_SIGNED_RECEIPT_HOLD",
            read=lambda s,n:dataclasses.replace(self.receipt(s,n),signature=b"bad"))
    def test_19_stale_receipt_nonce(self):
        self.check("STALE_SOURCE_RECEIPT_HOLD",
            read=lambda s,n:self.receipt(s,"stale-nonce-0123456789abcdef"))
    def test_20_original_zip_receipt_fork(self):
        self.check("RECEIPT_ORIGINAL_ANCESTRY_FORK_HOLD",
            read=lambda s,n:self.receipt(s,n,original_zip_sha256=h("wrong")))
    def test_21_frozen_head_receipt_fork(self):
        self.check("RECEIPT_ORIGINAL_ANCESTRY_FORK_HOLD",
            read=lambda s,n:self.receipt(s,n,frozen_head_sha256=h("wrong")))
    def test_22_source_custodian_substitution(self):
        self.check("RECEIPT_IDENTITY_FORK_HOLD",
            read=lambda s,n:self.receipt(s,n,custodian="other"))
    def test_23_receipt_transport_fails(self):
        def fail(s,n):raise OSError()
        self.check("SIGNED_RECEIPT_UNAVAILABLE_HOLD",read=fail)
    def test_24_missing_signed_receipt(self):
        self.check("INVALID_SIGNED_RECEIPT_HOLD",read=lambda s,n:None)
    def test_25_wrong_length(self):
        self.check("RECEIPT_ORIGINAL_ANCESTRY_FORK_HOLD",
            read=lambda s,n:self.receipt(s,n,byte_length=len(self.zip)+1))
    def test_26_determinism(self):self.assertEqual(self.check(),self.check())
    def test_27_invalid_challenge(self):
        with self.assertRaises(ValueError):
            qualify(self.sources,self.nonces,self.fetch,self.read,
                artifact_id=0,original_zip_sha256=self.digest,frozen_head_sha256=HEAD)
if __name__=="__main__":unittest.main()
