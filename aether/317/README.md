# AETHER-317-RS — Two-Window Remote Retention and Historical AWS Configuration Evidence

AETHER-317 introduces an opt-in read-only HTTPS acquisition of the exact AETHER-316 signed CLI custody receipt and a separately hosted historical AWS configuration-event claim. It retains all earlier freezes, requires byte-for-byte pinned canonical JSON, and stores each complete observation in a synchronous SQLite WAL SHA-256-linked ledger. At most two readback windows are allowed; window nonces are unique, the plan pin cannot change across windows, and partial acquisition failures roll back atomically.

The plan pins AETHER-316 trust, the AETHER-315 CLI record, historical selector manifest and receipt; it includes expected high-water sequence/head, custodian owner claim, retention version claim, source URL and raw SHA-256 for both remote objects. The AETHER-316 Ed25519 signature is checked before acquisition; the remote receipt must be the **exact same signed content**. The remote event manifest must match the frozen CloudTrail trail ARN and all ordered historical selector configuration SHA-256 digests. It explicitly distinguishes declared event IDs from AWS-authorized provider evidence.

The read-only recovery audit rechecks every stored HTTPS transport observation, recovered raw bytes, signature-bearing receipt identity, configuration event hash bindings, SQLite row chain and optional externally preserved high-water sequence/head. It detects missing, rewritten or substituted previously retained records relative to an independently held high-water pin. A locally stored pin or journal **can be rolled back together**; that is why no external custody is claimed.

**Assurance limits:** Two identical HTTPS reads do not establish provider-enforced immutable retention, independently owned accounts, native CloudTrail event origin, identity of the remote controller, or authenticated elapsed time. Distinct DNS hostnames and controller labels are weak ancestry indicators, not independent witnesses. The historical event manifest is an application-defined claim, not live validated AWS CloudTrail API evidence. User-owned GitHub/0root.ai mirrors share ancestry.

All outcomes retain `operational_authority=HOLD`, `physical_act_allowed=false`, `physical_qualification_percent=0`, `independent_remote_custody_verified=false`, `aws_historical_configuration_authenticated=false`, `externally_authenticated_highwater_verified=false`.

## Offline regression

    python3 -m pip install 'cryptography>=43,<47' 'boto3>=1.34,<2'
    python3 -m unittest discover -s aether/317 -p 'test_*.py' -v

20 authored regression cases use synthetic AETHER-316 fixture receipts and mocked DNS-pinned HTTPS results. They do not contact AWS or external custodians.

## Explicit remote observation

    python3 aether/317/remote_retention_history.py capture --db evidence317.sqlite --plan plan317.json --plan-sha256 PIN317 --trust trust316.json --trust-sha256 PIN316 --source-plan plan314.json --cli cli315.json --history history316.json --receipt signed316.json --nonce unique-first-window-317

Repeat once with a different nonce. A third observation is rejected rather than silently overwriting the first.

## Read-only recovery against an externally retained pin

    python3 aether/317/remote_retention_history.py audit --db evidence317.sqlite --plan plan317.json --plan-sha256 PIN317 --trust trust316.json --trust-sha256 PIN316 --source-plan plan314.json --cli cli315.json --history history316.json --receipt signed316.json --external-seq 1 --external-head PREVIOUSLY_EXTERNALLY_RETAINED_LEDGER_SHA256

## Next bound — AETHER-318-RS

Authenticate external retention enforcement using separately authorized custody-provider accounts and native object-version / retention readbacks; connect historical selector changes to actual AWS-signed CloudTrail configuration events; and externally anchor the AETHER-317 high-water checkpoint outside the operator-controlled repo, DB and domains. Continue HOLD absent independent authorization and retention evidence.
