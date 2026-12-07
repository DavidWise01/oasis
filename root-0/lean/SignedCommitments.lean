import RetainedReceipts

/-!
# Root 0 — signed historical commitments with explicit trust assumptions

This module proves consequences of an abstract verification POLICY.
The signature verifier, commitment tag function and independently retained
reference are *inputs*, not implemented cryptography or observed custody.

In particular, a Nat commitment tag is NOT SHA-256, a Nat key identifier is
NOT a real P-256 key, and a predicate named signatureValid is NOT a real
signature verification routine. Binding and signature soundness are each
stated as explicit hypotheses where used.

These theorems cannot establish independent control, key possession,
external chronology, or authenticity without externally verified inputs.
-/

namespace RootZero

/-- A proposed signed record; numerical tags are symbolic identifiers. -/
structure SignedHistory where
  receipts : List ObservationReceipt
  commitmentTag : Nat
  signerKey : Nat
  signatureTag : Nat
  epoch : Nat
  challenge : Nat
  deriving Repr

/-- Policy pins are caller supplied. The historical key ID is a distinct
    symbolic ID; a different ID is NOT proof of independent administration. -/
structure CommitmentPolicy where
  pinnedSigningKey : Nat
  historicalKey : Nat
  retainedTag : Nat
  minimumEpoch : Nat
  usedChallenges : List Nat
  deriving Repr

/-- Admission is CONDITIONAL on a caller-supplied tag function,
    signature verification predicate, and retained policy pins. -/
def AdmitSigned
    (tag : List ObservationReceipt → Nat)
    (signatureValid : SignedHistory → Prop)
    (s : Distribution)
    (policy : CommitmentPolicy)
    (signed : SignedHistory) : Prop :=
  ValidReceipts s signed.receipts ∧
  signed.commitmentTag = tag signed.receipts ∧
  signed.commitmentTag = policy.retainedTag ∧
  signed.signerKey = policy.pinnedSigningKey ∧
  signed.signerKey ≠ policy.historicalKey ∧
  policy.minimumEpoch ≤ signed.epoch ∧
  signed.challenge ∉ policy.usedChallenges ∧
  signatureValid signed

theorem admitted_history_is_replay_consistent
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (h : AdmitSigned tag verify s p c) :
    ValidReceipts s c.receipts := by
  exact h.1

theorem admitted_commitment_matches_payload
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (h : AdmitSigned tag verify s p c) :
    c.commitmentTag = tag c.receipts := by
  exact h.2.1

theorem admitted_commitment_matches_retained
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (h : AdmitSigned tag verify s p c) :
    c.commitmentTag = p.retainedTag := by
  exact h.2.2.1

theorem admitted_signer_matches_pin
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (h : AdmitSigned tag verify s p c) :
    c.signerKey = p.pinnedSigningKey := by
  exact h.2.2.2.1

theorem admitted_signer_id_differs_from_historical_id
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (h : AdmitSigned tag verify s p c) :
    c.signerKey ≠ p.historicalKey := by
  exact h.2.2.2.2.1

theorem admitted_epoch_not_rolled_back
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (h : AdmitSigned tag verify s p c) :
    p.minimumEpoch ≤ c.epoch := by
  exact h.2.2.2.2.2.1

theorem admitted_challenge_not_replayed
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (h : AdmitSigned tag verify s p c) :
    c.challenge ∉ p.usedChallenges := by
  exact h.2.2.2.2.2.2.1

theorem admitted_signature_passes_supplied_verifier
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (h : AdmitSigned tag verify s p c) :
    verify c := by
  exact h.2.2.2.2.2.2.2

/-- Signature authenticity is derived ONLY when verifier soundness is
    provided as an explicit external hypothesis. -/
theorem authenticity_requires_verifier_soundness
    (tag : List ObservationReceipt → Nat)
    (verify authentic : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (h : AdmitSigned tag verify s p c)
    (sound : ∀ x, verify x → authentic x) :
    authentic c := by
  exact sound c (admitted_signature_passes_supplied_verifier tag verify s p c h)

/-- Exact retained-history equality requires both a pinned retained tag
    AND an explicit binding assumption for the two particular payloads.
    No blanket collision-freedom claim for finite hashes is made. -/
theorem historical_equality_requires_binding_assumption
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy)
    (c : SignedHistory)
    (retained : List ObservationReceipt)
    (h : AdmitSigned tag verify s p c)
    (hRetained : tag retained = p.retainedTag)
    (binding : tag c.receipts = tag retained → c.receipts = retained) :
    c.receipts = retained := by
  apply binding
  calc
    tag c.receipts = c.commitmentTag :=
      (admitted_commitment_matches_payload tag verify s p c h).symm
    _ = p.retainedTag := admitted_commitment_matches_retained tag verify s p c h
    _ = tag retained := hRetained.symm

/-- Without the per-pair tag binding assumption, the previous result
    intentionally makes no inference from hash equality to byte equality. -/
theorem altered_retained_history_rejected_if_binding
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy)
    (c : SignedHistory)
    (retained : List ObservationReceipt)
    (hDifferent : c.receipts ≠ retained)
    (hRetained : tag retained = p.retainedTag)
    (binding : tag c.receipts = tag retained → c.receipts = retained) :
    ¬ AdmitSigned tag verify s p c := by
  intro admitted
  exact hDifferent
    (historical_equality_requires_binding_assumption tag verify s p
      c retained admitted hRetained binding)

/-- A replayed challenge is denied for any verifier and tag algorithm. -/
theorem replayed_challenge_rejected
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (replayed : c.challenge ∈ p.usedChallenges) :
    ¬ AdmitSigned tag verify s p c := by
  intro accepted
  exact (admitted_challenge_not_replayed tag verify s p c accepted) replayed

/-- A substituted signing key identifier is denied. This does not prove
    the pinned ID belongs to a separate real-world custodian. -/
theorem substituted_signer_id_rejected
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (wrong : c.signerKey ≠ p.pinnedSigningKey) :
    ¬ AdmitSigned tag verify s p c := by
  intro accepted
  exact wrong (admitted_signer_matches_pin tag verify s p c accepted)

/-- A checkpoint older than the caller-retained highwater is denied. -/
theorem stale_epoch_rejected
    (tag : List ObservationReceipt → Nat)
    (verify : SignedHistory → Prop)
    (s : Distribution)
    (p : CommitmentPolicy) (c : SignedHistory)
    (stale : c.epoch < p.minimumEpoch) :
    ¬ AdmitSigned tag verify s p c := by
  intro accepted
  have h := admitted_epoch_not_rolled_back tag verify s p c accepted
  exact Nat.not_lt_of_ge h stale

end RootZero
