by
  refine ⟨fun a => (Real.sqrt (1 + a))⁻¹, fun a => a / (1 + a), ?_⟩
  intro a ha
  let w : ℝ := 1 + a
  let amp : ℝ := (Real.sqrt w)⁻¹
  let rate : ℝ := a / w
  have hw : 0 < w := by dsimp [w]; linarith
  change 0 < amp ∧ 0 ≤ rate ∧ rate < 1 ∧ _
  refine ⟨inv_pos.mpr (Real.sqrt_pos.2 hw), div_nonneg ha hw.le, ?_, ?_⟩
  · exact (div_lt_one hw).2 (by dsimp [w]; linarith)
  have moments (n : ℕ) :
      cuspGaussianMoment w n = amp * ((2 * n).factorial : ℝ) /
        ((2 * w) ^ n * (n.factorial : ℝ)) := by
    induction n with
    | zero => simp [cuspGaussianMoment, amp]
    | succ n ih =>
      have hindex : 2 * (n + 1) = (2 * n + 1) + 1 := by omega
      rw [cuspGaussianMoment, ih, hindex, Nat.factorial_succ (2 * n + 1),
        Nat.factorial_succ (2 * n), Nat.factorial_succ n, pow_succ]
      simp only [Nat.cast_mul, Nat.cast_add, Nat.cast_one, Nat.cast_ofNat]
      have hn : (0 : ℝ) < (n : ℝ) + 1 := by positivity
      have hfac : (0 : ℝ) < (n.factorial : ℝ) := by exact_mod_cast Nat.factorial_pos n
      field_simp [hw.ne', hn.ne', hfac.ne']
      ring
  have coeff (n : ℕ) : cuspSpectrumCoeff a n = amp * cuspErfiCoeff rate n := by
    unfold cuspSpectrumCoeff cuspErfiCoeff
    change cuspGaussianMoment w n * (2 * a) ^ n / _ = _
    rw [moments]
    dsimp [rate]
    simp only [mul_pow, div_pow]
    have hfac : (0 : ℝ) < (n.factorial : ℝ) := by exact_mod_cast Nat.factorial_pos n
    have hfac' : (0 : ℝ) < ((2 * n).factorial : ℝ) := by
      exact_mod_cast Nat.factorial_pos (2 * n)
    have hangular : (0 : ℝ) < 2 * (n : ℝ) + 1 := by positivity
    field_simp [hw.ne', hfac.ne', hfac'.ne', hangular.ne']
  refine ⟨coeff, ?_⟩
  intro z
  have habs : Summable (fun n : ℕ => ‖cuspErfiCoeff 1 n * (rate * z) ^ n‖) := by
    refine (Real.summable_pow_div_factorial |rate * z|).of_nonneg_of_le
      (fun _ => norm_nonneg _) (fun n => ?_)
    have hfac : (0 : ℝ) < (n.factorial : ℝ) := by exact_mod_cast Nat.factorial_pos n
    have hn : (0 : ℝ) ≤ (n : ℝ) := Nat.cast_nonneg n
    have hangular : (1 : ℝ) ≤ 2 * (n : ℝ) + 1 := by linarith
    simp only [cuspErfiCoeff, one_pow, div_mul_eq_mul_div, one_mul,
      Real.norm_eq_abs, abs_div, abs_pow, abs_mul,
      abs_of_nonneg hfac.le, abs_of_nonneg (zero_le_one.trans hangular)]
    rw [← div_div]
    exact div_le_self (by positivity) hangular
  have hsum : HasSum (fun n : ℕ => cuspErfiCoeff 1 n * (rate * z) ^ n)
      (cuspErfiAverage (rate * z)) := habs.of_norm.hasSum
  refine (hsum.mul_left amp).congr_fun (fun n => ?_)
  rw [coeff]
  simp only [cuspErfiCoeff, one_pow, mul_pow]
  ring
