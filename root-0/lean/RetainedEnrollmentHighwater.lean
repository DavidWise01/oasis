import DurableWitnessEnrollment

/-!
Root 0 — signed retained enrollment highwater readback.
The trusted pin and signature-valid flags are external hypotheses.
Pure Lean results do not establish real custody, filesystem durability,
cryptographic soundness, or multi-store atomic finality.
-/
namespace RootZero

structure RetainedEnrollmentHead where
  ordinal : Nat
  epoch : Nat
  journalTip : Nat
  sourcePrefix : List Nat
  signatureVerified : Bool
  pinExternallyRetained : Bool
  deriving Repr

structure EnrollmentReadback (record : SuccessionJournalState)
    (head : RetainedEnrollmentHead) : Prop where
  signatureVerified : head.signatureVerified = true
  pinHeld : head.pinExternallyRetained = true
  exactEpoch : record.epoch = head.epoch
  exactTip : record.witnessTip = head.journalTip
  exactSource : record.originalPrefix = head.sourcePrefix

theorem enrollment_epoch_matches (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (ok : EnrollmentReadback s h) :
    s.epoch = h.epoch := ok.exactEpoch

theorem enrollment_tip_matches (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (ok : EnrollmentReadback s h) :
    s.witnessTip = h.journalTip := ok.exactTip

theorem enrollment_prefix_matches (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (ok : EnrollmentReadback s h) :
    s.originalPrefix = h.sourcePrefix := ok.exactSource

theorem enrollment_requires_verified_signature (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (ok : EnrollmentReadback s h) :
    h.signatureVerified = true := ok.signatureVerified

theorem enrollment_requires_retained_pin (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (ok : EnrollmentReadback s h) :
    h.pinExternallyRetained = true := ok.pinHeld

theorem enrollment_stale_epoch_denied (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (bad : s.epoch ≠ h.epoch) :
    ¬ EnrollmentReadback s h := by
  intro ok
  exact bad ok.exactEpoch

theorem enrollment_replaced_tip_denied (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (bad : s.witnessTip ≠ h.journalTip) :
    ¬ EnrollmentReadback s h := by
  intro ok
  exact bad ok.exactTip

theorem enrollment_rewritten_prefix_denied (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (bad : s.originalPrefix ≠ h.sourcePrefix) :
    ¬ EnrollmentReadback s h := by
  intro ok
  exact bad ok.exactSource

theorem enrollment_unsigned_checkpoint_denied (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (bad : h.signatureVerified = false) :
    ¬ EnrollmentReadback s h := by
  intro ok
  have valid := ok.signatureVerified
  rw [bad] at valid
  cases valid

theorem enrollment_unretained_pin_denied (s : SuccessionJournalState)
    (h : RetainedEnrollmentHead) (bad : h.pinExternallyRetained = false) :
    ¬ EnrollmentReadback s h := by
  intro ok
  have valid := ok.pinHeld
  rw [bad] at valid
  cases valid

theorem same_retained_head_forces_same_epoch (a b : SuccessionJournalState)
    (h : RetainedEnrollmentHead)
    (ha : EnrollmentReadback a h) (hb : EnrollmentReadback b h) :
    a.epoch = b.epoch := by
  rw [ha.exactEpoch, hb.exactEpoch]

theorem same_retained_head_forces_same_tip (a b : SuccessionJournalState)
    (h : RetainedEnrollmentHead)
    (ha : EnrollmentReadback a h) (hb : EnrollmentReadback b h) :
    a.witnessTip = b.witnessTip := by
  rw [ha.exactTip, hb.exactTip]

end RootZero
