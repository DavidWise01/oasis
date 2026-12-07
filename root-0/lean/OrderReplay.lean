import Reversibility

/-!
# Root 0 — commutative terminal transfers and order-sensitive observation

This module proves properties of the explicitly defined integer-valued
three-body model. Transfer updates commute at the final state because
they are additive. Intermediate observed states may differ. The ordered
move history is therefore retained for deterministic observation replay.
No physical quantum, gravitational, or thermodynamic claim is made.
-/

namespace RootZero

/-- All individual transfers commute at the *final state* in this
    additive model, including transfers with overlapping endpoints. -/
theorem transfer_commutes (s : Distribution)
    (a b c d : Body) (x y : Int) :
    transfer (transfer s a b x) c d y =
    transfer (transfer s c d y) a b x := by
  funext point
  cases a <;> cases b <;> cases c <;> cases d <;>
    cases point <;> simp [transfer] <;> omega

/-- Two consecutive moves can be exchanged without changing the final
    three-body distribution. -/
theorem adjacent_moves_commute (s : Distribution) (m n : Move) :
    runHistory s [m, n] = runHistory s [n, m] := by
  change transfer (transfer s m.source m.target m.amount)
      n.source n.target n.amount =
    transfer (transfer s n.source n.target n.amount)
      m.source m.target m.amount
  exact transfer_commutes s m.source m.target n.source n.target
    m.amount n.amount

/-- A state snapshot retains all three integer coordinates in
    Casimir, Planck, Kelvin order. -/
def snapshot (s : Distribution) : Int × Int × Int :=
  (s .casimir, s .planck, s .kelvin)

/-- An observation trace includes the starting snapshot and the
    snapshot after each committed move, in original historical order. -/
def observeHistory (s : Distribution) : List Move → List (Int × Int × Int)
  | [] => [snapshot s]
  | m :: ms => snapshot s ::
      observeHistory (transfer s m.source m.target m.amount) ms

/-- A history with n moves preserves n+1 ordered snapshots. -/
theorem observations_have_initial_and_each_step
    (s : Distribution) (ms : List Move) :
    (observeHistory s ms).length = ms.length + 1 := by
  induction ms generalizing s with
  | nil => rfl
  | cons m ms ih =>
      simp [observeHistory, ih]

/-- The first observation is always the original three-body state. -/
theorem first_observation_is_initial (s : Distribution) (ms : List Move) :
    (observeHistory s ms).head? = some (snapshot s) := by
  cases ms <;> rfl

/-- Same source and same ordered steps reproduce exactly the same
    trace: deterministic replay, with no clock or external side effect. -/
theorem deterministic_observation_replay
    (s t : Distribution) (xs ys : List Move)
    (hs : s = t) (hm : xs = ys) :
    observeHistory s xs = observeHistory t ys := by
  subst t
  subst ys
  rfl

/-- A concrete pair of moves sharing Planck as an endpoint. -/
def moveCP : Move := ⟨.casimir, .planck, 1⟩
def movePK : Move := ⟨.planck, .kelvin, 1⟩

/-- Order is immaterial to the terminal distribution. -/
theorem example_same_final_distribution :
    runHistory initial [moveCP, movePK] =
    runHistory initial [movePK, moveCP] := by
  exact adjacent_moves_commute initial moveCP movePK

/-- Yet the first intermediate Casimir coordinate differs, so ordered
    observation history cannot be replaced by a terminal digest alone. -/
theorem example_different_intermediate_observations :
    (snapshot (transfer initial moveCP.source moveCP.target moveCP.amount)).1 ≠
    (snapshot (transfer initial movePK.source movePK.target movePK.amount)).1 := by
  decide

/-- The histories yield different ordered traces despite identical
    final states and identical modeled total. -/
theorem example_order_matters_to_trace :
    observeHistory initial [moveCP, movePK] ≠
    observeHistory initial [movePK, moveCP] := by
  decide

/-- Every prefix checkpoint followed by its exact suffix reproduces
    the terminal state of the original ordered history. -/
theorem checkpoint_suffix_replay (s : Distribution) (xs ys : List Move) :
    runHistory (runHistory s xs) ys = runHistory s (xs ++ ys) := by
  rw [history_append]

end RootZero
