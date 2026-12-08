import CustodyHighwaterSuccession

/-!
Root 0 / 025 — one-use signed custody succession, formal state transition.
Durable on-disk sync, remote custody and cryptographic signature verification
are NOT proved here. Each is an explicit external admission obligation.
-/
namespace RootZero

structure ConsumedCustodyState where
  used : List Nat
  epoch : Nat
  historicalTip : Nat
  receiptTip : Nat
  deriving Repr

structure CustodyConsumeGate
    (original : CustodyEvidence)
    (signed : CustodySuccession)
    (before after : ConsumedCustodyState)
    (minimumEpoch originalTip nextReceipt : Nat) : Prop where
  authorized : SuccessionGate original signed before.used minimumEpoch 0 originalTip
  retainedParent : before.historicalTip = originalTip
  exactHistory : after.historicalTip = before.historicalTip
  monotoneEpoch : before.epoch ≤ signed.priorEpoch
  epochRecorded : after.epoch = signed.nextEpoch
  oneUse : after.used = signed.challenge :: before.used
  receiptRecorded : after.receiptTip = nextReceipt
  newReceipt : nextReceipt ≠ before.receiptTip

theorem custody025_challenge_recorded
    (a : CustodyEvidence) (s : CustodySuccession)
    (x y : ConsumedCustodyState) (e t n : Nat)
    (h : CustodyConsumeGate a s x y e t n) :
    s.challenge ∈ y.used := by
  rw [h.oneUse]
  simp

theorem custody025_cross_session_replay_denied
    (a b : CustodyEvidence) (s r : CustodySuccession)
    (x y z : ConsumedCustodyState) (e t n f u v : Nat)
    (first : CustodyConsumeGate a s x y e t n)
    (same : r.challenge = s.challenge) :
    ¬ CustodyConsumeGate b r y z f u v := by
  intro second
  have prior := custody025_challenge_recorded a s x y e t n first
  have replay : r.challenge ∈ y.used := by
    rw [same]
    exact prior
  exact second.authorized.nonceFresh replay

theorem custody025_epoch_advances
    (a : CustodyEvidence) (s : CustodySuccession)
    (x y : ConsumedCustodyState) (e t n : Nat)
    (h : CustodyConsumeGate a s x y e t n) :
    x.epoch < y.epoch := by
  rw [h.epochRecorded]
  exact Nat.lt_of_le_of_lt h.monotoneEpoch h.authorized.advancingEpoch

theorem custody025_history_conserved
    (a : CustodyEvidence) (s : CustodySuccession)
    (x y : ConsumedCustodyState) (e t n : Nat)
    (h : CustodyConsumeGate a s x y e t n) :
    y.historicalTip = t := by
  rw [h.exactHistory, h.retainedParent]

theorem custody025_old_challenges_survive
    (a : CustodyEvidence) (s : CustodySuccession)
    (x y : ConsumedCustodyState) (e t n old : Nat)
    (h : CustodyConsumeGate a s x y e t n)
    (prior : old ∈ x.used) :
    old ∈ y.used := by
  rw [h.oneUse]
  exact List.mem_cons_of_mem _ prior

theorem custody025_prior_tip_rewrite_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (x y : ConsumedCustodyState) (e t n : Nat)
    (bad : x.historicalTip ≠ t) :
    ¬ CustodyConsumeGate a s x y e t n := by
  intro h
  exact bad h.retainedParent

theorem custody025_new_tip_rewrite_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (x y : ConsumedCustodyState) (e t n : Nat)
    (bad : y.historicalTip ≠ x.historicalTip) :
    ¬ CustodyConsumeGate a s x y e t n := by
  intro h
  exact bad h.exactHistory

theorem custody025_old_epoch_denied
    (a : CustodyEvidence) (s : CustodySuccession)
    (x y : ConsumedCustodyState) (e t n : Nat)
    (bad : s.nextEpoch ≤ x.epoch) :
    ¬ CustodyConsumeGate a s x y e t n := by
  intro h
  have advance := custody025_epoch_advances a s x y e t n h
  rw [h.epochRecorded] at advance
  exact Nat.not_lt_of_ge bad advance

theorem custody025_receipt_tip_changes
    (a : CustodyEvidence) (s : CustodySuccession)
    (x y : ConsumedCustodyState) (e t n : Nat)
    (h : CustodyConsumeGate a s x y e t n) :
    y.receiptTip ≠ x.receiptTip := by
  rw [h.receiptRecorded]
  exact h.newReceipt

theorem custody025_two_sessions_preserve_history
    (a b : CustodyEvidence) (s r : CustodySuccession)
    (x y z : ConsumedCustodyState) (e t n f u v : Nat)
    (first : CustodyConsumeGate a s x y e t n)
    (second : CustodyConsumeGate b r y z f u v) :
    z.historicalTip = x.historicalTip := by
  rw [second.exactHistory, first.exactHistory]

end RootZero
