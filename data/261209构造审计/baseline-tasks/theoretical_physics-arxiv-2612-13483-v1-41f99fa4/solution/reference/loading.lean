by
  refine ⟨(fun m b r ia => -(m * ia) / ((r : ℂ) + b)),
    (fun z r => z.aa - z.ab * z.ba / ((r : ℂ) + z.bb)),
    (fun r m b => r * m ^ 2 / (r ^ 2 + b ^ 2)), ?_⟩
  change
    ∀ (z : TwoPortImpedance) (p q : TwoPortCurrents) (r : ℝ) (ia : ℂ),
      portCurrentDet p q ≠ 0 → portReaction z p q = 0 →
      (∀ u : TwoPortCurrents, portMeanPower z u = 0) → 0 < r → ia ≠ 0 →
      ∃ ib : ℂ,
        ib = -(z.ba * ia) / ((r : ℂ) + z.bb) ∧
        portLoadCondition z r ⟨ia, ib⟩ ∧
        (∀ j : ℂ, portLoadCondition z r ⟨ia, j⟩ → j = ib) ∧
        portInputImpedance z ⟨ia, ib⟩ = z.aa - z.ab * z.ba / ((r : ℂ) + z.bb) ∧
        (portInputImpedance z ⟨ia, ib⟩).re = r * z.ab.im ^ 2 / (r ^ 2 + z.bb.im ^ 2) ∧
        portPowerAt (portVoltage z ⟨ia, ib⟩).a ia = r * Complex.normSq ib / 2 ∧
        (0 < (portInputImpedance z ⟨ia, ib⟩).re ↔ z.ab ≠ 0)
  intro z p q r ia hdet hreaction hpower hr hia
  have factor : portReaction z p q = (z.ba - z.ab) * portCurrentDet p q := by
    unfold portReaction portVoltage portCurrentDet
    ring
  rw [factor] at hreaction
  have hsym : z.ba = z.ab := sub_eq_zero.mp ((mul_eq_zero.mp hreaction).resolve_right hdet)
  have haa : z.aa.re = 0 := by
    simpa [portMeanPower, portPowerAt, portVoltage, div_eq_zero_iff] using hpower ⟨1, 0⟩
  have hbb : z.bb.re = 0 := by
    simpa [portMeanPower, portPowerAt, portVoltage, div_eq_zero_iff] using hpower ⟨0, 1⟩
  have hab : z.ab.re = 0 := by
    have h := hpower ⟨1, 1⟩
    simp [portMeanPower, portPowerAt, portVoltage, haa, hbb, hsym] at h
    linarith
  let denom : ℂ := (r : ℂ) + z.bb
  have hdenom : denom ≠ 0 := by
    intro h
    have hre := congrArg Complex.re h
    simp [denom, hbb] at hre
    exact (ne_of_gt hr) hre
  let ib : ℂ := -(z.ba * ia) / denom
  have hib : ib * denom = -(z.ba * ia) := div_mul_cancel₀ _ hdenom
  have hload : (portVoltage z ⟨ia, ib⟩).b = -(r : ℂ) * ib := by
    change z.ba * ia + z.bb * ib = -(r : ℂ) * ib
    calc
      z.ba * ia + z.bb * ib = z.ba * ia + ib * denom - (r : ℂ) * ib := by
        dsimp only [denom]
        ring
      _ = -(r : ℂ) * ib := by
        rw [hib]
        ring
  have hunique (j : ℂ) (hj : portLoadCondition z r ⟨ia, j⟩) : j = ib := by
    change z.ba * ia + z.bb * j = -(r : ℂ) * j at hj
    apply (eq_div_iff hdenom).mpr
    calc
      j * denom = (r : ℂ) * j + (z.ba * ia + z.bb * j) - z.ba * ia := by
        dsimp only [denom]
        ring
      _ = -(z.ba * ia) := by
        rw [hj]
        ring
  have hzin : portInputImpedance z ⟨ia, ib⟩ = z.aa - z.ab * z.ba / denom := by
    change (z.aa * ia + z.ab * ib) / ia = z.aa - z.ab * z.ba / denom
    dsimp only [ib]
    field_simp [hdenom, hia] <;> ring
  have hre : (portInputImpedance z ⟨ia, ib⟩).re =
      r * z.ab.im ^ 2 / (r ^ 2 + z.bb.im ^ 2) := by
    rw [hzin]
    simp [Complex.mul_re, Complex.mul_im, Complex.normSq_apply,
      denom, haa, hab, hbb, hsym, pow_two, div_eq_mul_inv] <;> ring
  have hbPower : portPowerAt (portVoltage z ⟨ia, ib⟩).b ib = -(r * Complex.normSq ib / 2) := by
    rw [hload]
    simp [portPowerAt, Complex.mul_re, Complex.mul_im, Complex.normSq_apply,
      div_eq_mul_inv] <;> ring
  have haPower : portPowerAt (portVoltage z ⟨ia, ib⟩).a ia = r * Complex.normSq ib / 2 := by
    have htotal := hpower ⟨ia, ib⟩
    change portPowerAt (portVoltage z ⟨ia, ib⟩).a ia +
      portPowerAt (portVoltage z ⟨ia, ib⟩).b ib = 0 at htotal
    rw [hbPower] at htotal
    linarith
  refine ⟨ib, rfl, hload, hunique, hzin, hre, haPower, ?_⟩
  rw [hre]
  constructor
  · intro h hz
    simp [hz] at h
  · intro hz
    have hx : z.ab.im ≠ 0 := by
      intro hx
      exact hz (Complex.ext (by simpa using hab) (by simpa using hx))
    exact div_pos (mul_pos hr (sq_pos_of_ne_zero hx))
      (add_pos_of_pos_of_nonneg (sq_pos_of_ne_zero (ne_of_gt hr)) (sq_nonneg _))
