by
  refine ⟨(fun k alpha => (2 - alpha) * k / 2), (fun k alpha rmin => alpha * k * rmin ^ 2 / 2), ?_⟩
  change
    ∀ (k alpha rmin b q : ℝ), 0 < k → 0 ≤ alpha → 0 < rmin →
      ((∀ r : ℝ, rmin ≤ r →
          r * deriv (cavityShift b q) r + cavityShift b q r = (2 - alpha) * cavityADM k r ∧
          0 ≤ cavityADM k r - cavityShift b q r) ↔
        b = (2 - alpha) * k / 2 ∧ q ≤ alpha * k * rmin ^ 2 / 2)
  intro k alpha rmin b q hk halpha hrmin
  have hweighted (r : ℝ) (hr : 0 < r) :
      r * deriv (cavityShift b q) r + cavityShift b q r = 2 * b * r := by
    have hid := hasDerivAt_id' (x := r)
    have hlinear := hid.const_mul b
    have hinverse := (hasDerivAt_const r q).fun_div hid (ne_of_gt hr)
    have hshift := hlinear.hasFDerivAt.fun_add hinverse.hasFDerivAt
    have hderiv : deriv (cavityShift b q) r = b - q / r ^ 2 := by
      simpa [cavityShift, ContinuousLinearMap.smulRight_apply, ContinuousLinearMap.one_apply,
        sub_eq_add_neg, neg_div] using hshift.hasDerivAt.deriv
    rw [hderiv, cavityShift]
    field_simp [ne_of_gt hr] <;> ring
  have hcoefficient (r : ℝ) (hr : 0 < r) :
      (r * deriv (cavityShift b q) r + cavityShift b q r = (2 - alpha) * cavityADM k r) ↔
        b = (2 - alpha) * k / 2 := by
    rw [hweighted r hr, cavityADM, show (2 - alpha) * (k * r) = (2 - alpha) * k * r by ring,
      mul_left_inj' (ne_of_gt hr)]
    constructor <;> intro h <;> linarith only [h]
  have henergy (r : ℝ) (hr : 0 < r) (hb : b = (2 - alpha) * k / 2) :
      0 ≤ cavityADM k r - cavityShift b q r ↔ q ≤ alpha * k * r ^ 2 / 2 := by
    rw [cavityADM, cavityShift, hb]
    calc
      _ ↔ 0 ≤ (k * r - ((2 - alpha) * k / 2 * r + q / r)) * r :=
        (mul_nonneg_iff_of_pos_right hr).symm
      _ ↔ _ := by
        rw [show (k * r - ((2 - alpha) * k / 2 * r + q / r)) * r =
            alpha * k * r ^ 2 / 2 - q by field_simp [ne_of_gt hr] <;> ring, sub_nonneg]
  constructor
  · intro h
    obtain ⟨hcompat, hnonneg⟩ := h rmin le_rfl
    have hb := (hcoefficient rmin hrmin).mp hcompat
    exact ⟨hb, (henergy rmin hrmin hb).mp hnonneg⟩
  · rintro ⟨hb, hq⟩ r hle
    have hr := hrmin.trans_le hle
    refine ⟨(hcoefficient r hr).mpr hb, (henergy r hr hb).mpr ?_⟩
    have hsq : rmin ^ 2 ≤ r ^ 2 := by
      have hprod := mul_nonneg (sub_nonneg.mpr hle) (show 0 ≤ r + rmin by positivity)
      nlinarith only [hprod]
    have hnonneg : 0 ≤ alpha * k := mul_nonneg halpha hk.le
    exact hq.trans (div_le_div_of_nonneg_right (mul_le_mul_of_nonneg_left hsq hnonneg) (by norm_num))
