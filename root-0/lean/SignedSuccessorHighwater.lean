import SuccessorConsumption

/-!
Root 0 — signed retained successor highwater, cross-run replay boundary.
The verified signature, independently administered pin and source stability
are explicit input properties, not operational claims from Lean.
-/
namespace RootZero

structure SignedSuccessorHighwater where
  ordinal : Nat
  epoch : Nat
  journalTip : Nat
  originalOrdinal : Nat
  originalHighwater : Nat
  originalTip : Nat
  signerId : Nat
  signatureValid : Bool
  independentlyPinned : Bool
  deriving Repr

structure HighwaterReadback
    (source : SuccessorLedger)
    (checkpoint : SignedSuccessorHighwater) : Prop where
  signatureVerified : checkpoint.signatureValid = true
  independentPinAttested : checkpoint.independentlyPinned = true
  sourceEpoch : source.epoch = checkpoint.epoch
  sourceTip : source.journalTip = checkpoint.journalTip
  originalOrdinal : source.originalOrdinal = checkpoint.originalOrdinal
  originalHighwater : source.originalHighwater = checkpoint.originalHighwater
  originalTip : source.originalTip = checkpoint.originalTip

theorem successor_highwater_epoch_exact
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (h : HighwaterReadback s c) :
    s.epoch = c.epoch := h.sourceEpoch

theorem successor_highwater_tip_exact
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (h : HighwaterReadback s c) :
    s.journalTip = c.journalTip := h.sourceTip

theorem original_ancestry_exact
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (h : HighwaterReadback s c) :
    s.originalOrdinal = c.originalOrdinal ∧
    s.originalHighwater = c.originalHighwater ∧
    s.originalTip = c.originalTip :=
  ⟨h.originalOrdinal, h.originalHighwater, h.originalTip⟩

theorem signature_required
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (h : HighwaterReadback s c) :
    c.signatureValid = true := h.signatureVerified

theorem separate_pin_attestation_required
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (h : HighwaterReadback s c) :
    c.independentlyPinned = true := h.independentPinAttested

theorem stale_epoch_denied
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (bad : s.epoch ≠ c.epoch) :
    ¬ HighwaterReadback s c := by
  intro h
  exact bad h.sourceEpoch

theorem replaced_tip_denied
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (bad : s.journalTip ≠ c.journalTip) :
    ¬ HighwaterReadback s c := by
  intro h
  exact bad h.sourceTip

theorem altered_original_tip_denied
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (bad : s.originalTip ≠ c.originalTip) :
    ¬ HighwaterReadback s c := by
  intro h
  exact bad h.originalTip

theorem forged_signature_denied
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (bad : c.signatureValid = false) :
    ¬ HighwaterReadback s c := by
  intro h
  have good := h.signatureVerified
  rw [bad] at good
  cases good

theorem missing_retained_pin_denied
    (s : SuccessorLedger) (c : SignedSuccessorHighwater)
    (bad : c.independentlyPinned = false) :
    ¬ HighwaterReadback s c := by
  intro h
  have good := h.independentPinAttested
  rw [bad] at good
  cases good

theorem two_verified_readbacks_have_same_tip
    (a b : SuccessorLedger) (c : SignedSuccessorHighwater)
    (ha : HighwaterReadback a c)
    (hb : HighwaterReadback b c) :
    a.journalTip = b.journalTip := by
  rw [ha.sourceTip, hb.sourceTip]

theorem two_verified_readbacks_have_same_epoch
    (a b : SuccessorLedger) (c : SignedSuccessorHighwater)
    (ha : HighwaterReadback a c)
    (hb : HighwaterReadback b c) :
    a.epoch = b.epoch := by
  rw [ha.sourceEpoch, hb.sourceEpoch]

end RootZero
