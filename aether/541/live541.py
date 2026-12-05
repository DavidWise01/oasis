"""AETHER-541 — live immutable Git source readback and durable transport receipts.

Network TLS + immutable Git commit parity can establish *transport* byte parity.
It does not establish independently administered archive custody, historic
publication time, or the missing original AETHER-444 ZIP. All outcomes HOLD.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "540"))
from acquisition540 import acquire, immutable_url, Quarantine, ZERO, GAPS, canonical, digest

COMMIT = "88da12668d8725b384cc351858d5bbecf1b24f03"
OWNER = "DavidWise01"
REPO = "oasis"
PATHS = ("aether/540/README.md", "aether/540/acquisition540.py")
RECEIPT_CAP = 256
ROW_LIMIT = 8192
HEX = re.compile(r"^[a-f0-9]{64}$")


def status(code, records=0, head=ZERO, dispute_count=0, live=0):
    return {
        "phase": "AETHER-541",
        "classification": code,
        "records": records,
        "head": head,
        "retained_disputes": dispute_count,
        "live_tls_transport_readbacks": live,
        "historical_external_publication_verified": False,
        "independent_acquisition_witnesses": 0,
        "original_444_zip_observed": False,
        "unresolved_evidence_gaps": list(GAPS),
        "accepted_witnesses": 0,
        "recovery_authorized": False,
        "historical_repair_authorized": False,
        "authority": "HOLD",
    }


def frozen_git_bytes(repo_dir, path):
    """Obtain frozen bytes from a full-commit local checkout, before HTTP.

    Git provenance is not proof of independent historical custody.
    """
    if path not in PATHS:
        raise Quarantine("541_SOURCE_NOT_ALLOWLISTED_HOLD")
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_dir), "show", f"{COMMIT}:{path}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Quarantine("541_FROZEN_GIT_SOURCE_UNOBSERVED_HOLD") from exc
    if proc.returncode or not 0 < len(proc.stdout) <= 32768:
        raise Quarantine("541_FROZEN_GIT_SOURCE_UNOBSERVED_HOLD")
    return proc.stdout


def frozen_targets(repo_dir):
    result = []
    for path in PATHS:
        raw = frozen_git_bytes(repo_dir, path)
        result.append({
            "path": path,
            "url": immutable_url(OWNER, REPO, COMMIT, path),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "length": len(raw),
        })
    return result


def check_acquisition(target, observation, downloaded):
    """Check the exact returned bytes *in addition to* the 540 TLS verifier."""
    expected = {"path", "url", "sha256", "length"}
    if not isinstance(target, dict) or set(target) != expected:
        raise Quarantine("541_INVALID_FROZEN_TARGET_HOLD")
    if (not isinstance(downloaded, bytes) or len(downloaded) != target["length"]
        or hashlib.sha256(downloaded).hexdigest() != target["sha256"]):
        raise Quarantine("541_NETWORK_GIT_BYTE_FORK_HOLD")
    if (observation.url != target["url"]
        or observation.body_sha256 != target["sha256"]
        or observation.body_length != target["length"]
        or observation.http_status != 200
        or observation.tls_version not in ("TLSv1.2", "TLSv1.3")
        or not observation.transport_verified
        or not isinstance(observation.leaf_der_sha256, str)
        or not HEX.fullmatch(observation.leaf_der_sha256)):
        raise Quarantine("541_UNVERIFIED_TLS_OBSERVATION_HOLD")
    return {
        "url": observation.url,
        "source_sha256": target["sha256"],
        "source_length": target["length"],
        "tls_leaf_sha256": observation.leaf_der_sha256,
        "tls_version": observation.tls_version,
        "http_status": 200,
        "transport_verified": True,
    }


def replay_journal(raw):
    if raw and not raw.endswith(b"\n"):
        raise Quarantine("TRUNCATED_541_RECEIPT_JOURNAL_HOLD")
    lines = raw[:-1].split(b"\n") if raw else []
    if len(lines) > RECEIPT_CAP:
        raise Quarantine("541_CAPACITY_HOLD")
    head = ZERO
    disputes = 0
    used = set()
    for i, line in enumerate(lines):
        try:
            if not line or len(line) > ROW_LIMIT:
                raise Quarantine("541_ROW_OUT_OF_BOUNDS_HOLD")
            row = json.loads(line)
            if set(row) != {"index", "previous", "challenge", "commit", "kind", "observations", "digest"} or canonical(row) != line:
                raise ValueError("shape")
            if type(row["index"]) is not int or row["index"] != i:
                raise Quarantine("541_INDEX_FORK_HOLD")
            if row["previous"] != head:
                raise Quarantine("541_ANCESTRY_FORK_HOLD")
            nonce = row["challenge"]
            if not isinstance(nonce, str) or len(nonce) < 24 or nonce in used:
                raise Quarantine("REPLAYED_541_CHALLENGE_HOLD")
            used.add(nonce)
            if row["commit"] != COMMIT:
                raise Quarantine("541_COMMIT_IDENTITY_FORK_HOLD")
            obs = row["observations"]
            if not isinstance(obs, list) or len(obs) != 2:
                raise ValueError("observations")
            urls = []
            for item in obs:
                if (not isinstance(item, dict)
                    or set(item) != {"url", "source_sha256", "source_length", "tls_leaf_sha256", "tls_version", "http_status", "transport_verified"}
                    or item["url"] not in [immutable_url(OWNER, REPO, COMMIT, p) for p in PATHS]
                    or type(item["source_length"]) is not int
                    or not 0 < item["source_length"] <= 32768
                    or not all(isinstance(item[k], str) and HEX.fullmatch(item[k]) for k in ("source_sha256", "tls_leaf_sha256"))
                    or item["tls_version"] not in ("TLSv1.2", "TLSv1.3")
                    or item["http_status"] != 200
                    or item["transport_verified"] is not True):
                    raise ValueError("observation")
                urls.append(item["url"])
            if set(urls) != {immutable_url(OWNER, REPO, COMMIT, p) for p in PATHS}:
                raise Quarantine("541_DUPLICATE_SOURCE_URL_HOLD")
            if row["kind"] != "TRANSPORT_PARITY_HOLD":
                raise Quarantine("541_UNAUTHORIZED_CUSTODY_PROMOTION_HOLD")
            body = {k: row[k] for k in ("index", "previous", "challenge", "commit", "kind", "observations")}
            if row["digest"] != digest(body):
                raise Quarantine("541_DIGEST_FORK_HOLD")
            head = row["digest"]
        except Quarantine:
            raise
        except (TypeError, ValueError, KeyError, UnicodeError):
            raise Quarantine("CORRUPTED_541_RECEIPT_JOURNAL_HOLD")
    return len(lines), head, disputes, used


class TransportLedger:
    def __init__(self, path):
        self.path = Path(path)

    def _read(self, fd):
        size = os.fstat(fd).st_size
        if size > RECEIPT_CAP * ROW_LIMIT:
            raise Quarantine("541_CAPACITY_HOLD")
        os.lseek(fd, 0, os.SEEK_SET)
        data = bytearray()
        while len(data) < size:
            chunk = os.read(fd, min(size - len(data), 65536))
            if not chunk:
                raise Quarantine("INTERRUPTED_541_READ_HOLD")
            data.extend(chunk)
        return bytes(data)

    def _run(self, observations=None, nonce=None, expected_head=None):
        fd = None
        try:
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX if observations is not None else fcntl.LOCK_SH)
            n, head, disputes, used = replay_journal(self._read(fd))
            if expected_head is not None and expected_head != head:
                return status("STALE_541_EXPECTED_HEAD_HOLD", n, head, disputes)
            if observations is None:
                return status("LOCAL_541_REPLAY_HOLD", n, head, disputes)
            if expected_head is None:
                return status("541_EXPECTED_HEAD_REQUIRED_HOLD", n, head, disputes)
            if n >= RECEIPT_CAP:
                return status("541_CAPACITY_HOLD", n, head, disputes)
            if not isinstance(nonce, str) or len(nonce) < 24 or nonce in used:
                return status("REPLAYED_541_NONCE_HOLD", n, head, disputes)
            if (not isinstance(observations, (list, tuple)) or len(observations) != 2
                or not all(isinstance(x, dict) for x in observations)):
                return status("TWO_541_TRANSPORT_RECEIPTS_REQUIRED_HOLD", n, head, disputes)
            by_url = {x.get("url"): x for x in observations}
            urls = [immutable_url(OWNER, REPO, COMMIT, p) for p in PATHS]
            if set(by_url) != set(urls) or len(by_url) != 2:
                return status("541_SOURCE_ALIAS_OR_MISSING_HOLD", n, head, disputes)
            for url in urls:
                item = by_url[url]
                if (set(item) != {"url", "source_sha256", "source_length", "tls_leaf_sha256", "tls_version", "http_status", "transport_verified"}
                    or not all(isinstance(item[k], str) and HEX.fullmatch(item[k]) for k in ("source_sha256", "tls_leaf_sha256"))
                    or type(item["source_length"]) is not int or not 0 < item["source_length"] <= 32768
                    or item["tls_version"] not in ("TLSv1.2", "TLSv1.3")
                    or item["http_status"] != 200 or item["transport_verified"] is not True):
                    return status("541_INVALID_TRANSPORT_RECEIPT_HOLD", n, head, disputes)
            body = {
                "index": n, "previous": head, "challenge": nonce, "commit": COMMIT,
                "kind": "TRANSPORT_PARITY_HOLD",
                "observations": [by_url[u] for u in urls],
            }
            row = {**body, "digest": digest(body)}
            line = canonical(row) + b"\n"
            if len(line) > ROW_LIMIT:
                return status("541_ROW_OVER_BUDGET_HOLD", n, head, disputes)
            # The journal is a local receipt, not an off-host immutable anchor.
            os.lseek(fd, 0, os.SEEK_END)
            if os.write(fd, line) != len(line):
                return status("INTERRUPTED_541_WRITE_HOLD", n, head, disputes)
            os.fsync(fd)
            return status("LIVE_TLS_SOURCE_PARITY_NOT_CUSTODY_HOLD", n + 1, row["digest"], disputes)
        except Quarantine as exc:
            return status(exc.code)
        except (OSError, TypeError, ValueError, KeyError, UnicodeError):
            return status("541_STORAGE_OR_INPUT_HOLD")
        finally:
            if fd is not None:
                os.close(fd)

    def inspect(self, expected_head=None):
        return self._run(expected_head=expected_head)

    def consume(self, observations, nonce, *, expected_head):
        return self._run(observations, nonce, expected_head)


def run_live(repo_dir, journal_path):
    """The only production acquisition path: call real 540 TLS code directly."""
    try:
        targets = frozen_targets(repo_dir)
        checked = []
        for t in targets:
            observation, body = acquire(t["url"], t["sha256"], max_bytes=32768, timeout=15)
            checked.append(check_acquisition(t, observation, body))
        ledger = TransportLedger(journal_path)
        head = ledger.inspect()["head"]
        nonce = "541-" + hashlib.sha256(
            (COMMIT + ":" + head + ":" + "|".join(x["source_sha256"] for x in checked)).encode()
        ).hexdigest()
        result = ledger.consume(checked, nonce, expected_head=head)
        result["live_tls_transport_readbacks"] = 2 if result["classification"] == "LIVE_TLS_SOURCE_PARITY_NOT_CUSTODY_HOLD" else 0
        result["frozen_git_commit"] = COMMIT
        result["observations"] = checked if result["live_tls_transport_readbacks"] else []
        return result
    except Quarantine as exc:
        return {**status(exc.code), "frozen_git_commit": COMMIT, "observations": []}
    except Exception:
        return {**status("541_UNEXPECTED_ACQUISITION_EXCEPTION_HOLD"), "frozen_git_commit": COMMIT, "observations": []}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo", default=".")
    p.add_argument("--journal", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--require-live", action="store_true")
    args = p.parse_args()
    result = run_live(args.repo, args.journal)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(canonical(result) + b"\n")
    print(json.dumps(result, sort_keys=True))
    if args.require_live and result["live_tls_transport_readbacks"] != 2:
        sys.exit(1)
