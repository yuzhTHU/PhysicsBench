import PhysLean.StatisticalMechanics.BoltzmannConstant
import Mathlib.Analysis.SpecificLimits.Normed
import Mathlib.Data.Real.Sqrt
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Positivity
import Mathlib.Tactic.Ring

noncomputable def cuspGaussianMoment (w : ℝ) : ℕ → ℝ
  | 0 => (Real.sqrt w)⁻¹
  | n + 1 => ((2 * (n : ℝ) + 1) / w) * cuspGaussianMoment w n

noncomputable def cuspSpectrumCoeff (a : ℝ) (n : ℕ) : ℝ :=
  cuspGaussianMoment (1 + a) n * (2 * a) ^ n /
    (((2 * n).factorial : ℝ) * (2 * (n : ℝ) + 1))

noncomputable def cuspSpectrum (a z : ℝ) : ℝ :=
  ∑' n : ℕ, cuspSpectrumCoeff a n * z ^ n

noncomputable def cuspErfiCoeff (b : ℝ) (n : ℕ) : ℝ :=
  b ^ n / ((n.factorial : ℝ) * (2 * (n : ℝ) + 1))

noncomputable def cuspErfiAverage (z : ℝ) : ℝ :=
  ∑' n : ℕ, cuspErfiCoeff 1 n * z ^ n

noncomputable def cuspExp (z : ℝ) : ℝ :=
  ∑' n : ℕ, z ^ n / (n.factorial : ℝ)

def spectrum : Prop :=
  ∃ amplitude rate : ℝ → ℝ, ∀ a : ℝ, 0 ≤ a →
    0 < amplitude a ∧ 0 ≤ rate a ∧ rate a < 1 ∧
    (∀ n : ℕ, cuspSpectrumCoeff a n = amplitude a * cuspErfiCoeff (rate a) n) ∧
    (∀ z : ℝ, HasSum (fun n : ℕ => cuspSpectrumCoeff a n * z ^ n)
      (amplitude a * cuspErfiAverage (rate a * z)))

def thermal : Prop :=
  ∃ flow amplitude slope : ℝ, 0 ≤ flow ∧ 0 < amplitude ∧ slope < 1 ∧
    (∀ z : ℝ, 0 ≤ z → cuspSpectrum flow z = amplitude * cuspExp (slope * z)) ∧
    (∀ a B s : ℝ, 0 ≤ a → 0 < B → s < 1 →
      (∀ z : ℝ, 0 ≤ z → cuspSpectrum a z = B * cuspExp (s * z)) →
      a = flow ∧ B = amplitude ∧ s = slope)
