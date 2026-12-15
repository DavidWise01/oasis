# R46 concurrent publication qualification contract

Status: PROPOSED / NOT EXECUTED

```text
{{ i }}  verified origin
[[ id ]] independent staged candidates
(( sid )) one destination, one admission
          ADMIT <= 1
          HOLD  = preserve
```

Required independent-process scenarios:
1. Two valid candidates, absent destination: exactly one admission.
2. Eight valid candidates: exactly one admission.
3. Existing destination: zero admissions; byte-identical preservation.
4. Invalid candidate and valid candidate: only valid candidate may be admitted.
5. Interrupted candidate before admission: no partial destination.
6. Interrupted candidate after admission: complete destination retained.
7. Repeat contention: retained destination unchanged.
8. Unsupported atomic primitive: HOLD; no overwrite fallback.

Use an atomic no-replace filesystem operation, not a check-then-rename sequence.
Verify candidate contents before admission and verify retained bytes afterward.
Record process exit statuses, candidate commitments, destination commitment and
filesystem assumptions. Do not infer physical durability from process tests.

Canonical v34 unchanged. Independent custody and external finality HOLD.
