import WitnessHighwaterSuccession

/-!
Root 0 — durable one-use witness succession: abstract transition proofs.
The retained historical highwater and exact prefix are explicit trusted
inputs. Durability, fsync, signature soundness, and independent authority
are NOT established by this pure Lean state model.
-/
namespace RootZero

structure SuccessionJournalState where
  consumed : List Nat
  epoch : Nat
  originalPrefix : List Nat
  witnessTip : Nat
  deriving Repr

structure DurableWitnessStep
    (retainedHighwater : Nat)
    (frozenPrefix : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState) : Prop where
  witnessAdmitted : WitnessSuccessionGate prior next before.consumed frozenPrefix
  exactFrozenPrefix : before.originalPrefix = frozenPrefix
  originalPrefixPreserved : after.originalPrefix = before.originalPrefix
  challengeRecorded : after.consumed = next.challenge :: before.consumed
  strictRetainedHighwater : retainedHighwater ≤ prior.epoch
  retainedEpochAdvanced : prior.epoch < next.epoch
  priorJournalTip : prior.tip = before.witnessTip
  priorEpochMatches : prior.epoch = before.epoch
  successorJournalTip : after.witnessTip = next.tip
  successorEpoch : after.epoch = next.epoch

theorem consumed_successor_challenge_recorded
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (h : DurableWitnessStep floor frozen prior next before after) :
    next.challenge ∈ after.consumed := by
  rw [h.challengeRecorded]
  simp

theorem consumed_successor_challenge_fresh
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (h : DurableWitnessStep floor frozen prior next before after) :
    next.challenge ∉ before.consumed :=
  h.witnessAdmitted.challengeUnused

theorem cross_session_replay_denied
    (floor : Nat) (frozen : List Nat)
    (a b c : SignedWitnessHead)
    (s t u : SuccessionJournalState)
    (first : DurableWitnessStep floor frozen a b s t) :
    ¬ (DurableWitnessStep floor frozen b c t u ∧
       c.challenge = b.challenge) := by
  intro h
  have previous := consumed_successor_challenge_recorded floor frozen a b s t first
  have equalChallenge : c.challenge ∈ t.consumed := by
    rw [h.2]
    exact previous
  exact h.1.witnessAdmitted.challengeUnused equalChallenge

theorem strict_successor_epoch_preserved
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (h : DurableWitnessStep floor frozen prior next before after) :
    before.epoch < after.epoch := by
  rw [h.successorEpoch]
  rw [← h.priorEpochMatches]
  exact h.retainedEpochAdvanced

theorem retained_highwater_floor_survives
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (h : DurableWitnessStep floor frozen prior next before after) :
    floor < after.epoch := by
  rw [h.successorEpoch]
  exact Nat.lt_of_le_of_lt h.strictRetainedHighwater h.retainedEpochAdvanced

theorem frozen_prefix_survives
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (h : DurableWitnessStep floor frozen prior next before after) :
    after.originalPrefix = frozen := by
  rw [h.originalPrefixPreserved, h.exactFrozenPrefix]

theorem parent_tip_links_to_prior_receipt
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (h : DurableWitnessStep floor frozen prior next before after) :
    next.parentTip = before.witnessTip := by
  rw [h.witnessAdmitted.parentMatches, h.priorJournalTip]

theorem next_tip_is_retained_in_state
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (h : DurableWitnessStep floor frozen prior next before after) :
    after.witnessTip = next.tip := h.successorJournalTip

theorem old_challenges_remain_consumed
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (old : Nat)
    (h : DurableWitnessStep floor frozen prior next before after)
    (previous : old ∈ before.consumed) :
    old ∈ after.consumed := by
  rw [h.challengeRecorded]
  exact List.mem_cons_of_mem _ previous

theorem stale_retained_highwater_denied
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (stale : prior.epoch < floor) :
    ¬ DurableWitnessStep floor frozen prior next before after := by
  intro h
  exact Nat.not_lt_of_ge h.strictRetainedHighwater stale

theorem rewritten_prefix_denied
    (floor : Nat) (frozen : List Nat)
    (prior next : SignedWitnessHead)
    (before after : SuccessionJournalState)
    (altered : after.originalPrefix ≠ frozen) :
    ¬ DurableWitnessStep floor frozen prior next before after := by
  intro h
  exact altered (frozen_prefix_survives floor frozen prior next before after h)

theorem two_sessions_preserve_original_prefix
    (floor : Nat) (frozen : List Nat)
    (a b c : SignedWitnessHead)
    (s t u : SuccessionJournalState)
    (first : DurableWitnessStep floor frozen a b s t)
    (second : DurableWitnessStep floor frozen b c t u) :
    u.originalPrefix = frozen :=
  frozen_prefix_survives floor frozen b c t u second

end RootZero
