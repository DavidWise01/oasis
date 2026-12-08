import DualWitnessEnrollmentHighwater

/-!
Root 0: independently enrolled custody *evidence*, conditional specification.
Signatures and authority enrollment are supplied premises; the kernel
does not infer physical or administrative independence from key IDs.
-/
namespace RootZero

structure CustodyEvidence where
  authority : Nat
  controlDomain : Nat
  enrollmentEpoch : Nat
  retainedEpoch : Nat
  retainedOrdinal : Nat
  retainedTip : Nat
  enrollmentSignatureValid : Bool
  checkpointSignatureValid : Bool
  externalRetentionVerified : Bool
  deriving Repr

structure EvidenceGate
    (a b : CustodyEvidence)
    (minimumEpoch minimumOrdinal originalTip : Nat) : Prop where
  separateAuthorities : a.authority ≠ b.authority
  separateDomains : a.controlDomain ≠ b.controlDomain
  enrolledA : a.enrollmentSignatureValid = true
  enrolledB : b.enrollmentSignatureValid = true
  checkpointA : a.checkpointSignatureValid = true
  checkpointB : b.checkpointSignatureValid = true
  retentionA : a.externalRetentionVerified = true
  retentionB : b.externalRetentionVerified = true
  highwaterA : minimumEpoch ≤ a.retainedEpoch
  highwaterB : minimumEpoch ≤ b.retainedEpoch
  ordinalA : minimumOrdinal ≤ a.retainedOrdinal
  ordinalB : minimumOrdinal ≤ b.retainedOrdinal
  sameEpoch : a.retainedEpoch = b.retainedEpoch
  sameOrdinal : a.retainedOrdinal = b.retainedOrdinal
  originalA : a.retainedTip = originalTip
  originalB : b.retainedTip = originalTip
  enrollmentA : a.enrollmentEpoch ≤ a.retainedEpoch
  enrollmentB : b.enrollmentEpoch ≤ b.retainedEpoch

theorem custody_evidence_two_signatures
    (a b : CustodyEvidence) (e o t : Nat)
    (h : EvidenceGate a b e o t) :
    a.checkpointSignatureValid = true ∧ b.checkpointSignatureValid = true :=
  ⟨h.checkpointA, h.checkpointB⟩

theorem custody_evidence_same_history
    (a b : CustodyEvidence) (e o t : Nat)
    (h : EvidenceGate a b e o t) :
    a.retainedTip = b.retainedTip := by
  rw [h.originalA, h.originalB]

theorem custody_evidence_monotone_epoch
    (a b : CustodyEvidence) (e o t : Nat)
    (h : EvidenceGate a b e o t) :
    e ≤ a.retainedEpoch ∧ e ≤ b.retainedEpoch :=
  ⟨h.highwaterA, h.highwaterB⟩

theorem custody_evidence_monotone_ordinal
    (a b : CustodyEvidence) (e o t : Nat)
    (h : EvidenceGate a b e o t) :
    o ≤ a.retainedOrdinal ∧ o ≤ b.retainedOrdinal :=
  ⟨h.ordinalA, h.ordinalB⟩

theorem custody_evidence_conflicting_tips_denied
    (a b : CustodyEvidence) (e o t : Nat)
    (bad : a.retainedTip ≠ b.retainedTip) :
    ¬ EvidenceGate a b e o t := by
  intro h
  exact bad (custody_evidence_same_history a b e o t h)

theorem custody_evidence_competing_epochs_denied
    (a b : CustodyEvidence) (e o t : Nat)
    (bad : a.retainedEpoch ≠ b.retainedEpoch) :
    ¬ EvidenceGate a b e o t := by
  intro h
  exact bad h.sameEpoch

theorem custody_evidence_rollback_denied
    (a b : CustodyEvidence) (e o t : Nat)
    (bad : a.retainedEpoch < e) :
    ¬ EvidenceGate a b e o t := by
  intro h
  exact Nat.not_lt_of_ge h.highwaterA bad

theorem custody_evidence_same_domain_denied
    (a b : CustodyEvidence) (e o t : Nat)
    (same : a.controlDomain = b.controlDomain) :
    ¬ EvidenceGate a b e o t := by
  intro h
  exact h.separateDomains same

theorem custody_evidence_missing_retention_denied
    (a b : CustodyEvidence) (e o t : Nat)
    (missing : b.externalRetentionVerified = false) :
    ¬ EvidenceGate a b e o t := by
  intro h
  have verified := h.retentionB
  rw [missing] at verified
  cases verified

theorem custody_evidence_invalid_enrollment_denied
    (a b : CustodyEvidence) (e o t : Nat)
    (invalid : a.enrollmentSignatureValid = false) :
    ¬ EvidenceGate a b e o t := by
  intro h
  have verified := h.enrolledA
  rw [invalid] at verified
  cases verified

theorem custody_evidence_unenrolled_epoch_denied
    (a b : CustodyEvidence) (e o t : Nat)
    (bad : a.retainedEpoch < a.enrollmentEpoch) :
    ¬ EvidenceGate a b e o t := by
  intro h
  exact Nat.not_lt_of_ge h.enrollmentA bad

theorem custody_evidence_old_ordinal_denied
    (a b : CustodyEvidence) (e o t : Nat)
    (bad : b.retainedOrdinal < o) :
    ¬ EvidenceGate a b e o t := by
  intro h
  exact Nat.not_lt_of_ge h.ordinalB bad

end RootZero
