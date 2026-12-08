import RetainedEnrollmentHighwater

/-!
Root 0 — dual enrolled witness signatures over an externally pinned
historical checkpoint, plus persistent one-use challenge state.
Separate IDs, Boolean signature validation and independent-control
attestations are modeled as *supplied premises*, never as observed custody.
-/
namespace RootZero

structure DualWitnessHead where
  witnessA : Nat
  witnessB : Nat
  controlA : Nat
  controlB : Nat
  signatureA : Bool
  signatureB : Bool
  attestedA : Bool
  attestedB : Bool
  historicalOrdinal : Nat
  historicalEpoch : Nat
  historicalTip : Nat
  challenge : Nat
  deriving Repr

structure DualWitnessState where
  used : List Nat
  epoch : Nat
  historicalOrdinal : Nat
  historicalTip : Nat
  deriving Repr

structure DualWitnessAdmission
    (retained : RetainedEnrollmentHead)
    (before after : DualWitnessState)
    (claim : DualWitnessHead) : Prop where
  frozenSignature : retained.signatureVerified = true
  frozenPin : retained.pinExternallyRetained = true
  uniqueWitnesses : claim.witnessA ≠ claim.witnessB
  distinctControls : claim.controlA ≠ claim.controlB
  signedA : claim.signatureA = true
  signedB : claim.signatureB = true
  independentA : claim.attestedA = true
  independentB : claim.attestedB = true
  ordinalMatches : claim.historicalOrdinal = retained.ordinal
  epochMatches : claim.historicalEpoch = retained.epoch
  tipMatches : claim.historicalTip = retained.journalTip
  previousOrdinal : before.historicalOrdinal = retained.ordinal
  previousTip : before.historicalTip = retained.journalTip
  noRollback : before.epoch ≤ claim.historicalEpoch
  freshChallenge : claim.challenge ∉ before.used
  consumeExactlyOnce : after.used = claim.challenge :: before.used
  successorEpoch : after.epoch = claim.historicalEpoch
  successorOrdinal : after.historicalOrdinal = retained.ordinal
  successorTip : after.historicalTip = retained.journalTip

theorem dual_witness_requires_both_signatures
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead) (h : DualWitnessAdmission p a b w) :
    w.signatureA = true ∧ w.signatureB = true :=
  ⟨h.signedA, h.signedB⟩

theorem dual_witness_requires_distinct_domains
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead) (h : DualWitnessAdmission p a b w) :
    w.controlA ≠ w.controlB := h.distinctControls

theorem dual_witness_original_tip_conserved
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead) (h : DualWitnessAdmission p a b w) :
    b.historicalTip = p.journalTip := h.successorTip

theorem dual_witness_original_ordinal_conserved
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead) (h : DualWitnessAdmission p a b w) :
    b.historicalOrdinal = p.ordinal := h.successorOrdinal

theorem dual_witness_epoch_non_decreasing
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead) (h : DualWitnessAdmission p a b w) :
    a.epoch ≤ b.epoch := by
  rw [h.successorEpoch]
  exact h.noRollback

theorem dual_witness_challenge_consumed
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead) (h : DualWitnessAdmission p a b w) :
    w.challenge ∈ b.used := by
  rw [h.consumeExactlyOnce]
  simp

theorem dual_witness_challenge_reuse_denied
    (p q : RetainedEnrollmentHead) (a b c : DualWitnessState)
    (w v : DualWitnessHead)
    (first : DualWitnessAdmission p a b w)
    (same : v.challenge = w.challenge) :
    ¬ DualWitnessAdmission q b c v := by
  intro second
  have prior : w.challenge ∈ b.used :=
    dual_witness_challenge_consumed p a b w first
  have replayed : v.challenge ∈ b.used := by
    rw [same]
    exact prior
  exact second.freshChallenge replayed

theorem dual_witness_shared_domain_denied
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead)
    (same : w.controlA = w.controlB) :
    ¬ DualWitnessAdmission p a b w := by
  intro h
  exact h.distinctControls same

theorem dual_witness_conflicting_tip_denied
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead)
    (changed : w.historicalTip ≠ p.journalTip) :
    ¬ DualWitnessAdmission p a b w := by
  intro h
  exact changed h.tipMatches

theorem dual_witness_stale_epoch_denied
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead)
    (stale : w.historicalEpoch < a.epoch) :
    ¬ DualWitnessAdmission p a b w := by
  intro h
  exact Nat.not_lt_of_ge h.noRollback stale

theorem dual_witness_missing_second_signature_denied
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead)
    (invalid : w.signatureB = false) :
    ¬ DualWitnessAdmission p a b w := by
  intro h
  have valid := h.signedB
  rw [invalid] at valid
  cases valid

theorem dual_witness_missing_attestation_denied
    (p : RetainedEnrollmentHead) (a b : DualWitnessState)
    (w : DualWitnessHead)
    (invalid : w.attestedA = false) :
    ¬ DualWitnessAdmission p a b w := by
  intro h
  have valid := h.independentA
  rw [invalid] at valid
  cases valid

end RootZero
