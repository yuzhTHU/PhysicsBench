by
  refine ⟨(fun alpha => alpha - 1), 0, 1, ?_⟩
  change
    ∀ (v k s r pressure alpha : ℝ), 0 < v → 0 < k → 0 < s → 0 < r →
      (cavityFirstLaw v k s r pressure alpha ↔
        3 * pressure * cavityVolume v r = (alpha - 1) * cavityADM k r) ∧
      (cavityFirstLaw v k s r pressure alpha →
        (cavityActive v k pressure r = 0 ↔ alpha = 0) ∧ (pressure < 0 ↔ alpha < 1))
  intro v k s r pressure alpha hv hk hs hr
  have hrne := ne_of_gt hr
  have hid := hasDerivAt_id' (x := r)
  have hvolume : deriv (cavityVolume v) r = 3 * v * r ^ 2 := by
    have hcube : cavityVolume v = fun x => v * (x * x * x) := by
      funext x
      unfold cavityVolume
      ring
    rw [hcube, (((hid.fun_mul hid).fun_mul hid).const_mul v).deriv]
    ring
  have hentropy : deriv (cavityEntropy s) r = 2 * s * r := by
    have hsquare : cavityEntropy s = fun x => s * (x * x) := by
      funext x
      unfold cavityEntropy
      ring
    rw [hsquare, ((hid.fun_mul hid).const_mul s).deriv]
    ring
  have hadm : deriv (cavityADM k) r = k := by
    simpa [cavityADM] using (hid.const_mul k).deriv
  have hthermal : (alpha * cavityHawking k s r) * deriv (cavityEntropy s) r = alpha * k := by
    rw [hentropy, cavityHawking]
    field_simp [ne_of_gt hs, hrne]
  have hfirst : cavityFirstLaw v k s r pressure alpha ↔
      3 * pressure * cavityVolume v r = (alpha - 1) * cavityADM k r := by
    rw [cavityFirstLaw, hthermal, hadm, hvolume, cavityVolume, cavityADM]
    calc
      _ ↔ pressure * (3 * v * r ^ 2) = (alpha - 1) * k := by
        constructor <;> intro h <;> nlinarith only [h]
      _ ↔ _ := by
        rw [show 3 * pressure * (v * r ^ 3) = r * (pressure * (3 * v * r ^ 2)) by ring,
          show (alpha - 1) * (k * r) = r * ((alpha - 1) * k) by ring, mul_right_inj' hrne]
  refine ⟨hfirst, ?_⟩
  intro hlaw
  have heos := hfirst.mp hlaw
  have hvpos : 0 < cavityVolume v r := by unfold cavityVolume; positivity
  have hupos : 0 < cavityADM k r := by unfold cavityADM; positivity
  have hactive : cavityActive v k pressure r * cavityVolume v r = alpha * cavityADM k r := by
    rw [cavityActive, add_mul, div_mul_cancel₀ _ (ne_of_gt hvpos), heos]
    ring
  constructor
  · constructor
    · intro hzero
      rw [hzero, zero_mul] at hactive
      exact (mul_eq_zero.mp hactive.symm).resolve_right (ne_of_gt hupos)
    · intro hzero
      rw [hzero, zero_mul] at hactive
      exact (mul_eq_zero.mp hactive).resolve_right (ne_of_gt hvpos)
  · have hfactor : 0 < 3 * cavityVolume v r := by positivity
    have hsign (x y : ℝ) (hy : 0 < y) : x * y < 0 ↔ x < 0 := by
      simpa only [zero_mul] using (mul_lt_mul_iff_left₀ hy : x * y < 0 * y ↔ x < 0)
    calc
      pressure < 0 ↔ pressure * (3 * cavityVolume v r) < 0 :=
        (hsign _ _ hfactor).symm
      _ ↔ alpha < 1 := by
        rw [show pressure * (3 * cavityVolume v r) = 3 * pressure * cavityVolume v r by ring,
          heos, hsign _ _ hupos, sub_neg]
