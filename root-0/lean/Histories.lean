import ThreeBody

/-!
# Root 0 — finite transfer histories

This module extends the defined three-body model from one or two transfers
to any finite list of transfers, using structural induction.

Conservation is a mathematical consequence of the definition of `transfer`.
No physical conservation law, gravitational law, or Casimir/Kelvin correspondence
is asserted by the formalization.
-/

namespace RootZero

/-- One directed transfer in the Root 0 toy model. -/
structure Move where
  source : Body
  target : Body
  amount : Int
  deriving DecidableEq, Repr

/-- Execute any finite sequence of moves in order. -/
def runHistory (s : Distribution) : List Move → Distribution
  | [] => s
  | m :: ms => runHistory (transfer s m.source m.target m.amount) ms

/-- The empty history leaves the state unchanged. -/
theorem empty_history (s : Distribution) :
    runHistory s [] = s := by
  rfl

/-- The head of a history executes before its tail. -/
theorem history_cons (s : Distribution) (m : Move) (ms : List Move) :
    runHistory s (m :: ms) =
      runHistory (transfer s m.source m.target m.amount) ms := by
  rfl

/-- Induction: every finite history preserves the modeled total. -/
theorem history_preserves_total
    (s : Distribution) (ms : List Move) :
    total (runHistory s ms) = total s := by
  induction ms generalizing s with
  | nil => rfl
  | cons m ms ih =>
      rw [runHistory]
      rw [ih]
      exact transfer_preserves_total s m.source m.target m.amount

/-- Every finite transfer history conserves the initial zero total. -/
theorem initial_history_balanced (ms : List Move) :
    total (runHistory initial ms) = 0 := by
  rw [history_preserves_total]
  exact initial_total_zero

/-- Running the concatenated histories equals running them sequentially. -/
theorem history_append
    (s : Distribution) (xs ys : List Move) :
    runHistory s (xs ++ ys) = runHistory (runHistory s xs) ys := by
  induction xs generalizing s with
  | nil => rfl
  | cons m ms ih =>
      change
        runHistory (transfer s m.source m.target m.amount) (ms ++ ys) =
          runHistory
            (runHistory (transfer s m.source m.target m.amount) ms) ys
      exact ih (transfer s m.source m.target m.amount)

/-- The total is conserved after any prefix, regardless of its suffix. -/
theorem every_prefix_balanced (earlier later : List Move) :
    total (runHistory initial earlier) = 0 ∧
    total (runHistory initial (earlier ++ later)) = 0 := by
  constructor
  · exact initial_history_balanced earlier
  · exact initial_history_balanced (earlier ++ later)

/-- Two independently defined histories have equal totals if they start in
    the same distribution. Their final distributions need not be equal. -/
theorem history_totals_agree (s : Distribution) (xs ys : List Move) :
    total (runHistory s xs) = total (runHistory s ys) := by
  rw [history_preserves_total, history_preserves_total]

/-- Reordering steps may alter their final distribution but not total. -/
theorem reversing_history_preserves_total (s : Distribution) (ms : List Move) :
    total (runHistory s ms.reverse) = total (runHistory s ms) := by
  rw [history_preserves_total, history_preserves_total]

/-- Conservation also holds when the first and second histories are arbitrary. -/
theorem two_histories_balanced (xs ys : List Move) :
    total (runHistory (runHistory initial xs) ys) = 0 := by
  rw [history_preserves_total, history_preserves_total]
  exact initial_total_zero

end RootZero
