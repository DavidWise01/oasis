"""AETHER-458: independently retrieved external-custodian key registration preflight.

Never infer independent custody from a URL or a cryptographic key alone.
"""
import argparse
import base64
import hashlib
import ipaddress
import json
import os
import socket
import ssl
import urllib.parse
import urllib.request
from pathlib import Path

SOURCE_COMMITMENT = "e9a93bd8823e94441911a76eefd13c328423c4318e15c27c866dabbd0cbdb63d"
PREVIOUS = "INDEPENDENT_ANCHOR_UNOBSERVED_HOLD"
HOLD = dict(operational_authority="HOLD", physical_act_allowed=False,
            independent_custody_verified=False, trusted_timestamp_verified=False,
            historical_finality_verified=False, distinct_custody_domains=1)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def valid_hash(value):
    return type(value) is str and len(value) == 64 and all(x in "0123456789abcdef" for x in value)

def receipt(state, **extra):
    return {**HOLD, "classification": state, **extra}

def inspect_source(source):
    return (type(source) is dict and source.get("classification") == PREVIOUS and
            source.get("source_commitment") == SOURCE_COMMITMENT and
            all(type(source.get(k)) is type(v) and source[k] == v for k, v in HOLD.items()))

def host_valid(host):
    if not host or host.lower() != host or host in ("localhost", "github.com") or host.endswith((".github.com", ".localhost", ".local")):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        return "." in host and not host.endswith(".")

def validate_url(url):
    if type(url) is not str or len(url) > 512:
        return False
    try:
        u = urllib.parse.urlsplit(url)
        return (u.scheme == "https" and host_valid(u.hostname) and u.username is None and
                u.password is None and u.fragment == "" and u.port in (None, 443))
    except ValueError:
        return False

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("REDIRECT_DISALLOWED")

def fetch_public(url):
    if not validate_url(url):
        raise ValueError("LOCATOR_UNQUALIFIED")
    host = urllib.parse.urlsplit(url).hostname
    # Defense in depth; DNS rebinding or independently controlled network ingress
    # requires a separate network policy at deployment.
    for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
        addr = ipaddress.ip_address(info[4][0])
        if not addr.is_global:
            raise ValueError("NONPUBLIC_ADDRESS")
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "AETHER-458-RS"})
    with opener.open(request, timeout=12) as response:
        data = response.read(65537)
    if not 0 < len(data) <= 65536:
        raise ValueError("RESPONSE_BOUND")
    return data

def qualify(source, registration=None, observed_bytes=None):
    if not inspect_source(source):
        return receipt("AETHER457_SOURCE_UNQUALIFIED_HOLD")
    if registration is None:
        return receipt("EXTERNAL_CUSTODIAN_NOT_REGISTERED_HOLD", source_commitment=SOURCE_COMMITMENT)
    if type(registration) is not dict:
        return receipt("REGISTRATION_SCHEMA_FORK_HOLD")
    required = {"anchor_url", "pinned_document_sha256", "pinned_key_sha256", "custodian_id"}
    if set(registration) != required or not validate_url(registration["anchor_url"]):
        return receipt("EXTERNAL_LOCATOR_UNQUALIFIED_HOLD")
    if not valid_hash(registration["pinned_document_sha256"]) or not valid_hash(registration["pinned_key_sha256"]):
        return receipt("PINNED_DIGEST_INVALID_HOLD")
    if type(registration["custodian_id"]) is not str or not 1 <= len(registration["custodian_id"]) <= 100:
        return receipt("CUSTODIAN_ID_INVALID_HOLD")
    if observed_bytes is None:
        return receipt("EXTERNAL_DOCUMENT_UNOBSERVED_HOLD")
    if type(observed_bytes) is not bytes or len(observed_bytes) > 65536 or digest(observed_bytes) != registration["pinned_document_sha256"]:
        return receipt("EXTERNAL_DOCUMENT_DIGEST_FORK_HOLD")
    try:
        doc = json.loads(observed_bytes)
        key = base64.b64decode(doc["ed25519_public_key_b64"], validate=True)
        if len(key) != 32 or digest(key) != registration["pinned_key_sha256"]:
            return receipt("PUBLIC_KEY_FINGERPRINT_FORK_HOLD")
        if doc["custodian_id"] != registration["custodian_id"] or doc["source_commitment"] != SOURCE_COMMITMENT:
            return receipt("CUSTODIAN_SOURCE_BINDING_FORK_HOLD")
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return receipt("EXTERNAL_DOCUMENT_SCHEMA_INVALID_HOLD")
    return receipt("EXTERNAL_DOCUMENT_MATCHED_INDEPENDENCE_UNVERIFIED_HOLD",
                   external_document_sha256=digest(observed_bytes),
                   external_key_sha256=digest(key),
                   key_material_observed=True, external_custody_operationally_verified=False,
                   retention_challenge_verified=False)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--registration", type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    try:
        raw = args.source.read_bytes()
        if not 0 < len(raw) <= 65536:
            raise ValueError("SOURCE_BOUND")
        source = json.loads(raw)
        registration = None
        observed = None
        if args.registration is not None:
            reg_raw = args.registration.read_bytes()
            if not 0 < len(reg_raw) <= 8192:
                raise ValueError("REGISTRATION_BOUND")
            registration = json.loads(reg_raw)
            if type(registration) is dict and validate_url(registration.get("anchor_url")):
                observed = fetch_public(registration["anchor_url"])
        output = qualify(source, registration, observed)
    except (OSError, ValueError, TypeError, KeyError, UnicodeDecodeError):
        output = receipt("EXTERNAL_REGISTRATION_TRANSPORT_OR_INPUT_UNAVAILABLE_HOLD")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.exists() or args.out.is_symlink():
        raise SystemExit("OUTPUT_EXISTS")
    rendered = json.dumps(output, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    with args.out.open("xb") as f:
        f.write(rendered)
        f.flush()
        os.fsync(f.fileno())
    if args.out.read_bytes() != rendered:
        raise SystemExit("READBACK_FAILED")
    print(output["classification"])
    return 0 if output["classification"] == "EXTERNAL_CUSTODIAN_NOT_REGISTERED_HOLD" else 1

if __name__ == "__main__":
    raise SystemExit(main())
