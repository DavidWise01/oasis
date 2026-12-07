import Histories

/-!
# Root 0 — reversible finite three-body transfer histories

Every transfer in this deliberately defined integer-valued model has an
inverse transfer. Consequently any finite history can be undone in
reverse order, recovering the exact starting distribution, not merely
its total. This is a theorem about the defined model, NOT a result about
physical time reversal, real-world conservation, or vacuum dynamics.
-/

namespace RootZero

/-- Reverse the signed amount of a move without changing its endpoints. -/
def undoMove (m : Move) : Move :=
  { source := m.source, target := m.target, amount := -m.amount }

/-- A move has a double-inverse equal to itself. -/
theorem undo_move_involutive (m : Move) :
    undoMove (undoMove m) = m := by
  cases m
  simp [undoMove]

/-- Applying an equal and opposite amount recovers the original state. -/
theorem transfer_undo (s : Distribution)
    (a b : Body) (delta : Int) :
    transfer (transfer s a b delta) a b (-delta) = s := by
  funext x
  by_cases ha : x = a
  · by_cases hb : x = b
    · simp [transfer, ha, hb] <;> omega
    · simp [transfer, ha, hb] <;> omega
  · by_cases hb : x = b
    · simp [transfer, ha, hb] <;> omega
    · simp [transfer, ha, hb] <;> omega

/-- Inverting one move restores the exact three-body distribution. -/
theorem single_move_undo (s : Distribution) (m : Move) :
    runHistory (transfer s m.source m.target m.amount)
      [undoMove m] = s := by
  change transfer (transfer s m.source m.target m.amount)
    m.source m.target (-m.amount) = s
  exact transfer_undo s m.source m.target m.amount

/-- Invert a finite history, last move first. -/
def inverseHistory : List Move → List Move
  | [] => []
  | m :: ms => inverseHistory ms ++ [undoMove m]

/-- The inverse of the empty history is empty. -/
theorem inverse_empty : inverseHistory [] = [] := by
  rfl

/-- An inverse history has the same number of moves. -/
theorem inverse_length (ms : List Move) :
    (inverseHistory ms).length = ms.length := by
  induction ms with
  | nil => rfl
  | cons m ms ih =>
      simp [inverseHistory, ih]

/-- The complete finite history can be undone to recover all state
    coordinates; the proof is induction over arbitrary lists of moves. -/
theorem history_exact_rollback (s : Distribution) (ms : List Move) :
    runHistory (runHistory s ms) (inverseHistory ms) = s := by
  induction ms generalizing s with
  | nil => rfl
  | cons m ms ih =>
      rw [history_cons, inverseHistory, history_append]
      rw [ih (transfer s m.source m.target m.amount)]
      exact single_move_undo s m

/-- Exact rollback also holds from Root 0's balanced starting state. -/
theorem initial_exact_rollback (ms : List Move) :
    runHistory (runHistory initial ms) (inverseHistory ms) = initial := by
  exact history_exact_rollback initial ms

/-- Therefore the restored state has the original zero total. -/
theorem rollback_restores_balance (ms : List Move) :
    total (runHistory (runHistory initial ms) (inverseHistory ms)) = 0 := by
  rw [initial_exact_rollback]
  exact initial_total_zero

end RootZero
