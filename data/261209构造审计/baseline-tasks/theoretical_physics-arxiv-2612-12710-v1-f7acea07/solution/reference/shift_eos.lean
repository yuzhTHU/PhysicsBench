by
  refine ⟨(fun u w r slope => u - w - r * slope), (fun gamma u => (1 - 3 * gamma) * u), ?_⟩
  change
    ∀ (n : ℕ) (v r : ℝ) (a weights : Fin n → ℝ) (w : ℝ → ℝ),
      0 < v → 0 < r → Finset.univ.sum weights = 1 → DifferentiableAt ℝ w r →
        let u := cavityMean weights (fun i => cavityLevel (a i) w r)
        let pv := cavityPressure v a weights w r * cavityVolume v r
        3 * pv = u - w r - r * deriv w r ∧
          (∀ gamma : ℝ, pv = gamma * u ↔ r * deriv w r + w r = (1 - 3 * gamma) * u)
  intro n v r a weights w hv hr hweights hw
  dsimp only
  have hrne := ne_of_gt hr
  have hid := hasDerivAt_id' (x := r)
  have hvolume : deriv (cavityVolume v) r = 3 * v * r ^ 2 := by
    have hcube : cavityVolume v = fun x => v * (x * x * x) := by
      funext x
      unfold cavityVolume
      ring
    rw [hcube, (((hid.fun_mul hid).fun_mul hid).const_mul v).deriv]
    ring
  have hlevel (i : Fin n) :
      deriv (cavityLevel (a i) w) r = -(a i / r ^ 2) + deriv w r := by
    have hbare := (hasDerivAt_const r (a i)).fun_div hid hrne
    have hshifted := hbare.hasFDerivAt.fun_add hw.hasDerivAt.hasFDerivAt
    simpa [cavityLevel, ContinuousLinearMap.smulRight_apply, ContinuousLinearMap.one_apply,
      neg_div] using hshifted.hasDerivAt.deriv
  have hmean : r * cavityMean weights (fun i => deriv (cavityLevel (a i) w) r) =
      -cavityMean weights (fun i => cavityLevel (a i) w r) + (w r + r * deriv w r) := by
    calc
      _ = Finset.univ.sum (fun i =>
          -(weights i * cavityLevel (a i) w r) + weights i * (w r + r * deriv w r)) := by
        rw [cavityMean, Finset.mul_sum]
        refine Finset.sum_congr rfl ?_
        intro i _
        rw [hlevel, cavityLevel]
        field_simp [hrne] <;> ring
      _ = _ := by
        rw [Finset.sum_add_distrib, Finset.sum_neg_distrib, ← Finset.sum_mul, hweights,
          one_mul, cavityMean]
  have hgeometry : 3 * (cavityPressure v a weights w r * cavityVolume v r) =
      -(r * cavityMean weights (fun i => deriv (cavityLevel (a i) w) r)) := by
    rw [cavityPressure, hvolume, cavityVolume]
    field_simp [ne_of_gt hv, hrne] <;> ring
  have hbalance : 3 * (cavityPressure v a weights w r * cavityVolume v r) =
      cavityMean weights (fun i => cavityLevel (a i) w r) - w r - r * deriv w r := by
    rw [hgeometry, hmean]
    ring
  refine ⟨hbalance, ?_⟩
  intro gamma
  constructor <;> intro h <;> nlinarith only [hbalance, h]
