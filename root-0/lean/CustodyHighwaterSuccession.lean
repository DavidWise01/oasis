import AuthenticatedCustodyEvidence

/-!
Root 0 / Artwork 024 — signed custodial highwater succession.
All statements are conditional on verified signatures, externally retained
historical pins and authenticated authority enrollment. They cannot prove
that two cryptographic keys are independently administered.
-/
namespace RootZero

structure CustodySuccession where
  predecessor : Nat
  successor : Nat
  predecessorDomain : Nat
  successorDomain : Nat
  priorEpoch : Nat
  nextEpoch : Nat
  priorOrdinal : Nat
  nextOrdinal : Nat
  priorTip : Nat
  inheritedHistoricalTip : Nat
  predecessorSignatureValid : Bool
  successorSignatureValid : Bool
  retainedPinVerified : Bool
  challenge : Nat
  deriving Repr

structure SuccessionGate (old : CustodyEvidence)
    (new : CustodySuccession) (used : List Nat)
    (minimumEpoch minimumOrdinal originalTip : Nat) : Prop where
  originalPin : new.retainedPinVerified = true
  oldCheckpoint : old.checkpointSignatureValid = true
  oldHistory : old.retainedTip = originalTip
  oldEpoch : old.retainedEpoch = new.priorEpoch
  oldOrdinal : old.retainedOrdinal = new.priorOrdinal
  exactPredecessorTip : new.priorTip = old.retainedTip
  inheritedHistory : new.inheritedHistoricalTip = originalTip
  predecessorAuthorized : new.predecessorSignatureValid = true
  successorAuthorized : new.successorSignatureValid = true
  differentAuthorities : new.predecessor ≠ new.successor
  differentDomains : new.predecessorDomain ≠ new.successorDomain
  advancingEpoch : new.priorEpoch < new.nextEpoch
  nondecreasingOrdinal : new.priorOrdinal ≤ new.nextOrdinal
  minimumEpochHeld : minimumEpoch ≤ new.nextEpoch
  minimumOrdinalHeld : minimumOrdinal ≤ new.nextOrdinal
  nonceFresh : new.challenge ∉ used

theorem succession_advances_highwater
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (h : SuccessionGate a s used e o t) :
    s.priorEpoch < s.nextEpoch := h.advancingEpoch

theorem succession_preserves_original_tip
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (h : SuccessionGate a s used e o t) :
    s.inheritedHistoricalTip = t := h.inheritedHistory

theorem succession_requires_both_signatures
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (h : SuccessionGate a s used e o t) :
    s.predecessorSignatureValid = true ∧
    s.successorSignatureValid = true :=
  ⟨h.predecessorAuthorized, h.successorAuthorized⟩

theorem succession_rollback_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (bad : s.nextEpoch ≤ s.priorEpoch) :
    ¬ SuccessionGate a s used e o t := by
  intro h
  exact Nat.not_lt_of_ge bad h.advancingEpoch

theorem succession_stale_retained_floor_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (bad : s.nextEpoch < e) :
    ¬ SuccessionGate a s used e o t := by
  intro h
  exact Nat.not_lt_of_ge h.minimumEpochHeld bad

theorem succession_rewritten_parent_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (bad : s.priorTip ≠ a.retainedTip) :
    ¬ SuccessionGate a s used e o t := by
  intro h
  exact bad h.exactPredecessorTip

theorem succession_original_ancestry_rewrite_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (bad : s.inheritedHistoricalTip ≠ t) :
    ¬ SuccessionGate a s used e o t := by
  intro h
  exact bad h.inheritedHistory

theorem succession_replayed_challenge_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (replayed : s.challenge ∈ used) :
    ¬ SuccessionGate a s used e o t := by
  intro h
  exact h.nonceFresh replayed

theorem succession_shared_domain_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (shared : s.predecessorDomain = s.successorDomain) :
    ¬ SuccessionGate a s used e o t := by
  intro h
  exact h.differentDomains shared

theorem succession_missing_successor_signature_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (bad : s.successorSignatureValid = false) :
    ¬ SuccessionGate a s used e o t := by
  intro h
  have valid := h.successorAuthorized
  rw [bad] at valid
  cases valid

theorem succession_missing_retained_pin_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (bad : s.retainedPinVerified = false) :
    ¬ SuccessionGate a s used e o t := by
  intro h
  have valid := h.originalPin
  rw [bad] at valid
  cases valid

theorem succession_retained_ordinal_floor
    (a : CustodyEvidence) (s : CustodySuccession)
    (used : List Nat) (e o t : Nat)
    (h : SuccessionGate a s used e o t) :
    o ≤ s.nextOrdinal := h.minimumOrdinalHeld

end RootZero
