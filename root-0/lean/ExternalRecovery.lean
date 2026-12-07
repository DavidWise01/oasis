import OneUseHighwater

/-!
Root 0 — independently retained checkpoint admission specification.

The policy below receives retained ordinal, highwater, and tip as
EXTERNAL inputs. Its theorems prove only conditional admission under
those inputs. It does not prove that a different administrator actually
controls those inputs, that SHA-256 is collision-free, or that a crash
left all file-system updates atomic.
-/
namespace RootZero

structure RecoveryView where
  localOrdinal : Nat
  localHighwater : Nat
  localTip : Nat
  sourceComplete : Bool
  sourceUnchanged : Bool
  deriving Repr

structure ExternalPin where
  retainedOrdinal : Nat
  retainedHighwater : Nat
  retainedTip : Nat
  pinAuthenticated : Bool
  deriving Repr

def RecoveryAdmissible (local : RecoveryView) (external : ExternalPin) : Prop :=
  external.pinAuthenticated = true ∧
  local.sourceComplete = true ∧
  local.sourceUnchanged = true ∧
  local.localOrdinal = external.retainedOrdinal ∧
  local.localHighwater = external.retainedHighwater ∧
  local.localTip = external.retainedTip

theorem admitted_external_pin_authenticated
    (l : RecoveryView) (p : ExternalPin)
    (h : RecoveryAdmissible l p) : p.pinAuthenticated = true := h.1

theorem admitted_source_complete
    (l : RecoveryView) (p : ExternalPin)
    (h : RecoveryAdmissible l p) : l.sourceComplete = true := h.2.1

theorem admitted_source_stable
    (l : RecoveryView) (p : ExternalPin)
    (h : RecoveryAdmissible l p) : l.sourceUnchanged = true := h.2.2.1

theorem admitted_ordinal_exact
    (l : RecoveryView) (p : ExternalPin)
    (h : RecoveryAdmissible l p) :
    l.localOrdinal = p.retainedOrdinal := h.2.2.2.1

theorem admitted_highwater_exact
    (l : RecoveryView) (p : ExternalPin)
    (h : RecoveryAdmissible l p) :
    l.localHighwater = p.retainedHighwater := h.2.2.2.2.1

theorem admitted_tip_exact
    (l : RecoveryView) (p : ExternalPin)
    (h : RecoveryAdmissible l p) :
    l.localTip = p.retainedTip := h.2.2.2.2.2

theorem missing_external_authentication_denied
    (l : RecoveryView) (p : ExternalPin)
    (bad : p.pinAuthenticated = false) :
    ¬ RecoveryAdmissible l p := by
  intro admitted
  have h := admitted_external_pin_authenticated l p admitted
  rw [bad] at h
  cases h

theorem torn_source_denied
    (l : RecoveryView) (p : ExternalPin)
    (bad : l.sourceComplete = false) :
    ¬ RecoveryAdmissible l p := by
  intro admitted
  have h := admitted_source_complete l p admitted
  rw [bad] at h
  cases h

theorem changed_source_denied
    (l : RecoveryView) (p : ExternalPin)
    (bad : l.sourceUnchanged = false) :
    ¬ RecoveryAdmissible l p := by
  intro admitted
  have h := admitted_source_stable l p admitted
  rw [bad] at h
  cases h

theorem truncated_ordinal_denied
    (l : RecoveryView) (p : ExternalPin)
    (bad : l.localOrdinal ≠ p.retainedOrdinal) :
    ¬ RecoveryAdmissible l p := by
  intro admitted
  exact bad (admitted_ordinal_exact l p admitted)

theorem rollback_highwater_denied
    (l : RecoveryView) (p : ExternalPin)
    (bad : l.localHighwater ≠ p.retainedHighwater) :
    ¬ RecoveryAdmissible l p := by
  intro admitted
  exact bad (admitted_highwater_exact l p admitted)

theorem substituted_tip_denied
    (l : RecoveryView) (p : ExternalPin)
    (bad : l.localTip ≠ p.retainedTip) :
    ¬ RecoveryAdmissible l p := by
  intro admitted
  exact bad (admitted_tip_exact l p admitted)

end RootZero
