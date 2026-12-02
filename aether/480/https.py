"""AETHER-480: opt-in, direct HTTPS readback with pinned DNS/socket destination.

No request runs by default. Resolver results are vetted before connecting;
the dialer MUST connect to the selected numeric IP, never re-resolve the name.
TLS validates the original DNS hostname with the system CA trust store.
Neither network TLS nor application signature alone proves separate custody.
"""
from dataclasses import dataclass
import ipaddress
import socket
import ssl
import http.client
from urllib.parse import urlsplit

MAX_BYTES = 16384
MAX_DNS = 16

class TransportRejected(Exception):
    pass

@dataclass(frozen=True)
class Request:
    url: str
    exact_host: str
    nonce: str
    enabled: bool = False
    timeout_seconds: float = 5.0

def vetted_addresses(host, *, resolver=socket.getaddrinfo):
    try:
        answers = resolver(host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    except (OSError, ValueError) as ex:
        raise TransportRejected("DNS_UNAVAILABLE_HOLD") from ex
    if not answers or len(answers) > MAX_DNS:
        raise TransportRejected("DNS_CAPACITY_OR_EMPTY_HOLD")
    checked = []
    for family, socktype, proto, canonname, sockaddr in answers:
        if family not in (socket.AF_INET, socket.AF_INET6) or socktype != socket.SOCK_STREAM:
            raise TransportRejected("DNS_ADDRESS_TYPE_HOLD")
        try:
            address = ipaddress.ip_address(sockaddr[0])
        except (ValueError, TypeError, IndexError) as ex:
            raise TransportRejected("DNS_ADDRESS_INVALID_HOLD") from ex
        # Fail the entire answer set if *any* record points to special-use space.
        if not address.is_global:
            raise TransportRejected("DNS_NONPUBLIC_ADDRESS_HOLD")
        checked.append((family, sockaddr))
    return checked

def validate(req):
    if not isinstance(req, Request) or type(req.enabled) is not bool:
        raise TransportRejected("INVALID_REQUEST_HOLD")
    if not req.enabled:
        raise TransportRejected("NETWORK_DISABLED_HOLD")
    if (not isinstance(req.nonce, str) or not 24 <= len(req.nonce) <= 128
        or not req.nonce.isascii() or any(not (x.isalnum() or x in "-_") for x in req.nonce)):
        raise TransportRejected("INVALID_CHALLENGE_HOLD")
    if not isinstance(req.exact_host, str):
        raise TransportRejected("INVALID_ENDPOINT_HOLD")
    try:
        parsed = urlsplit(req.url)
        host = parsed.hostname
        if (parsed.scheme != "https" or parsed.netloc != req.exact_host
            or host != req.exact_host or parsed.port not in (None, 443)
            or parsed.username is not None or parsed.password is not None
            or parsed.fragment or not parsed.path.startswith("/")
            or not req.exact_host or req.exact_host != req.exact_host.lower()):
            raise TransportRejected("INVALID_ENDPOINT_HOLD")
        req.exact_host.encode("ascii")
        if (req.exact_host in ("localhost", "github.com")
            or req.exact_host.endswith((".localhost", ".local", ".internal", ".test", ".github.com"))
            or "." not in req.exact_host or ".." in req.exact_host):
            raise TransportRejected("INVALID_ENDPOINT_HOLD")
        try:
            ipaddress.ip_address(req.exact_host)
            raise TransportRejected("INVALID_ENDPOINT_HOLD")
        except ValueError:
            pass
        if not (0 < float(req.timeout_seconds) <= 10):
            raise TransportRejected("INVALID_TIMEOUT_HOLD")
        return parsed
    except (ValueError, TypeError, UnicodeError, AttributeError) as ex:
        raise TransportRejected("INVALID_ENDPOINT_HOLD") from ex

def direct_dial(address, family, timeout):
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        sock.connect(address)
        return sock
    except BaseException:
        sock.close()
        raise

def fetch(req, *, resolver=socket.getaddrinfo, dial=direct_dial,
          tls_context=None):
    """Return HTTP (status, headers, body); no redirects, cookies or proxies.

    Test-only injectable resolver/dialer must preserve the same destination
    semantics as the default direct_dial. Never treat mocked output as live TLS.
    """
    parsed = validate(req)
    candidates = vetted_addresses(req.exact_host, resolver=resolver)
    family, numeric_sockaddr = candidates[0]
    try:
        sock = dial(numeric_sockaddr, family, float(req.timeout_seconds))
    except (OSError, TimeoutError) as ex:
        raise TransportRejected("CONNECT_FAILED_HOLD") from ex
    context = tls_context if tls_context is not None else ssl.create_default_context()
    if context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname:
        sock.close()
        raise TransportRejected("TLS_VALIDATION_DISABLED_HOLD")
    try:
        with context.wrap_socket(sock, server_hostname=req.exact_host) as tls:
            tls.settimeout(float(req.timeout_seconds))
            # HTTP/1.1 over an already validated, direct TLS socket.
            path = parsed.path + (("?" + parsed.query) if parsed.query else "")
            request = ("GET " + path + " HTTP/1.1\r\n"
                       + "Host: " + req.exact_host + "\r\n"
                       + "X-AETHER-Challenge: " + req.nonce + "\r\n"
                       + "Accept: application/json\r\n"
                       + "Accept-Encoding: identity\r\n"
                       + "Connection: close\r\n\r\n").encode("ascii")
            tls.sendall(request)
            response = http.client.HTTPResponse(tls)
            response.begin()
            status = response.status
            headers = dict(response.getheaders())
            if (300 <= status < 400 or response.getheader("Location") is not None
                or response.getheader("Refresh") is not None):
                raise TransportRejected("REDIRECT_REJECTED_HOLD")
            if status != 200:
                raise TransportRejected("HTTP_STATUS_HOLD")
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                raise TransportRejected("ENCODING_REJECTED_HOLD")
            length = response.getheader("Content-Length")
            if length is not None and (not length.isdecimal() or int(length) > MAX_BYTES):
                raise TransportRejected("CONTENT_LENGTH_REJECTED_HOLD")
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise TransportRejected("RESPONSE_CAPACITY_HOLD")
            return (status, headers, data)
    except (OSError, ssl.SSLError, http.client.HTTPException, UnicodeError) as ex:
        raise TransportRejected("TLS_OR_HTTP_READBACK_FAILED_HOLD") from ex

def qualify(req, **kwargs):
    out = {"phase": "AETHER-480", "classification": "NETWORK_DISABLED_HOLD",
           "transport_result_observed": False, "real_external_custody_verified": False,
           "independently_retained_head_verified": False, "accepted_witnesses": 0,
           "authority": "HOLD", "recovery_authorized": False,
           "historical_repair_authorized": False}
    try:
        status, headers, body = fetch(req, **kwargs)
    except TransportRejected as ex:
        out["classification"] = str(ex)
        return out
    out["classification"] = "HTTPS_READBACK_RECEIVED_CUSTODY_UNPROVEN_HOLD"
    out["transport_result_observed"] = True
    out["response_sha256"] = __import__("hashlib").sha256(body).hexdigest()
    return out
