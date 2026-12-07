import SignedCommitments

/-!
Root 0: concrete-verifier interface boundary.

This Lean module specifies what a concrete SHA-256 + P-256 verifier
must establish *as inputs to the proof*. Lean does not execute SHA-256
or ECDSA here; the Rust implementation is separately tested.

In particular, 256-bit digest equality is not injectivity.
-/
namespace RootZero

/-- The runtime-verifier evidence supplied for a fixed serialized receipt. -/
structure ByteBoundary where
  exactBytes : List UInt8
  expectedBytes : List UInt8
  digest : List UInt8
  pinnedDigest : List UInt8
  signatureVerified : Bool
  keyPinVerified : Bool
  challengeUnused : Bool
  epochAccepted : Bool
  deriving Repr

/-- Fail closed unless all checks, including exact bytes, succeed. -/
def ByteBoundary.accept (b : ByteBoundary) : Prop :=
  b.exactBytes = b.expectedBytes ∧
  b.digest = b.pinnedDigest ∧
  b.signatureVerified = true ∧
  b.keyPinVerified = true ∧
  b.challengeUnused = true ∧
  b.epochAccepted = true

theorem accepted_bytes_exact (b : ByteBoundary) (h : b.accept) :
    b.exactBytes = b.expectedBytes := h.1

theorem accepted_digest_pinned (b : ByteBoundary) (h : b.accept) :
    b.digest = b.pinnedDigest := h.2.1

theorem accepted_signature_verified (b : ByteBoundary) (h : b.accept) :
    b.signatureVerified = true := h.2.2.1

theorem accepted_key_pinned (b : ByteBoundary) (h : b.accept) :
    b.keyPinVerified = true := h.2.2.2.1

theorem accepted_challenge_unused (b : ByteBoundary) (h : b.accept) :
    b.challengeUnused = true := h.2.2.2.2.1

theorem accepted_epoch (b : ByteBoundary) (h : b.accept) :
    b.epochAccepted = true := h.2.2.2.2.2

theorem changed_bytes_rejected (b : ByteBoundary)
    (h : b.exactBytes ≠ b.expectedBytes) : ¬ b.accept := by
  intro admitted
  exact h admitted.1

theorem failed_signature_rejected (b : ByteBoundary)
    (h : b.signatureVerified = false) : ¬ b.accept := by
  intro admitted
  rw [h] at admitted
  exact Bool.false_ne_true admitted.2.2.1

theorem reused_challenge_rejected (b : ByteBoundary)
    (h : b.challengeUnused = false) : ¬ b.accept := by
  intro admitted
  rw [h] at admitted
  exact Bool.false_ne_true admitted.2.2.2.2.1

end RootZero
