import Lean

/-!
  Root 0 — Planck / Casimir / Kelvin

  This file proves finite combinatorial and Boolean properties of a proposed
  three-body notation. It does NOT prove a physical interpretation of
  vacuum energy, gravity, or the Casimir effect.

  Standalone Lean 4; no Mathlib dependency and no `sorry` or custom axioms.
-/
namespace RootZero

/-- Three names used by the proposed Root 0 model. -/
inductive Body where
  | casimir
  | planck
  | kelvin
  deriving DecidableEq, Repr

/-- An *assigned* ternary label, not a physical force measurement. -/
def charge : Body → Int
  | .casimir => -1
  | .planck  => 0
  | .kelvin  => 1

/-- The ordered three-body model. -/
def bodies : List Body := [.casimir, .planck, .kelvin]

/-- User-specified seed: `(-1, [1, 0, 1])`. -/
def seed : Int × List Int := (-1, [1, 0, 1])

/-- Formal interpretation of the `gravity || void` notation as Boolean OR. -/
def gravityVoid (gravity void : Bool) : Bool := gravity || void

/-- Each body has its declared ternary label. -/
theorem charge_labels :
    charge .casimir = -1 ∧ charge .planck = 0 ∧ charge .kelvin = 1 := by
  decide

/-- The three labels are distinct constructors. -/
theorem distinct_bodies :
    Body.casimir ≠ Body.planck ∧
    Body.planck ≠ Body.kelvin ∧
    Body.casimir ≠ Body.kelvin := by
  decide

/-- The formal state list has three elements. -/
theorem exactly_three_bodies : bodies.length = 3 := by
  decide

/-- Numerical cancellation of the assigned −1, 0, +1 labels. -/
theorem balanced_charge :
    charge .casimir + charge .planck + charge .kelvin = 0 := by
  decide

/-- The requested seed is faithfully encoded. -/
theorem seed_exact : seed = (-1, [1, 0, 1]) := by
  rfl

/-- The seed contains exactly three entries. -/
theorem seed_has_three_entries : seed.2.length = 3 := by
  decide

/-- The seed vector is symmetric. -/
theorem seed_is_palindrome : seed.2.reverse = seed.2 := by
  decide

/-- A computed checksum of the three seed coefficients. -/
theorem seed_sum : seed.2.foldl (· + ·) (0 : Int) = 2 := by
  decide

/-- Boolean disjunction is symmetric in its two named inputs. -/
theorem gravity_void_symmetric (g v : Bool) :
    gravityVoid g v = gravityVoid v g := by
  cases g <;> cases v <;> rfl

/-- Either input being true activates the gate. -/
theorem gravity_activates (v : Bool) : gravityVoid true v = true := by
  cases v <;> rfl

theorem void_activates (g : Bool) : gravityVoid g true = true := by
  cases g <;> rfl

/-- With neither input active, the gate stays inactive. -/
theorem neither_activates : gravityVoid false false = false := by
  rfl

/-- Exact Boolean meaning of the double-bar notation. -/
theorem gravity_void_iff (g v : Bool) :
    gravityVoid g v = true ↔ (g = true ∨ v = true) := by
  cases g <;> cases v <;> decide

end RootZero
