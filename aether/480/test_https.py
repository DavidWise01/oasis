import dataclasses
import socket
import ssl
import unittest
from unittest.mock import patch
from https import Request, TransportRejected, validate, vetted_addresses, fetch, qualify, MAX_BYTES

GOOD=Request("https://keeper.example.org/receipt","keeper.example.org","a"*32,True)
PUBLIC_IP="8.8.8.8"

def dns(ip=PUBLIC_IP):
    return [(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,"",(ip,443))]

class FakeSocket:
    def __init__(self):self.closed=False;self.sent=b""
    def close(self):self.closed=True
    def settimeout(self,_):pass
    def sendall(self,data):self.sent+=data
    def __enter__(self):return self
    def __exit__(self,*_):self.close()

class FakeContext:
    verify_mode=ssl.CERT_REQUIRED
    check_hostname=True
    def __init__(self):self.sock=FakeSocket();self.hostname=None
    def wrap_socket(self,sock,server_hostname):self.hostname=server_hostname;return self.sock

class FakeResponse:
    status=200
    def __init__(self,*args):pass
    def begin(self):pass
    def getheaders(self):return [("Content-Type","application/json"),("Content-Length","2")]
    def getheader(self,k,default=None):return {"Content-Length":"2"}.get(k,default)
    def read(self,n):return b"{}"

class HTTPSQual(unittest.TestCase):
    def rejected(self,req,code):
        with self.assertRaises(TransportRejected) as exc:validate(req)
        self.assertEqual(str(exc.exception),code)
    def test_01_default_disabled(self):
        self.rejected(dataclasses.replace(GOOD,enabled=False),"NETWORK_DISABLED_HOLD")
    def test_02_https_exact_pinned(self):
        self.assertEqual(validate(GOOD).hostname,GOOD.exact_host)
    def test_03_http_rejected(self):
        self.rejected(dataclasses.replace(GOOD,url="http://keeper.example.org/receipt"),"INVALID_ENDPOINT_HOLD")
    def test_04_wrong_domain(self):
        self.rejected(dataclasses.replace(GOOD,exact_host="evil.example.org"),"INVALID_ENDPOINT_HOLD")
    def test_05_credentials(self):
        self.rejected(dataclasses.replace(GOOD,url="https://a@keeper.example.org/receipt"),"INVALID_ENDPOINT_HOLD")
    def test_06_redirect_fragment(self):
        self.rejected(dataclasses.replace(GOOD,url=GOOD.url+"#frag"),"INVALID_ENDPOINT_HOLD")
    def test_07_localhost(self):
        self.rejected(Request("https://localhost/receipt","localhost",GOOD.nonce,True),"INVALID_ENDPOINT_HOLD")
    def test_08_source_domain(self):
        self.rejected(Request("https://github.com/receipt","github.com",GOOD.nonce,True),"INVALID_ENDPOINT_HOLD")
    def test_09_nondefault_port(self):
        self.rejected(dataclasses.replace(GOOD,url="https://keeper.example.org:8443/receipt"),"INVALID_ENDPOINT_HOLD")
    def test_10_bad_nonce(self):
        self.rejected(dataclasses.replace(GOOD,nonce="short"),"INVALID_CHALLENGE_HOLD")
    def test_11_bad_timeout(self):
        self.rejected(dataclasses.replace(GOOD,timeout_seconds=0),"INVALID_TIMEOUT_HOLD")
    def test_12_valid_public_dns(self):
        self.assertEqual(len(vetted_addresses(GOOD.exact_host,resolver=lambda *a,**k:dns())),1)
    def test_13_private_dns(self):
        with self.assertRaisesRegex(TransportRejected,"DNS_NONPUBLIC_ADDRESS_HOLD"):
            vetted_addresses(GOOD.exact_host,resolver=lambda *a,**k:dns("10.0.0.1"))
    def test_14_loopback_dns(self):
        with self.assertRaisesRegex(TransportRejected,"DNS_NONPUBLIC_ADDRESS_HOLD"):
            vetted_addresses(GOOD.exact_host,resolver=lambda *a,**k:dns("127.0.0.1"))
    def test_15_mixed_dns_fail_closed(self):
        with self.assertRaisesRegex(TransportRejected,"DNS_NONPUBLIC_ADDRESS_HOLD"):
            vetted_addresses(GOOD.exact_host,resolver=lambda *a,**k:dns()+dns("192.168.1.2"))
    def test_16_no_dns(self):
        with self.assertRaisesRegex(TransportRejected,"DNS_CAPACITY_OR_EMPTY_HOLD"):
            vetted_addresses(GOOD.exact_host,resolver=lambda *a,**k:[])
    def test_17_dns_failure(self):
        def broken(*a,**k):raise OSError("dns")
        with self.assertRaisesRegex(TransportRejected,"DNS_UNAVAILABLE_HOLD"):
            vetted_addresses(GOOD.exact_host,resolver=broken)
    def test_18_too_many_dns_records(self):
        with self.assertRaisesRegex(TransportRejected,"DNS_CAPACITY_OR_EMPTY_HOLD"):
            vetted_addresses(GOOD.exact_host,resolver=lambda *a,**k:dns()*17)
    def test_19_numeric_ip_pin_rejected(self):
        self.rejected(Request("https://8.8.8.8/x","8.8.8.8",GOOD.nonce,True),"INVALID_ENDPOINT_HOLD")
    def test_20_connector_exception(self):
        def broken(*a):raise OSError("no route")
        x=qualify(GOOD,resolver=lambda *a,**k:dns(),dial=broken)
        self.assertEqual(x["classification"],"CONNECT_FAILED_HOLD")
        self.assertEqual(x["authority"],"HOLD")
    def test_21_tls_verification_cannot_disable(self):
        ctx=FakeContext();ctx.check_hostname=False
        sock=FakeSocket()
        with self.assertRaisesRegex(TransportRejected,"TLS_VALIDATION_DISABLED_HOLD"):
            fetch(GOOD,resolver=lambda *a,**k:dns(),dial=lambda *a:sock,tls_context=ctx)
        self.assertTrue(sock.closed)
    def test_22_fake_tls_readback_still_hold(self):
        ctx=FakeContext()
        with patch("http.client.HTTPResponse",FakeResponse):
            out=qualify(GOOD,resolver=lambda *a,**k:dns(),
                        dial=lambda *a:FakeSocket(),tls_context=ctx)
        self.assertEqual(out["classification"],"HTTPS_READBACK_RECEIVED_CUSTODY_UNPROVEN_HOLD")
        self.assertEqual(ctx.hostname,GOOD.exact_host)
        self.assertIn(b"X-AETHER-Challenge: "+GOOD.nonce.encode(),ctx.sock.sent)
        self.assertEqual(out["authority"],"HOLD")
        self.assertEqual(out["accepted_witnesses"],0)
        self.assertFalse(out["real_external_custody_verified"])
    def test_23_connection_uses_selected_ip_not_hostname(self):
        captured=[]
        def dial(address,family,timeout):
            captured.append(address)
            raise OSError("stop")
        qualify(GOOD,resolver=lambda *a,**k:dns("8.8.4.4"),dial=dial)
        self.assertEqual(captured,[("8.8.4.4",443)])
    def test_24_dns_link_local_rejected(self):
        with self.assertRaisesRegex(TransportRejected,"DNS_NONPUBLIC_ADDRESS_HOLD"):
            vetted_addresses(GOOD.exact_host,resolver=lambda *a,**k:dns("169.254.169.254"))
    def test_25_malformed_dns_type(self):
        with self.assertRaisesRegex(TransportRejected,"DNS_ADDRESS_TYPE_HOLD"):
            vetted_addresses(GOOD.exact_host,resolver=lambda *a,**k:[(1,1,0,"",("8.8.8.8",443))])

if __name__=="__main__":unittest.main()
