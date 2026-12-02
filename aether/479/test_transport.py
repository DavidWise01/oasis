import dataclasses,hashlib,json,unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from transport import EndpointPin,Challenge,canonical,qualify,MAX_BODY

def h(v): return hashlib.sha256(v.encode()).hexdigest()
class TransportTests(unittest.TestCase):
    def setUp(self):
        self.key=Ed25519PrivateKey.generate()
        self.pin=EndpointPin("https://keeper.example.org/receipt","keeper.example.org","keeper-a",
               "key-a",self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw),h("enroll"))
        self.ch=Challenge(15633242795,h("original"),h("head"),"b"*32,5)
    def claim(self,**changes):
        c={"protocol":"AETHER-479-v1","custodian":"keeper-a","domain":"keeper.example.org",
           "key_id":"key-a","enrollment_sha256":h("enroll"),"artifact_id":15633242795,
           "original_zip_sha256":h("original"),"frozen_head_sha256":h("head"),
           "nonce":"b"*32,"epoch":5}
        c.update(changes)
        return c
    def response(self,claim=None,status=200,headers=None,signature=None):
        c=self.claim() if claim is None else claim
        sig=self.key.sign(canonical(c)) if signature is None else signature
        body=json.dumps({"claim":c,"signature_hex":sig.hex()},sort_keys=True).encode()
        return (status,{"Content-Type":"application/json"} if headers is None else headers,body)
    def call(self,response=None,pin=None,ch=None,expected=None,transport=None):
        cb=transport if transport is not None else (lambda url,nonce,ceiling:self.response() if response is None else response)
        r=qualify(self.pin if pin is None else pin,self.ch if ch is None else ch,transport=cb)
        self.assertEqual(r["authority"],"HOLD")
        self.assertEqual(r["accepted_witnesses"],0)
        for field in ("actual_network_acquisition","tls_peer_independently_attested",
                      "independent_custody_verified","external_retention_verified",
                      "recovery_authorized","historical_repair_authorized"):
            self.assertFalse(r[field])
        if expected:self.assertEqual(r["classification"],expected)
        return r
    def test_01_signed_fixture_hold(self):
        self.call(expected="SIGNED_REMOTE_RESPONSE_CUSTODY_UNPROVEN_HOLD")
    def test_02_network_disabled(self):
        self.assertEqual(qualify(self.pin,self.ch)["classification"],"REMOTE_TRANSPORT_NOT_CONFIGURED_HOLD")
    def test_03_bad_domain(self):
        self.call(pin=dataclasses.replace(self.pin,domain="github.com"),expected="ENDPOINT_PIN_REJECTED_HOLD")
    def test_04_url_userinfo(self):
        self.call(pin=dataclasses.replace(self.pin,url="https://evil@keeper.example.org/receipt"),expected="ENDPOINT_PIN_REJECTED_HOLD")
    def test_05_http_downgrade(self):
        self.call(pin=dataclasses.replace(self.pin,url="http://keeper.example.org/receipt"),expected="ENDPOINT_PIN_REJECTED_HOLD")
    def test_06_localhost(self):
        self.call(pin=dataclasses.replace(self.pin,url="https://localhost/",domain="localhost"),expected="ENDPOINT_PIN_REJECTED_HOLD")
    def test_07_ip_literal(self):
        self.call(pin=dataclasses.replace(self.pin,url="https://127.0.0.1/receipt",domain="127.0.0.1"),expected="ENDPOINT_PIN_REJECTED_HOLD")
    def test_08_redirect(self):
        self.call(response=self.response(status=302),expected="REMOTE_REDIRECT_REJECTED_HOLD")
    def test_09_location_on_success(self):
        self.call(response=self.response(headers={"Content-Type":"application/json","Location":"https://evil.example/"}),
                  expected="REMOTE_REDIRECT_REJECTED_HOLD")
    def test_10_server_failure(self):
        self.call(response=self.response(status=500),expected="REMOTE_HTTP_STATUS_HOLD")
    def test_11_wrong_content_type(self):
        self.call(response=self.response(headers={"Content-Type":"text/plain"}),expected="REMOTE_CONTENT_TYPE_HOLD")
    def test_12_oversized_response(self):
        self.call(response=(200,{"Content-Type":"application/json"},b"x"*(MAX_BODY+1)),
                  expected="MALFORMED_TRANSPORT_RESULT_HOLD")
    def test_13_invalid_json(self):
        self.call(response=(200,{"Content-Type":"application/json"},b"{invalid"),
                  expected="REMOTE_RESPONSE_MALFORMED_HOLD")
    def test_14_unsigned_nonce_change(self):
        c=self.claim(nonce="a"*32)
        self.call(response=self.response(claim=c,signature=b"bad"),expected="REMOTE_SIGNATURE_INVALID_HOLD")
    def test_15_signed_replayed_nonce(self):
        self.call(response=self.response(claim=self.claim(nonce="a"*32)),expected="REMOTE_NONCE_REPLAY_HOLD")
    def test_16_signed_wrong_head(self):
        self.call(response=self.response(claim=self.claim(frozen_head_sha256=h("fork"))),
                  expected="REMOTE_FROZEN_HEAD_FORK_HOLD")
    def test_17_stale_epoch(self):
        self.call(response=self.response(claim=self.claim(epoch=4)),expected="REMOTE_EPOCH_ROLLBACK_HOLD")
    def test_18_wrong_original(self):
        self.call(response=self.response(claim=self.claim(original_zip_sha256=h("substitute"))),
                  expected="REMOTE_ORIGINAL_FORK_HOLD")
    def test_19_wrong_custodian(self):
        self.call(response=self.response(claim=self.claim(custodian="another")),
                  expected="REMOTE_CUSTODIAN_IDENTITY_FORK_HOLD")
    def test_20_key_substitution(self):
        k=Ed25519PrivateKey.generate()
        other=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)
        self.call(pin=dataclasses.replace(self.pin,public_key=other),expected="REMOTE_SIGNATURE_INVALID_HOLD")
    def test_21_transport_failure(self):
        def fail(*args):raise OSError("network failure")
        self.call(transport=fail,expected="REMOTE_READBACK_UNAVAILABLE_HOLD")
    def test_22_bad_nonce_challenge(self):
        self.call(ch=dataclasses.replace(self.ch,nonce="short"),expected="INVALID_PIN_OR_CHALLENGE_HOLD")
    def test_23_invalid_callback(self):
        self.assertEqual(qualify(self.pin,self.ch,transport=5)["classification"],"INVALID_TRANSPORT_HOLD")
    def test_24_repeated_same_fixture(self):
        self.assertEqual(self.call(),self.call())
    def test_25_callback_exact_parameters(self):
        def t(url,nonce,limit):
            self.assertEqual(url,self.pin.url);self.assertEqual(nonce,self.ch.nonce)
            self.assertEqual(limit,MAX_BODY)
            return self.response()
        self.call(transport=t,expected="SIGNED_REMOTE_RESPONSE_CUSTODY_UNPROVEN_HOLD")

if __name__=="__main__":unittest.main()
