import ProtectedPrefix

/-!
Root 0 — consecutive signed witness highwater checkpoints.
This is an abstract mathematical admission policy. Verified signatures,
external retention, and independent control are *explicit assumptions*;
none is inferred from separate IDs or key material.
-/
namespace RootZero

structure SignedWitnessHead where
  witnessId : Nat
  controlDomain : Nat
  epoch : Nat
  tip : Nat
  parentTip : Nat
  originalPrefix : List Nat
  challenge : Nat
  signatureValid : Bool
  custodyAttested : Bool
  deriving Repr

structure WitnessSuccessionGate
    (prior next : SignedWitnessHead)
    (consumed : List Nat)
    (frozen : List Nat) : Prop where
  priorSignature : prior.signatureValid = true
  nextSignature : next.signatureValid = true
  priorCustody : prior.custodyAttested = true
  nextCustody : next.custodyAttested = true
  distinctWitness : prior.witnessId ≠ next.witnessId
  distinctControl : prior.controlDomain ≠ next.controlDomain
  advanceEpoch : prior.epoch < next.epoch
  parentMatches : next.parentTip = prior.tip
  priorPrefix : prior.originalPrefix = frozen
  nextPrefix : next.originalPrefix = frozen
  challengeUnused : next.challenge ∉ consumed
  challengeDifferent : next.challenge ≠ prior.challenge

theorem successor_epoch_increases
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (h : WitnessSuccessionGate a b used frozen) :
    a.epoch < b.epoch := h.advanceEpoch

theorem successor_binds_parent_tip
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (h : WitnessSuccessionGate a b used frozen) :
    b.parentTip = a.tip := h.parentMatches

theorem same_original_prefix
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (h : WitnessSuccessionGate a b used frozen) :
    a.originalPrefix = b.originalPrefix := by
  rw [h.priorPrefix, h.nextPrefix]

theorem succession_requires_two_signatures
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (h : WitnessSuccessionGate a b used frozen) :
    a.signatureValid = true ∧ b.signatureValid = true :=
  ⟨h.priorSignature, h.nextSignature⟩

theorem succession_requires_control_attestations
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (h : WitnessSuccessionGate a b used frozen) :
    a.custodyAttested = true ∧ b.custodyAttested = true :=
  ⟨h.priorCustody, h.nextCustody⟩

theorem old_epoch_denied
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (stale : b.epoch ≤ a.epoch) :
    ¬ WitnessSuccessionGate a b used frozen := by
  intro h
  exact Nat.not_lt_of_ge stale h.advanceEpoch

theorem conflicting_parent_denied
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (changed : b.parentTip ≠ a.tip) :
    ¬ WitnessSuccessionGate a b used frozen := by
  intro h
  exact changed h.parentMatches

theorem historical_prefix_rewrite_denied
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (changed : b.originalPrefix ≠ frozen) :
    ¬ WitnessSuccessionGate a b used frozen := by
  intro h
  exact changed h.nextPrefix

theorem reused_challenge_denied
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (replayed : b.challenge ∈ used) :
    ¬ WitnessSuccessionGate a b used frozen := by
  intro h
  exact h.challengeUnused replayed

theorem witness_succession_shared_control_domain_denied
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (same : a.controlDomain = b.controlDomain) :
    ¬ WitnessSuccessionGate a b used frozen := by
  intro h
  exact h.distinctControl same

theorem missing_successor_signature_denied
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (invalid : b.signatureValid = false) :
    ¬ WitnessSuccessionGate a b used frozen := by
  intro h
  have signed := h.nextSignature
  rw [invalid] at signed
  cases signed

theorem identical_challenge_denied
    (a b : SignedWitnessHead) (used : List Nat) (frozen : List Nat)
    (same : b.challenge = a.challenge) :
    ¬ WitnessSuccessionGate a b used frozen := by
  intro h
  exact h.challengeDifferent same

end RootZero
