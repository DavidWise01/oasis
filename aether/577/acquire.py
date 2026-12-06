#!/usr/bin/env python3
"""AETHER-577: authenticated HTTPS byte acquisition from an immutable GitHub raw commit.

Transport and byte parity are evidence of a GitHub-hosted readback, NOT independently
administered historical custody. The expected SHA-256 is caller supplied; it must
not be promoted to a third-party trust anchor.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import tempfile
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler

SCHEMA = "AETHER-577/https-readback-v1"
MAX_BYTES = 1048576
SOURCE_PATTERN = re.compile(
    r"^/DavidWise01/oasis/([0-9a-f]{40})/aether/571/observed-hosted-artifact-readback\.json$"
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def validate_url(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.hostname != "raw.githubusercontent.com"
            or parts.port is not None or parts.username is not None
            or parts.password is not None or parts.query or parts.fragment
            or parts.netloc != "raw.githubusercontent.com"):
        raise ValueError("SOURCE_URL_NOT_PINNED_HTTPS")
    match = SOURCE_PATTERN.fullmatch(parts.path)
    if not match:
        raise ValueError("SOURCE_PATH_OR_COMMIT_NOT_PINNED")
    return match.group(1)


def acquire(url, expected_sha256, target, *, opener=None):
    report = {"schema": SCHEMA, "documentary_consistent": False,
              "authenticated_https_readback": False,
              "independently_authenticated_custody": False,
              "operational_authority": "HOLD", "physical_act_allowed": False,
              "may_recover": False, "reasons": []}
    try:
        commit = validate_url(url)
        report["requested_commit"] = commit
        if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
            raise ValueError("EXPECTED_SHA256_NOT_PINNED")
        if opener is None:
            opener = build_opener(HTTPSHandler(context=ssl.create_default_context()), NoRedirect())
        req = Request(url, headers={"Accept": "application/json",
                                    "Accept-Encoding": "identity"},
                      method="GET")
        with opener.open(req, timeout=15) as response:
            if response.geturl() != url:
                raise ValueError("SOURCE_REDIRECT_OR_URL_MISMATCH")
            if response.getcode() != 200:
                raise ValueError("HTTP_STATUS_NOT_200")
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("CONTENT_ENCODING_UNEXPECTED")
            content_length = response.headers.get("Content-Length")
            if content_length is not None:
                try:
                    size = int(content_length)
                except (ValueError, TypeError) as exc:
                    raise ValueError("CONTENT_LENGTH_INVALID") from exc
                if size < 0 or size > MAX_BYTES:
                    raise ValueError("CONTENT_LENGTH_INVALID")
            chunks, total = [], 0
            while True:
                chunk = response.read(min(65536, MAX_BYTES - total + 1))
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_BYTES:
                    raise ValueError("READBACK_SIZE_LIMIT")
                chunks.append(chunk)
        data = b"".join(chunks)
        digest = hashlib.sha256(data).hexdigest()
        report.update(observed_sha256=digest, observed_bytes=len(data))
        if digest != expected_sha256:
            raise ValueError("READBACK_DIGEST_MISMATCH")
        try:
            obj = json.loads(data)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError("READBACK_DOCUMENT_INVALID_JSON") from exc
        if obj.get("schema") != "AETHER-571/observed-github-artifact-readback-v1":
            raise ValueError("READBACK_DOCUMENT_SCHEMA_MISMATCH")
        if obj.get("operational_authority") != "HOLD" or obj.get("independently_authenticated_custody") is not False:
            raise ValueError("READBACK_DOCUMENT_AUTHORITY_MISMATCH")
        dest = Path(target)
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=".aether577-", dir=dest.parent)
        try:
            with os.fdopen(fd, "wb") as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
            os.replace(name, dest)
            dirfd = os.open(dest.parent, os.O_RDONLY)
            try:
                os.fsync(dirfd)
            finally:
                os.close(dirfd)
        finally:
            if os.path.exists(name):
                os.unlink(name)
        report["documentary_consistent"] = True
        report["authenticated_https_readback"] = True
    except Exception as exc:
        report["reasons"].append(str(exc) if isinstance(exc, ValueError)
                                 else "HTTPS_ACQUISITION_OR_STORAGE_FAILED")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = acquire(args.url, args.sha256, args.output)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["documentary_consistent"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
