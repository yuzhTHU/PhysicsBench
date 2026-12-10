by
  have leading (f : ℕ → ℝ) (hf : Summable (fun n => ‖f n‖))
      (hz : ∀ x : ℝ, 0 < x → x ≤ 1 → HasSum (fun n : ℕ => f n * x ^ n) 0) :
      f 0 = 0 := by
    let B : ℝ := ∑' n : ℕ, ‖f (n + 1)‖
    have htail : Summable (fun n : ℕ => ‖f (n + 1)‖) :=
      (summable_nat_add_iff (f := fun n : ℕ => ‖f n‖) 1).2 hf
    have hB : 0 ≤ B := tsum_nonneg fun _ => norm_nonneg _
    have bound (x : ℝ) (hx : 0 < x) (hx1 : x ≤ 1) : ‖f 0‖ ≤ x * B := by
      have hs : HasSum (fun n : ℕ => f (n + 1) * x ^ (n + 1)) (-f 0) := by
        apply (hasSum_nat_add_iff (f := fun n : ℕ => f n * x ^ n) 1).2
        simpa using hz x hx hx1
      have hbound := hs.norm_le_of_bounded (htail.hasSum.mul_left x) (fun n => by
        simp only [norm_mul, norm_pow, Real.norm_of_nonneg hx.le, pow_succ]
        have hp : x ^ n ≤ 1 := pow_le_one₀ hx.le hx1
        calc
          ‖f (n + 1)‖ * (x ^ n * x) = (‖f (n + 1)‖ * x ^ n) * x := by ring
          _ ≤ (‖f (n + 1)‖ * 1) * x := by gcongr
          _ = x * ‖f (n + 1)‖ := by ring)
      simpa only [norm_neg] using hbound
    by_contra hne
    have hpos : 0 < ‖f 0‖ := norm_pos_iff.mpr hne
    have hB1 : 0 < B + 1 := by linarith
    let x : ℝ := min 1 ((‖f 0‖ / 2) / (B + 1))
    have hx : 0 < x := lt_min zero_lt_one (div_pos (by positivity) hB1)
    have hx1 : x ≤ 1 := min_le_left _ _
    have hupper : x * (B + 1) ≤ ‖f 0‖ / 2 :=
      (le_div_iff₀ hB1).1 (min_le_right _ _)
    have hmul : x * B ≤ x * (B + 1) := by gcongr; linarith
    linarith [bound x hx hx1]
  have allCoeffs (f : ℕ → ℝ) (hf : Summable (fun n => ‖f n‖))
      (hz : ∀ x : ℝ, 0 < x → x ≤ 1 → HasSum (fun n : ℕ => f n * x ^ n) 0) :
      ∀ n, f n = 0 := by
    intro n
    have shift (j : ℕ) :
        ∀ x : ℝ, 0 < x → x ≤ 1 → HasSum (fun k : ℕ => f (k + j) * x ^ k) 0 := by
      induction j with
      | zero => simpa using hz
      | succ j ih =>
        have hj := leading (fun k => f (k + j))
          ((summable_nat_add_iff (f := fun k : ℕ => ‖f k‖) j).2 hf) ih
        simp only [zero_add] at hj
        intro x hx hx1
        have hs : HasSum (fun k : ℕ => f (k + 1 + j) * x ^ (k + 1)) 0 := by
          apply (hasSum_nat_add_iff (f := fun k : ℕ => f (k + j) * x ^ k) 1).2
          simpa [hj] using ih x hx hx1
        have scaled := hs.mul_right x⁻¹
        simp only [zero_mul] at scaled
        refine scaled.congr_fun (fun k => ?_)
        rw [Nat.add_right_comm k 1 j]
        simp only [pow_succ, mul_assoc, mul_inv_cancel₀ hx.ne', mul_one, Nat.add_assoc]
    simpa using leading (fun k => f (k + n))
      ((summable_nat_add_iff (f := fun k : ℕ => ‖f k‖) n).2 hf) (shift n)
  have zeroSpectrum (z : ℝ) : cuspSpectrum 0 z = 1 := by
    rw [cuspSpectrum, tsum_eq_single 0]
    · simp [cuspSpectrumCoeff, cuspGaussianMoment]
    · intro n hn
      simp [cuspSpectrumCoeff, zero_pow hn]
  refine ⟨0, 1, 0, le_rfl, zero_lt_one, zero_lt_one, ?_, ?_⟩
  · intro z _
    rw [zeroSpectrum, zero_mul, one_mul, cuspExp]
    symm
    rw [tsum_eq_single 0]
    · simp
    · intro n hn
      simp [zero_pow hn]
  · intro a B s ha _ _ hshape
    let w : ℝ := 1 + a
    let amp : ℝ := (Real.sqrt w)⁻¹
    let rate : ℝ := a / w
    have hw : 0 < w := by dsimp [w]; linarith
    have hamp : 0 < amp := inv_pos.mpr (Real.sqrt_pos.2 hw)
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
    let f : ℕ → ℝ := cuspSpectrumCoeff a
    let g : ℕ → ℝ := fun n => B * (s ^ n / (n.factorial : ℝ))
    have fAbs (x : ℝ) : Summable (fun n : ℕ => ‖f n * x ^ n‖) := by
      refine ((Real.summable_pow_div_factorial |rate * x|).mul_left ‖amp‖).of_nonneg_of_le
        (fun _ => norm_nonneg _) (fun n => ?_)
      have hfac : (0 : ℝ) < (n.factorial : ℝ) := by exact_mod_cast Nat.factorial_pos n
      have hn : (0 : ℝ) ≤ (n : ℝ) := Nat.cast_nonneg n
      have hangular : (1 : ℝ) ≤ 2 * (n : ℝ) + 1 := by linarith
      change ‖cuspSpectrumCoeff a n * x ^ n‖ ≤ _
      rw [coeff, mul_assoc, norm_mul]
      apply mul_le_mul_of_nonneg_left _ (norm_nonneg _)
      simp only [cuspErfiCoeff, div_mul_eq_mul_div, Real.norm_eq_abs, abs_div,
        abs_mul, abs_pow, abs_of_nonneg hfac.le, abs_of_nonneg (zero_le_one.trans hangular)]
      rw [← div_div, mul_pow]
      exact div_le_self (by positivity) hangular
    have gAbs (x : ℝ) : Summable (fun n : ℕ => ‖g n * x ^ n‖) := by
      refine ((Real.summable_pow_div_factorial |s * x|).mul_left ‖B‖).congr (fun n => ?_)
      simp [g, Real.norm_eq_abs, abs_mul, mul_pow, mul_assoc, div_mul_eq_mul_div]
    have gSum (x : ℝ) : HasSum (fun n : ℕ => g n * x ^ n) (B * cuspExp (s * x)) := by
      refine ((Real.summable_pow_div_factorial (s * x)).hasSum.mul_left B).congr_fun (fun n => ?_)
      simp only [g, mul_pow]
      ring
    have hfBase : Summable (fun n : ℕ => ‖f n‖) := by simpa using fAbs 1
    have hgBase : Summable (fun n : ℕ => ‖g n‖) := by simpa using gAbs 1
    have hdiff : Summable (fun n : ℕ => ‖f n - g n‖) :=
      (hfBase.add hgBase).of_nonneg_of_le (fun _ => norm_nonneg _) (fun n => norm_sub_le _ _)
    have equalCoeffs (n : ℕ) : f n = g n := by
      apply sub_eq_zero.mp (allCoeffs (fun k => f k - g k) hdiff ?_ n)
      intro x hx _
      have fs : HasSum (fun k : ℕ => f k * x ^ k) (cuspSpectrum a x) := (fAbs x).of_norm.hasSum
      simpa only [← sub_mul, hshape x hx.le, sub_self] using fs.sub (gSum x)
    have H0 : amp = B := by
      simpa [f, g, coeff, cuspErfiCoeff] using equalCoeffs 0
    have H1 : amp * (rate / 3) = B * s := by
      have h := equalCoeffs 1
      norm_num [f, g, coeff, cuspErfiCoeff, Nat.factorial] at h
      exact h
    have H2 : amp * (rate ^ 2 / 10) = B * (s ^ 2 / 2) := by
      have h := equalCoeffs 2
      norm_num [f, g, coeff, cuspErfiCoeff, Nat.factorial] at h
      exact h
    rw [← H0] at H1 H2
    have hslope : rate / 3 = s := mul_left_cancel₀ hamp.ne' H1
    have hquad : rate ^ 2 / 10 = s ^ 2 / 2 := mul_left_cancel₀ hamp.ne' H2
    rw [← hslope] at hquad
    have hr2 : rate ^ 2 = 0 := by nlinarith only [hquad]
    have hr : rate = 0 := by simpa only [pow_eq_zero_iff (by decide : 2 ≠ 0)] using hr2
    have ha0 : a = 0 := (div_eq_zero_iff.mp hr).resolve_right hw.ne'
    have hamp1 : amp = 1 := by simp [amp, w, ha0]
    exact ⟨ha0, H0.symm.trans hamp1, hslope.symm.trans (by simp [hr])⟩
