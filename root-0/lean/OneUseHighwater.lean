import ConcreteBoundary

/-!
Root 0 — one-use challenge admission and monotone highwater.

This is a pure state-transition *specification*. It proves consequences
of admission conditions over an abstract retained state. It does NOT
implement persistence, fsync, locking, crash atomicity, or a separate
historical custodian. Those belong to the Rust implementation and
external operational evidence.
-/
namespace RootZero

structure AdmissionState where
  used : List Nat
  highwater : Nat
  deriving Repr

/-- A successful one-use admission adds exactly one challenge to the
    retained set and advances, or preserves, the highwater. -/
def AdmittedStep (before : AdmissionState) (challenge epoch : Nat)
    (after : AdmissionState) : Prop :=
  challenge ∉ before.used ∧
  before.highwater ≤ epoch ∧
  after.used = challenge :: before.used ∧
  after.highwater = epoch

/-- An admitted challenge was unused in the previous retained state. -/
theorem consumed_nonce_was_fresh
    (s t : AdmissionState) (n e : Nat)
    (h : AdmittedStep s n e t) :
    n ∉ s.used := h.1

/-- A successful admission records the challenge as used. -/
theorem consumed_nonce_persisted_in_next_state
    (s t : AdmissionState) (n e : Nat)
    (h : AdmittedStep s n e t) :
    n ∈ t.used := by
  rw [h.2.2.1]
  simp

/-- The same challenge cannot be admitted again from the next state. -/
theorem duplicate_challenge_rejected
    (s t u : AdmissionState) (n e nextEpoch : Nat)
    (first : AdmittedStep s n e t) :
    ¬ AdmittedStep t n nextEpoch u := by
  intro repeated
  exact repeated.1 (consumed_nonce_persisted_in_next_state s t n e first)

/-- Every successful transition preserves monotonic highwater. -/
theorem highwater_monotone
    (s t : AdmissionState) (n e : Nat)
    (h : AdmittedStep s n e t) :
    s.highwater ≤ t.highwater := by
  rw [h.2.2.2]
  exact h.2.1

/-- Any checkpoint below retained highwater is rejected. -/
theorem stale_epoch_rejected_transition
    (s t : AdmissionState) (n e : Nat)
    (old : e < s.highwater) :
    ¬ AdmittedStep s n e t := by
  intro accepted
  exact Nat.not_lt_of_ge accepted.2.1 old

/-- A caller-retained highwater floor survives a valid transition.
    Trust in the caller-retained floor is outside this Lean theorem. -/
theorem retained_floor_preserved
    (s t : AdmissionState) (n e retained : Nat)
    (floor : retained ≤ s.highwater)
    (h : AdmittedStep s n e t) :
    retained ≤ t.highwater := by
  exact Nat.le_trans floor (highwater_monotone s t n e h)

/-- No successful transition can erase the predecessor challenge list. -/
theorem previous_challenges_remain
    (s t : AdmissionState) (n e old : Nat)
    (h : AdmittedStep s n e t)
    (oldUsed : old ∈ s.used) :
    old ∈ t.used := by
  rw [h.2.2.1]
  exact List.mem_cons_of_mem _ oldUsed

/-- Two successions retain the prior bound. -/
theorem two_steps_monotone
    (s t u : AdmissionState) (n m e f : Nat)
    (first : AdmittedStep s n e t)
    (second : AdmittedStep t m f u) :
    s.highwater ≤ u.highwater := by
  exact Nat.le_trans (highwater_monotone s t n e first)
    (highwater_monotone t u m f second)

end RootZero
