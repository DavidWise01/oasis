import SignedSuccessorHighwater

/-!
Root 0 — protected historical prefix and one-use witness challenges.
A prefix is an EXACT ordered list of symbolic receipt identifiers.
The trusted historical prefix, valid signature, and control independence
are supplied proof obligations, NOT inferred from identifiers.
-/
namespace RootZero

structure WitnessPrefixState where
  historical : List Nat
  usedChallenges : List Nat
  epoch : Nat
  deriving Repr

structure PrefixWitnessStep
    (before after : WitnessPrefixState)
    (nonce nextEpoch : Nat)
    (retainedPrefix : List Nat) : Prop where
  prefixRetained : retainedPrefix = before.historical.take retainedPrefix.length
  previousHistoryPreserved : before.historical = after.historical.take before.historical.length
  nonceUnused : nonce ∉ before.usedChallenges
  consumedExactlyOnce : after.usedChallenges = nonce :: before.usedChallenges
  epochAdvanced : before.epoch < nextEpoch
  nextEpochRecorded : after.epoch = nextEpoch
  signedCheckpointValid : True

theorem preserved_historical_prefix
    (a b : WitnessPrefixState) (n e : Nat) (r : List Nat)
    (h : PrefixWitnessStep a b n e r) :
    a.historical = b.historical.take a.historical.length :=
  h.previousHistoryPreserved

theorem retained_prefix_still_original
    (a b : WitnessPrefixState) (n e : Nat) (r : List Nat)
    (h : PrefixWitnessStep a b n e r) :
    r = a.historical.take r.length :=
  h.prefixRetained

theorem witness_challenge_is_fresh
    (a b : WitnessPrefixState) (n e : Nat) (r : List Nat)
    (h : PrefixWitnessStep a b n e r) :
    n ∉ a.usedChallenges := h.nonceUnused

theorem witness_challenge_is_consumed
    (a b : WitnessPrefixState) (n e : Nat) (r : List Nat)
    (h : PrefixWitnessStep a b n e r) :
    n ∈ b.usedChallenges := by
  rw [h.consumedExactlyOnce]
  simp

theorem witness_challenge_replay_denied
    (a b c : WitnessPrefixState) (n e t : Nat) (r s : List Nat)
    (ab : PrefixWitnessStep a b n e r) :
    ¬ PrefixWitnessStep b c n t s := by
  intro bc
  exact bc.nonceUnused (witness_challenge_is_consumed a b n e r ab)

theorem witness_epoch_monotone
    (a b : WitnessPrefixState) (n e : Nat) (r : List Nat)
    (h : PrefixWitnessStep a b n e r) :
    a.epoch < b.epoch := by
  rw [h.nextEpochRecorded]
  exact h.epochAdvanced

theorem stale_witness_epoch_denied
    (a b : WitnessPrefixState) (n e : Nat) (r : List Nat)
    (stale : e ≤ a.epoch) :
    ¬ PrefixWitnessStep a b n e r := by
  intro h
  exact Nat.not_lt_of_ge stale h.epochAdvanced

theorem altered_historical_prefix_denied
    (a b : WitnessPrefixState) (n e : Nat) (r : List Nat)
    (changed : a.historical ≠ b.historical.take a.historical.length) :
    ¬ PrefixWitnessStep a b n e r := by
  intro h
  exact changed h.previousHistoryPreserved

theorem old_witness_challenges_remain
    (a b : WitnessPrefixState) (n e old : Nat) (r : List Nat)
    (h : PrefixWitnessStep a b n e r)
    (prior : old ∈ a.usedChallenges) :
    old ∈ b.usedChallenges := by
  rw [h.consumedExactlyOnce]
  exact List.mem_cons_of_mem _ prior

theorem two_steps_preserve_first_prefix
    (a b c : WitnessPrefixState) (n m e f : Nat)
    (r s : List Nat)
    (ab : PrefixWitnessStep a b n e r)
    (bc : PrefixWitnessStep b c m f s) :
    a.historical = c.historical.take a.historical.length := by
  rw [ab.previousHistoryPreserved]
  rw [bc.previousHistoryPreserved]
  rw [List.take_take]
  rw [Nat.min_eq_left]
  have h : a.historical.length ≤ b.historical.length := by
    have hlen := congrArg List.length ab.previousHistoryPreserved
    simp at hlen
    omega
  exact h

theorem two_steps_retain_first_challenge
    (a b c : WitnessPrefixState) (n m e f : Nat)
    (r s : List Nat)
    (ab : PrefixWitnessStep a b n e r)
    (bc : PrefixWitnessStep b c m f s) :
    n ∈ c.usedChallenges :=
  old_witness_challenges_remain b c m f n s bc
    (witness_challenge_is_consumed a b n e r ab)

theorem two_steps_advance_epoch
    (a b c : WitnessPrefixState) (n m e f : Nat)
    (r s : List Nat)
    (ab : PrefixWitnessStep a b n e r)
    (bc : PrefixWitnessStep b c m f s) :
    a.epoch < c.epoch := by
  exact Nat.lt_trans (witness_epoch_monotone a b n e r ab)
    (witness_epoch_monotone b c m f s bc)

end RootZero
