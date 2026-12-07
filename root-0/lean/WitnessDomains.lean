import ExternalRecovery

/-!
Root 0 — dual witness trust domains and conflicting historical checkpoints.

These proofs are CONDITIONAL. Independent control, enrollment, genuine
signatures and original highwater are separate supplied propositions.
A distinct identifier or different signing key is not by itself
evidence of independently administered custody.
-/
namespace RootZero

structure WitnessCheckpoint where
  witnessId : Nat
  controlDomain : Nat
  ordinal : Nat
  highwater : Nat
  tip : Nat
  signatureVerified : Bool
  controlIndependentlyAttested : Bool
  deriving Repr

/-- An explicit admission policy over two enrolled authorities and an
    already trusted retained original checkpoint. The caller must supply
    the two independent-control attestations. -/
structure WitnessAgreement
    (original : ExternalPin)
    (a b : WitnessCheckpoint) : Prop where
  originalAuthenticated : original.pinAuthenticated = true
  aEnrolled : a.witnessId ≠ 0
  bEnrolled : b.witnessId ≠ 0
  separateIdentities : a.witnessId ≠ b.witnessId
  separateControlDomains : a.controlDomain ≠ b.controlDomain
  aIndependentlyAttested : a.controlIndependentlyAttested = true
  bIndependentlyAttested : b.controlIndependentlyAttested = true
  aSignatureVerified : a.signatureVerified = true
  bSignatureVerified : b.signatureVerified = true
  aOrdinalMatches : a.ordinal = original.retainedOrdinal
  bOrdinalMatches : b.ordinal = original.retainedOrdinal
  aHighwaterMatches : a.highwater = original.retainedHighwater
  bHighwaterMatches : b.highwater = original.retainedHighwater
  aTipMatches : a.tip = original.retainedTip
  bTipMatches : b.tip = original.retainedTip

theorem accepted_witness_ids_distinct
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (h : WitnessAgreement p a b) :
    a.witnessId ≠ b.witnessId := h.separateIdentities

theorem accepted_control_domains_distinct
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (h : WitnessAgreement p a b) :
    a.controlDomain ≠ b.controlDomain := h.separateControlDomains

theorem accepted_external_control_attestations
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (h : WitnessAgreement p a b) :
    a.controlIndependentlyAttested = true ∧
    b.controlIndependentlyAttested = true :=
  ⟨h.aIndependentlyAttested, h.bIndependentlyAttested⟩

theorem accepted_signatures_verified
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (h : WitnessAgreement p a b) :
    a.signatureVerified = true ∧ b.signatureVerified = true :=
  ⟨h.aSignatureVerified, h.bSignatureVerified⟩

theorem accepted_original_pin_authenticated
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (h : WitnessAgreement p a b) :
    p.pinAuthenticated = true := h.originalAuthenticated

theorem witnessed_ordinals_agree
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (h : WitnessAgreement p a b) :
    a.ordinal = b.ordinal := by
  rw [h.aOrdinalMatches, h.bOrdinalMatches]

theorem witnessed_highwater_agrees
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (h : WitnessAgreement p a b) :
    a.highwater = b.highwater := by
  rw [h.aHighwaterMatches, h.bHighwaterMatches]

theorem witnessed_tips_agree
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (h : WitnessAgreement p a b) :
    a.tip = b.tip := by
  rw [h.aTipMatches, h.bTipMatches]

theorem conflicting_ordinals_denied
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (bad : a.ordinal ≠ b.ordinal) :
    ¬ WitnessAgreement p a b := by
  intro h
  exact bad (witnessed_ordinals_agree p a b h)

theorem conflicting_highwater_denied
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (bad : a.highwater ≠ b.highwater) :
    ¬ WitnessAgreement p a b := by
  intro h
  exact bad (witnessed_highwater_agrees p a b h)

theorem competing_historical_tips_denied
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (bad : a.tip ≠ b.tip) :
    ¬ WitnessAgreement p a b := by
  intro h
  exact bad (witnessed_tips_agree p a b h)

theorem duplicate_witness_denied
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (bad : a.witnessId = b.witnessId) :
    ¬ WitnessAgreement p a b := by
  intro h
  exact h.separateIdentities bad

theorem shared_control_domain_denied
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (bad : a.controlDomain = b.controlDomain) :
    ¬ WitnessAgreement p a b := by
  intro h
  exact h.separateControlDomains bad

theorem missing_independent_control_attestation_denied
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (bad : a.controlIndependentlyAttested = false) :
    ¬ WitnessAgreement p a b := by
  intro h
  have hv := h.aIndependentlyAttested
  rw [bad] at hv
  cases hv

theorem invalid_witness_signature_denied
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (bad : a.signatureVerified = false) :
    ¬ WitnessAgreement p a b := by
  intro h
  have hv := h.aSignatureVerified
  rw [bad] at hv
  cases hv

theorem untrusted_original_pin_denied
    (p : ExternalPin) (a b : WitnessCheckpoint)
    (bad : p.pinAuthenticated = false) :
    ¬ WitnessAgreement p a b := by
  intro h
  have hv := h.originalAuthenticated
  rw [bad] at hv
  cases hv

end RootZero
