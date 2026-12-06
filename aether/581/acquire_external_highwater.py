#!/usr/bin/env python3
"""AETHER-581: strict HTTPS byte acquisition of an externally held AETHER-580 highwater.

The external URL, expected SHA-256 and allowed hostname must be pinned
independently of the source repository. This transport check NEVER proves
independent administration, signature authenticity or historical retention.
AETHER-580 Rust must separately verify the signed record against the ledger.
"""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import ssl
import tempfile
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler

SCHEMA = "AETHER-581/external-highwater-readback-v1"
MAX_BYTES = 1024 * 1024
HEX64 = re.compile(r"^[0-9a-f]{64}$")
GITHUB_SUFFIXES = ("github.com", "githubusercontent.com", "github.io",
                   "githubassets.com", "githubapp.com")
HOSTNAME = re.compile(r"^[a-z0-9-]+(?:\\.[a-z0-9-]+)+$")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, url):
        return None


def external_host(url, allowed_host):
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.netloc != allowed_host
            or parts.hostname != allowed_host or parts.port is not None
            or parts.username is not None or parts.password is not None
            or parts.fragment or parts.query or not parts.path.startswith("/")
            or not parts.path.endswith(".json")):
        raise ValueError("EXTERNAL_HTTPS_SOURCE_NOT_PINNED")
    if not HOSTNAME.fullmatch(allowed_host) or allowed_host != allowed_host.lower():
        raise ValueError("EXTERNAL_HOSTNAME_INVALID")
    if any(allowed_host == x or allowed_host.endswith("." + x) for x in GITHUB_SUFFIXES):
        raise ValueError("SAME_ORIGIN_HOST_FORBIDDEN")
    if any(part in {"localhost", "local", "internal"} for part in allowed_host.split(".")):
        raise ValueError("LOCAL_HOST_FORBIDDEN")
    try:
        ipaddress.ip_address(allowed_host)
    except ValueError:
        pass
    else:
        raise ValueError("IP_LITERAL_FORBIDDEN")
    if any(c in parts.path for c in ("%", "\\", "\r", "\n", "..")):
        raise ValueError("EXTERNAL_SOURCE_PATH_INVALID")
    return allowed_host


def acquire(url, allowed_host, expected_sha256, destination, *, opener=None):
    result = {"schema": SCHEMA, "documentary_consistent": False,
              "externally_acquired_bytes": False,
              "historical_signature_verified": False,
              "independent_administration_verified": False,
              "independently_authenticated_custody": False,
              "operational_authority": "HOLD", "physical_act_allowed": False,
              "may_recover": False, "reasons": []}
    try:
        host = external_host(url, allowed_host)
        if not HEX64.fullmatch(expected_sha256):
            raise ValueError("EXTERNAL_SHA256_PIN_INVALID")
        if opener is None:
            opener = build_opener(HTTPSHandler(context=ssl.create_default_context()), NoRedirect())
        request = Request(url, headers={"Accept": "application/json",
                                        "Accept-Encoding": "identity"}, method="GET")
        with opener.open(request, timeout=15) as response:
            if response.geturl() != url or response.getcode() != 200:
                raise ValueError("EXTERNAL_TRANSPORT_STATUS_OR_REDIRECT")
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("EXTERNAL_CONTENT_ENCODING_INVALID")
            chunks, total = [], 0
            declared = response.headers.get("Content-Length")
            if declared is not None:
                try:
                    content_length = int(declared)
                except (TypeError, ValueError) as exc:
                    raise ValueError("EXTERNAL_CONTENT_LENGTH_INVALID") from exc
                if content_length < 0 or content_length > MAX_BYTES:
                    raise ValueError("EXTERNAL_CONTENT_LENGTH_INVALID")
            while True:
                block = response.read(min(65536, MAX_BYTES - total + 1))
                if not block:
                    break
                total += len(block)
                if total > MAX_BYTES:
                    raise ValueError("EXTERNAL_READBACK_SIZE_LIMIT")
                chunks.append(block)
        raw = b"".join(chunks)
        digest = hashlib.sha256(raw).hexdigest()
        result["observed_sha256"] = digest
        result["observed_bytes"] = len(raw)
        result["source_host"] = host
        if digest != expected_sha256:
            raise ValueError("EXTERNAL_READBACK_DIGEST_MISMATCH")
        try:
            document = json.loads(raw)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError("EXTERNAL_READBACK_INVALID_JSON") from exc
        if not isinstance(document, dict) or not isinstance(document.get("record"), dict):
            raise ValueError("HIGHWATER_DOCUMENT_STRUCTURE_INVALID")
        if document["record"].get("schema") != "AETHER-580/signed-consumption-highwater-v1":
            raise ValueError("HIGHWATER_SCHEMA_MISMATCH")
        if not isinstance(document.get("signature_hex"), str) or len(document["signature_hex"]) != 128:
            raise ValueError("HIGHWATER_SIGNATURE_FORMAT_INVALID")
        if not re.fullmatch("[0-9a-f]{128}", document["signature_hex"]):
            raise ValueError("HIGHWATER_SIGNATURE_FORMAT_INVALID")
        # No assertion of signature validity; that is the Rust verifier's responsibility.
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".aether581-", dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as output:
                output.write(raw)
                output.flush()
                os.fsync(output.fileno())
            os.replace(tmp, target)
            directory = os.open(target.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        result["documentary_consistent"] = True
        result["externally_acquired_bytes"] = True
    except ValueError as exc:
        result["reasons"].append(str(exc))
    except Exception:
        result["reasons"].append("EXTERNAL_ACQUISITION_OR_STORAGE_FAILED")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--allowed-host", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = acquire(args.url, args.allowed_host, args.sha256, args.output)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["documentary_consistent"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
