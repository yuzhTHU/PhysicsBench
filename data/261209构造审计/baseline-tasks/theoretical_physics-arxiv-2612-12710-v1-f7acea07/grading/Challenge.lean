import PhysLean.Units.Dimension
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Analysis.Calculus.Deriv.Inv
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.Ring

noncomputable def cavityVolume (v r : ℝ) : ℝ := v * r ^ 3

noncomputable def cavityLevel (a : ℝ) (w : ℝ → ℝ) (r : ℝ) : ℝ := a / r + w r

noncomputable def cavityMean {n : ℕ} (weights values : Fin n → ℝ) : ℝ :=
  Finset.univ.sum fun i => weights i * values i

noncomputable def cavityPressure {n : ℕ} (v : ℝ) (a weights : Fin n → ℝ)
    (w : ℝ → ℝ) (r : ℝ) : ℝ :=
  -(cavityMean weights fun i => deriv (cavityLevel (a i) w) r) / deriv (cavityVolume v) r

noncomputable def cavityADM (k r : ℝ) : ℝ := k * r

noncomputable def cavityEntropy (s r : ℝ) : ℝ := s * r ^ 2

noncomputable def cavityHawking (k s r : ℝ) : ℝ := k / (2 * s * r)

noncomputable def cavityActive (v k pressure r : ℝ) : ℝ :=
  cavityADM k r / cavityVolume v r + 3 * pressure

def cavityFirstLaw (v k s r pressure alpha : ℝ) : Prop :=
  (alpha * cavityHawking k s r) * deriv (cavityEntropy s) r =
    deriv (cavityADM k) r + pressure * deriv (cavityVolume v) r

noncomputable def cavityShift (b q r : ℝ) : ℝ := b * r + q / r

def shift_eos : Prop :=
  ∃ (energyLaw : ℝ → ℝ → ℝ → ℝ → ℝ) (sourceLaw : ℝ → ℝ → ℝ),
    ∀ (n : ℕ) (v r : ℝ) (a weights : Fin n → ℝ) (w : ℝ → ℝ),
      0 < v → 0 < r → Finset.univ.sum weights = 1 → DifferentiableAt ℝ w r →
        let u := cavityMean weights (fun i => cavityLevel (a i) w r)
        let pv := cavityPressure v a weights w r * cavityVolume v r
        3 * pv = energyLaw u (w r) r (deriv w r) ∧
          (∀ gamma : ℝ, pv = gamma * u ↔ r * deriv w r + w r = sourceLaw gamma u)

def first_law : Prop :=
  ∃ (factor : ℝ → ℝ) (zeroActive pressureThreshold : ℝ),
    ∀ (v k s r pressure alpha : ℝ), 0 < v → 0 < k → 0 < s → 0 < r →
      (cavityFirstLaw v k s r pressure alpha ↔
        3 * pressure * cavityVolume v r = factor alpha * cavityADM k r) ∧
      (cavityFirstLaw v k s r pressure alpha →
        (cavityActive v k pressure r = 0 ↔ alpha = zeroActive) ∧ (pressure < 0 ↔ alpha < pressureThreshold))

def shift_admissibility : Prop :=
  ∃ (slopeLaw : ℝ → ℝ → ℝ) (offsetBound : ℝ → ℝ → ℝ → ℝ),
    ∀ (k alpha rmin b q : ℝ), 0 < k → 0 ≤ alpha → 0 < rmin →
      ((∀ r : ℝ, rmin ≤ r →
          r * deriv (cavityShift b q) r + cavityShift b q r = (2 - alpha) * cavityADM k r ∧
          0 ≤ cavityADM k r - cavityShift b q r) ↔
        b = slopeLaw k alpha ∧ q ≤ offsetBound k alpha rmin)

