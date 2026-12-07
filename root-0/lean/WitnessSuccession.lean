import WitnessDomains

/-!
Root 0 — signed witness succession, exact historical inheritance.
These are logical obligations, not implemented crypto or evidence of external
custody. Both predecessor and successor authorizations are inputs.
-/
namespace RootZero

structure SuccessionWitness where
  witnessId : Nat
  controlDomain : Nat
  epoch : Nat
  originalOrdinal : Nat
  originalHighwater : Nat
  originalTip : Nat
  retainedParentCommitment : Nat
  predecessorSignatureValid : Bool
  successorSignatureValid : Bool
  separatelyAttested : Bool
  deriving Repr

/-- Every accepted successor inherits the same originally frozen history;
    succession must advance epoch and change separately administered IDs.
    Real administration and signature soundness are external assumptions. -/
structure SuccessionAccepted
    (original : ExternalPin)
    (before after : SuccessionWitness) : Prop where
  originalTrusted : original.pinAuthenticated = true
  beforeAttested : before.separatelyAttested = true
  afterAttested : after.separatelyAttested = true
  predecessorAuthorized : after.predecessorSignatureValid = true
  successorAuthorized : after.successorSignatureValid = true
  distinctIdentities : before.witnessId ≠ after.witnessId
  distinctDomains : before.controlDomain ≠ after.controlDomain
  epochAdvances : before.epoch < after.epoch
  predecessorOrdinal : before.originalOrdinal = original.retainedOrdinal
  successorOrdinal : after.originalOrdinal = original.retainedOrdinal
  predecessorHighwater : before.originalHighwater = original.retainedHighwater
  successorHighwater : after.originalHighwater = original.retainedHighwater
  predecessorTip : before.originalTip = original.retainedTip
  successorTip : after.originalTip = original.retainedTip
  predecessorCommitment : after.retainedParentCommitment = before.retainedParentCommitment

theorem successor_inherits_original_tip
    (p : ExternalPin) (a b : SuccessionWitness)
    (h : SuccessionAccepted p a b) :
    b.originalTip = p.retainedTip := h.successorTip

theorem successor_inherits_original_ordinal
    (p : ExternalPin) (a b : SuccessionWitness)
    (h : SuccessionAccepted p a b) :
    b.originalOrdinal = p.retainedOrdinal := h.successorOrdinal

theorem successor_inherits_original_highwater
    (p : ExternalPin) (a b : SuccessionWitness)
    (h : SuccessionAccepted p a b) :
    b.originalHighwater = p.retainedHighwater := h.successorHighwater

theorem accepted_epochs_advance
    (p : ExternalPin) (a b : SuccessionWitness)
    (h : SuccessionAccepted p a b) : a.epoch < b.epoch := h.epochAdvances

theorem exact_parent_commitment_inherited
    (p : ExternalPin) (a b : SuccessionWitness)
    (h : SuccessionAccepted p a b) :
    b.retainedParentCommitment = a.retainedParentCommitment := h.predecessorCommitment

theorem both_signatures_required
    (p : ExternalPin) (a b : SuccessionWitness)
    (h : SuccessionAccepted p a b) :
    b.predecessorSignatureValid = true ∧
    b.successorSignatureValid = true :=
  ⟨h.predecessorAuthorized, h.successorAuthorized⟩

theorem rollback_epoch_denied
    (p : ExternalPin) (a b : SuccessionWitness)
    (bad : b.epoch ≤ a.epoch) :
    ¬ SuccessionAccepted p a b := by
  intro h
  exact Nat.not_lt_of_ge bad h.epochAdvances

theorem rewritten_historical_tip_denied
    (p : ExternalPin) (a b : SuccessionWitness)
    (bad : b.originalTip ≠ p.retainedTip) :
    ¬ SuccessionAccepted p a b := by
  intro h
  exact bad h.successorTip

theorem rewritten_historical_highwater_denied
    (p : ExternalPin) (a b : SuccessionWitness)
    (bad : b.originalHighwater ≠ p.retainedHighwater) :
    ¬ SuccessionAccepted p a b := by
  intro h
  exact bad h.successorHighwater

theorem changed_parent_commitment_denied
    (p : ExternalPin) (a b : SuccessionWitness)
    (bad : b.retainedParentCommitment ≠ a.retainedParentCommitment) :
    ¬ SuccessionAccepted p a b := by
  intro h
  exact bad h.predecessorCommitment

theorem duplicate_custodian_denied
    (p : ExternalPin) (a b : SuccessionWitness)
    (same : a.witnessId = b.witnessId) :
    ¬ SuccessionAccepted p a b := by
  intro h
  exact h.distinctIdentities same

theorem shared_custody_domain_denied
    (p : ExternalPin) (a b : SuccessionWitness)
    (same : a.controlDomain = b.controlDomain) :
    ¬ SuccessionAccepted p a b := by
  intro h
  exact h.distinctDomains same

theorem missing_predecessor_authorization_denied
    (p : ExternalPin) (a b : SuccessionWitness)
    (bad : b.predecessorSignatureValid = false) :
    ¬ SuccessionAccepted p a b := by
  intro h
  have good := h.predecessorAuthorized
  rw [bad] at good
  cases good

theorem missing_successor_authorization_denied
    (p : ExternalPin) (a b : SuccessionWitness)
    (bad : b.successorSignatureValid = false) :
    ¬ SuccessionAccepted p a b := by
  intro h
  have good := h.successorAuthorized
  rw [bad] at good
  cases good

theorem two_epochs_inherit_same_original
    (p : ExternalPin) (a b c : SuccessionWitness)
    (ab : SuccessionAccepted p a b)
    (bc : SuccessionAccepted p b c) :
    a.originalTip = c.originalTip ∧
    a.originalHighwater = c.originalHighwater ∧
    a.epoch < c.epoch := by
  constructor
  · rw [ab.predecessorTip, bc.successorTip]
  constructor
  · rw [ab.predecessorHighwater, bc.successorHighwater]
  · exact Nat.lt_trans ab.epochAdvances bc.epochAdvances

end RootZero
