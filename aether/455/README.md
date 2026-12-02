# AETHER-455-RS — External Witness Cryptographic Admission Preflight

## Observed predecessor evidence

AETHER-454 hosted [run 46890159522](https://github.com/DavidWise01/oasis/actions/runs/46890159522) completed success. The dual-branch job successfully ran regression tests, acquired both pinned original ZIPs, reconciled their original identities without rewriting historical AETHER-445, and uploaded HOLD receipt artifact `15608583834`. The GitHub artifact ZIP digest is `833acdc9727ae02192c7bdaf6b4c98311975a05642db87aef78fa5849d21810b`.

## New gate

`admission.py` reads an actual AETHER-454 reconciled receipt, requires exact SHA-256 fields, intact HOLD governance, and a recorded historical absence of the original 444 identity from AETHER-445. It constructs a canonical digest commitment covering original 445 ZIP/member and original 444 ZIP/member hashes.

The optional external witness branch requires an exact payload, different claimed domain, matching separately supplied key registry, independent challenge claim, and valid Ed25519 signature over canonical payload bytes. It returns `WITNESS_SIGNATURE_VALID_RETENTION_UNVERIFIED_HOLD` even for a valid signature.

**Critical trust boundary:** The registry and challenge inputs are not yet independently anchored; neither external key ownership nor historical storage retention is proven by a valid signature. Therefore `independent_custody_verified` is always false and `operational_authority` always HOLD.

The current hosted workflow downloads the actual AETHER-454 receipt, runs ten authored regression cases, and explicitly expects `EXTERNAL_WITNESS_UNOBSERVED_HOLD` because no external witness signature was provided. It archives only the compact result, never a private key or raw historic ZIP.

## Next — AETHER-456

Obtain a genuinely independent custodian's pre-published public key fingerprint and independently timestamped commitment, followed by fresh challenge evidence. Require separate custody and controlled key possession verification, not a self-declared witness domain or source provider's attestation.

```yaml
AETHER_454_HOSTED: PASS
AETHER_455_WITNESS_SCHEMA: COMMITTED
EXTERNAL_WITNESS: UNOBSERVED
EXTERNAL_KEY_TRUST: UNVERIFIED
INDEPENDENT_RETENTION: UNVERIFIED
AUTHORITY: HOLD
{r8![b8!(g8!)]}^4
```

## Seed poem · 3 / 6 / 9

The past retains its original commitment.

The present demands a signature but does not mistake a signature for custody.

The future trusts an independent keeper only after its ownership and retention are witnessed.
