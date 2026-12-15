# OaSIs Recovery R37 — Reference-bound review

R36 classified five caller-supplied Boolean flags. R37 instead derives review eligibility by comparison against a fixed synthetic registry: candidate identity, source, parent, witness reference, review-only authorization reference, and complete ordered history. Candidate schema and verified status are required. The reference records are fixtures, not signed or independently acquired evidence. The caller cannot pass flags instead of evidence references.

Executed in a JavaScript runtime: 116 cases, 1 eligible for review, 115 held, 0 mismatches. The original 96-case cross product is retained as a separate population. 20 additional schema and reference/history validation cases all HOLD. The published source is the same functions used for the execution, serialized into a standalone Node script. Run `node review-contract.cjs` to reproduce. No hosted CI claim is made.

All results carry durable authority HOLD. The fixed registry has no independent trust origin; it does not authenticate signatures, prove custody, or grant payment authority. R37 does not replace the v34 monolith, change frozen ancestors, modify the v35 integration candidate, or modify HEGEMON-UBI-005. The legacy compressed transport stays unchanged. Lean qualification remains unverified.

Next: separately verify authenticated origin and retained history against externally obtained trust material before even considering review eligibility outside the fixture.

[Receipt](receipt.json) · [Executable contract](review-contract.cjs) · [Public view](index.html)
