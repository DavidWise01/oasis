# AETHER-451-RS — Original ZIP Redirect Transport Repair

## Proven blocker

AETHER-449 run [46778032378](https://github.com/DavidWise01/oasis/actions/runs/46778032378), artifact `15554963238`, preserved `SOURCE_BYTES_OR_IDENTITIES_QUARANTINED_HOLD`. The underlying historical receipt reported `'Request' object has no attribute 'remove_unredirected_header'`, a redirect-handler implementation failure; it **does not prove original-byte divergence**.

AETHER-450 corrected its expected missing-source HOLD test, with hosted [run 46780091116](https://github.com/DavidWise01/oasis/actions/runs/46780091116) success.

## Repair

`aether/451/reacquire.py` introduces a new HTTPS-only redirect handler, strips authorization and proxy authorization from redirected requests using the supported `Request.remove_header` method, and reuses frozen AETHER-446 validation after a fresh ZIP acquisition. Prior 445 and 446 sources are not edited.

Pinned original AETHER-445 run: `46768632055`. Previously reported source artifact: `15549768830`.

A success classification is `GITHUB_444_ORIGINAL_BYTES_REREAD_MATCHED_445_ARCHIVE_HOLD`. This verifies a same-GitHub-domain comparison, not independent custody, trusted historical timestamp or physical authority.

## Qualification

Six deterministic regression tests are included. Hosted result and exact original bytes remain unverified until the new workflow executes and its receipt is inspected. No raw original archive is distributed by this workflow.

## Next — AETHER-452

If AETHER-451 finds matching bytes, pin and preserve digest ancestry with a challenge nonce for external custody. If not, diagnose the next exact failure and maintain HOLD.

```yaml
HOSTED_451: PENDING
SOURCE_BYTE_PARITY: UNVERIFIED
INDEPENDENT_CUSTODY: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```
