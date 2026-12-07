import RootZero

/-!
# Root 0 — Three-body directed interaction model

Six distinct directed links connect Casimir, Planck, and Kelvin.
The interaction and transfer operations below are *defined toy mathematics*.
No physical force law or empirical conservation law is claimed.
-/

namespace RootZero

/-- All directed, non-reflexive edges of the proposed three-body graph. -/
def directedEdges : List (Body × Body) :=
  [(.casimir, .planck), (.planck, .casimir),
   (.casimir, .kelvin), (.kelvin, .casimir),
   (.planck, .kelvin), (.kelvin, .planck)]

/-- The six directed links are listed explicitly. -/
theorem six_directed_edges : directedEdges.length = 6 := by
  decide

/-- No edge in this graph begins and ends at the same body. -/
theorem no_self_edges :
    directedEdges.all (fun pair => decide (pair.1 ≠ pair.2)) = true := by
  decide

/-- A signed *model interaction*, defined as a difference of ternary labels. -/
def interaction (a b : Body) : Int := charge b - charge a

/-- Exchanging endpoints reverses the sign by algebra, not by physical assumption. -/
theorem interaction_antisymmetric (a b : Body) :
    interaction a b = -(interaction b a) := by
  simp [interaction]
  omega

/-- Any self-interaction is zero in the defined model. -/
theorem interaction_self_zero (a : Body) : interaction a a = 0 := by
  simp [interaction]

/-- The sum of the three unordered reciprocal link pairs vanishes. -/
theorem reciprocal_interactions_cancel :
    (interaction .casimir .planck + interaction .planck .casimir) +
    (interaction .casimir .kelvin + interaction .kelvin .casimir) +
    (interaction .planck .kelvin + interaction .kelvin .planck) = 0 := by
  decide

/-- A modeled quantity allocated to each named body. -/
abbrev Distribution := Body → Int

/-- Total modeled quantity across all three named bodies. -/
def total (s : Distribution) : Int :=
  s .casimir + s .planck + s .kelvin

/-- Move delta from one named body to another; source and target may coincide.
    Subtracting and adding the same delta then cancels. -/
def transfer (s : Distribution) (source target : Body) (delta : Int) :
    Distribution :=
  fun b => s b +
    (if b = source then -delta else 0) +
    (if b = target then delta else 0)

/-- Conservation is a theorem of the *transfer definition*; it is not an
    externally validated physical assumption. -/
theorem transfer_preserves_total
    (s : Distribution) (source target : Body) (delta : Int) :
    total (transfer s source target delta) = total s := by
  cases source <;> cases target <;>
    simp [total, transfer] <;> omega

/-- The original balanced ternary distribution. -/
def initial : Distribution := charge

/-- The initial distribution sums to zero. -/
theorem initial_total_zero : total initial = 0 := by
  decide

/-- Any one transfer from the balanced initial distribution remains balanced. -/
theorem one_transfer_stays_balanced
    (source target : Body) (delta : Int) :
    total (transfer initial source target delta) = 0 := by
  rw [transfer_preserves_total]
  exact initial_total_zero

/-- Any two transfers preserve the original zero total. -/
theorem two_transfers_stay_balanced
    (a b c d : Body) (x y : Int) :
    total (transfer (transfer initial a b x) c d y) = 0 := by
  rw [transfer_preserves_total, transfer_preserves_total]
  exact initial_total_zero

/-- A *proposed* OR gate remains logically separate from the transfer model. -/
theorem gate_false_only_when_both_false :
    gravityVoid false false = false := by
  rfl

end RootZero
