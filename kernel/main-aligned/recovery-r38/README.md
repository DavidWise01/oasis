# OaSIs R38 — Signed review boundary

R37 used fixed reference records. R38 executes Ed25519 signature verification with separate witness and review-only public-key references. A domain-separated ordered JSON array binds candidate identity, status, source, parent, epoch, history and signing role. The fixture requires distinct public keys and exact pinned fields.

Executed locally with Node.js v22.16.0: 113/113 classifications matched (96 cross-product cases + 17 additional cases); 1 eligible, 112 held, no promotions. This is a new population, not a cumulative count or full R37 rerun. The tested source Git blob is afcf21c48183f77484d09a659ab285ee3374164d.

Run: `node R38_signed_review.cjs`.

All keys are ephemeral and generated in a single test process. The public-key references are fixture inputs; this does not establish external trust, independent signing custody, replay prevention, actual ledger completeness, or human authorization. The signed history is a pair of synthetic labels, not a recovered ledger. No production verifier or payment mechanism is deployed. Durable authority, independent custody and external finality remain HOLD; Lean compilation is unverified.

The local v34 monolith SHA-256 was rechecked and matched the manifest at 197603 bytes. Frozen sources and legacy transport are unchanged; R38 is append-only support and does not change the UBI domain or active kernel.

[Receipt](receipt.json) · [Public summary](index.html) · [Executable qualification](R38_signed_review.cjs)
