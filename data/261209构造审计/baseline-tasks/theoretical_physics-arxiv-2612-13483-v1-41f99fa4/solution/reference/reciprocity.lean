by
  refine ⟨fun zab zba => zba - zab, ?_⟩
  change
    ∀ z : TwoPortImpedance,
      (∀ p q : TwoPortCurrents,
        portReaction z p q = (z.ba - z.ab) * portCurrentDet p q ∧
          (portReaction z p q = 0 ↔ z.ba = z.ab ∨ portCurrentDet p q = 0)) ∧
      ((∀ p q : TwoPortCurrents, portReaction z p q = 0) ↔ z.ba = z.ab)
  intro z
  have factor (p q : TwoPortCurrents) :
      portReaction z p q = (z.ba - z.ab) * portCurrentDet p q := by
    unfold portReaction portVoltage portCurrentDet
    ring
  constructor
  · intro p q
    refine ⟨factor p q, ?_⟩
    rw [factor, mul_eq_zero, sub_eq_zero]
  · constructor
    · intro hall
      have h := hall ⟨1, 0⟩ ⟨0, 1⟩
      simpa [portReaction, portVoltage, sub_eq_zero] using h
    · intro hs p q
      simp [factor, hs]
