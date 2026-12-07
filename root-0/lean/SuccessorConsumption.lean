import WitnessSuccession

/-!
Root 0 — durable-successor-consumption *logical* model.
Every accepted successor must carry its frozen original ancestry and a
fresh one-use challenge. The on-disk journal, crash persistence and
external custody are verified separately and are not Lean axioms.
-/
namespace RootZero

structure SuccessorLedger where
  usedChallenges : List Nat
  epoch : Nat
  originalOrdinal : Nat
  originalHighwater : Nat
  originalTip : Nat
  journalTip : Nat
  deriving Repr

/-- Exact step obligations. Hash-chain validity and durable append are
external verifier obligations represented only by nextTipChanged. -/
structure SuccessorConsumed
    (original : ExternalPin)
    (before after : SuccessorLedger)
    (nonce nextEpoch nextTip : Nat) : Prop where
  originalTrusted : original.pinAuthenticated = true
  nonceFresh : nonce ∉ before.usedChallenges
  advances : before.epoch < nextEpoch
  originalOrdinalCorrect : before.originalOrdinal = original.retainedOrdinal
  originalHighwaterCorrect : before.originalHighwater = original.retainedHighwater
  originalTipCorrect : before.originalTip = original.retainedTip
  usedExtended : after.usedChallenges = nonce :: before.usedChallenges
  epochRecorded : after.epoch = nextEpoch
  originalOrdinalPreserved : after.originalOrdinal = before.originalOrdinal
  originalHighwaterPreserved : after.originalHighwater = before.originalHighwater
  originalTipPreserved : after.originalTip = before.originalTip
  nextTipRecorded : after.journalTip = nextTip
  nextTipChanged : nextTip ≠ before.journalTip

theorem challenge_was_fresh
    (p : ExternalPin) (a b : SuccessorLedger) (n e t : Nat)
    (h : SuccessorConsumed p a b n e t) :
    n ∉ a.usedChallenges := h.nonceFresh

theorem consumed_challenge_recorded
    (p : ExternalPin) (a b : SuccessorLedger) (n e t : Nat)
    (h : SuccessorConsumed p a b n e t) :
    n ∈ b.usedChallenges := by
  rw [h.usedExtended]
  simp

theorem repeated_successor_challenge_denied
    (p : ExternalPin) (a b c : SuccessorLedger) (n e t f u : Nat)
    (first : SuccessorConsumed p a b n e t) :
    ¬ SuccessorConsumed p b c n f u := by
  intro again
  exact again.nonceFresh (consumed_challenge_recorded p a b n e t first)

theorem successor_epoch_advances
    (p : ExternalPin) (a b : SuccessorLedger) (n e t : Nat)
    (h : SuccessorConsumed p a b n e t) :
    a.epoch < b.epoch := by
  rw [h.epochRecorded]
  exact h.advances

theorem stale_successor_epoch_denied
    (p : ExternalPin) (a b : SuccessorLedger) (n e t : Nat)
    (stale : e ≤ a.epoch) :
    ¬ SuccessorConsumed p a b n e t := by
  intro h
  exact Nat.not_lt_of_ge stale h.advances

theorem successor_ordinal_conserved
    (p : ExternalPin) (a b : SuccessorLedger) (n e t : Nat)
    (h : SuccessorConsumed p a b n e t) :
    b.originalOrdinal = p.retainedOrdinal := by
  rw [h.originalOrdinalPreserved, h.originalOrdinalCorrect]

theorem successor_highwater_conserved
    (p : ExternalPin) (a b : SuccessorLedger) (n e t : Nat)
    (h : SuccessorConsumed p a b n e t) :
    b.originalHighwater = p.retainedHighwater := by
  rw [h.originalHighwaterPreserved, h.originalHighwaterCorrect]

theorem successor_tip_conserved
    (p : ExternalPin) (a b : SuccessorLedger) (n e t : Nat)
    (h : SuccessorConsumed p a b n e t) :
    b.originalTip = p.retainedTip := by
  rw [h.originalTipPreserved, h.originalTipCorrect]

theorem journal_tip_changes
    (p : ExternalPin) (a b : SuccessorLedger) (n e t : Nat)
    (h : SuccessorConsumed p a b n e t) :
    b.journalTip ≠ a.journalTip := by
  rw [h.nextTipRecorded]
  exact h.nextTipChanged

theorem old_challenges_not_erased
    (p : ExternalPin) (a b : SuccessorLedger) (n e t old : Nat)
    (h : SuccessorConsumed p a b n e t)
    (oldUsed : old ∈ a.usedChallenges) :
    old ∈ b.usedChallenges := by
  rw [h.usedExtended]
  exact List.mem_cons_of_mem _ oldUsed

theorem two_steps_original_ancestry_conserved
    (p : ExternalPin) (a b c : SuccessorLedger)
    (n m e f t u : Nat)
    (ab : SuccessorConsumed p a b n e t)
    (bc : SuccessorConsumed p b c m f u) :
    c.originalOrdinal = p.retainedOrdinal ∧
    c.originalHighwater = p.retainedHighwater ∧
    c.originalTip = p.retainedTip := by
  exact ⟨successor_ordinal_conserved p b c m f u bc,
    successor_highwater_conserved p b c m f u bc,
    successor_tip_conserved p b c m f u bc⟩

theorem two_steps_epoch_strictly_advances
    (p : ExternalPin) (a b c : SuccessorLedger)
    (n m e f t u : Nat)
    (ab : SuccessorConsumed p a b n e t)
    (bc : SuccessorConsumed p b c m f u) :
    a.epoch < c.epoch := by
  exact Nat.lt_trans (successor_epoch_advances p a b n e t ab)
    (successor_epoch_advances p b c m f u bc)

theorem changed_ancestry_denied
    (p : ExternalPin) (a b : SuccessorLedger) (n e t : Nat)
    (changed : b.originalTip ≠ a.originalTip) :
    ¬ SuccessorConsumed p a b n e t := by
  intro h
  exact changed h.originalTipPreserved

end RootZero
