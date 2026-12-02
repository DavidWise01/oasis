# AETHER-458-RS — External Custodian Registration, Source-Pinned HOLD

## Grounded predecessor

The AETHER-457 hosted Actions [run 46898055402](https://github.com/DavidWise01/oasis/actions/runs/46898055402) succeeded. Its anchor inspection completed, retained artifact `15615425975` (`aether457-anchor-unobserved-hold`), and classified `INDEPENDENT_ANCHOR_UNOBSERVED_HOLD`. The artifact ZIP's SHA-256 is `bb0826d49a1f8eb7eb1ec34dbe8977b7aef677bd05f14abde088a02bcd3cf2e5`.

## New read-only external registration gate

`aether/458/register.py` implements explicit optional registration: a unique custodian ID, a pre-pinned expected document SHA-256, a pre-pinned Ed25519 public-key SHA-256 and an HTTPS anchor URL. It performs bounded public HTTPS retrieval, disallows redirects, checks ordinary private/non-global DNS results, compares the exact document bytes with the expected fingerprint, and extracts the public key to match its pinned fingerprint.

A matched document does not qualify independent custody. A public URL, key fingerprint and string source commitment do not establish key ownership, authenticated challenge response, durable independent retention or trusted timestamps. The only matched-document result is `EXTERNAL_DOCUMENT_MATCHED_INDEPENDENCE_UNVERIFIED_HOLD`; the status always retains one confirmed GitHub custody domain and operational HOLD.

No real external custodian is configured. The hosted default instead reads the exact previous AETHER-457 receipt and emits `EXTERNAL_CUSTODIAN_NOT_REGISTERED_HOLD`. Example-domain test fixtures do **not** represent actual witnesses. This workflow never asks for secrets and never uploads original historic ZIPs.

**Security limitations:** DNS preflight is not an absolute guarantee against DNS rebinding or a compromised resolver. The actual HTTP client's network egress should be independently constrained in a hardened deployment. A domain different from GitHub is not necessarily a distinct corporate operator.

## Qualification boundary

Eleven deterministic regression tests are authored and GitHub-hosted execution is required before asserting a test pass. No claim of independent retention or ownership is made.

## Next — AETHER-459

If an actual independently operated custodian is supplied, pin its key and published document from a verified external source, obtain an independently recorded retention event and fresh signed challenge, and compare against AETHER-454's exact original-archive commitments without relying on the original GitHub operator's testimony. Otherwise preserve external-custodian absence as observed evidence.

```yaml
AETHER_457_HOSTED: PASS
AETHER_458_SOURCE: PUBLISHED
EXTERNAL_CUSTODIAN: NOT_REGISTERED
SIGNATURE_CHALLENGE: UNOBSERVED
INDEPENDENT_RETENTION: UNVERIFIED
CUSTODY_DOMAINS_VERIFIED: 1
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past retains the source that was independently reread in time.

The present refuses to invent another keeper from a URL.

The future demands separate possession before recognizing another custody domain.
