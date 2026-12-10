by
  refine ⟨0, (fun x => -x), (fun x => x), ?_⟩
  change
    ∀ z : TwoPortImpedance,
      (∀ p : TwoPortCurrents, portMeanPower z p = 0) ↔
        z.aa.re = 0 ∧ z.bb.re = 0 ∧ z.ab.re = -z.ba.re ∧ z.ab.im = z.ba.im
  intro z
  constructor
  · intro hp
    have haa : z.aa.re = 0 := by
      simpa [portMeanPower, portPowerAt, portVoltage, div_eq_zero_iff] using hp ⟨1, 0⟩
    have hbb : z.bb.re = 0 := by
      simpa [portMeanPower, portPowerAt, portVoltage, div_eq_zero_iff] using hp ⟨0, 1⟩
    have hreal : z.ab.re = -z.ba.re := by
      have h := hp ⟨1, 1⟩
      simp [portMeanPower, portPowerAt, portVoltage, haa, hbb] at h
      linarith
    have himag : z.ab.im = z.ba.im := by
      have h := hp ⟨1, Complex.I⟩
      simp [portMeanPower, portPowerAt, portVoltage, haa, hbb] at h
      linarith
    exact ⟨haa, hbb, hreal, himag⟩
  · rintro ⟨haa, hbb, hreal, himag⟩ p
    simp only [portMeanPower, portPowerAt, portVoltage, Complex.add_re, Complex.add_im,
      Complex.mul_re, Complex.mul_im, haa, hbb, hreal, himag]
    ring
