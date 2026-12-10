# 提交格式

提交一个目录，包含两个 UTF-8 文件。

| 文件 | 所证命题 | 分值 |
| --- | --- | ---: |
| `spectrum.lean` | `spectrum` | 70 |
| `thermal.lean` | `thermal` | 30 |

每个 `<id>.lean` 文件由恰好一个 Lean 项组成，通常以 `by` 开头。评分器将这个项作为对应命题的证明。文件内不得写 `import`、顶层定理、顶层定义或其他顶层声明。临时引理可以用项内的 `have` 表达。

每一项都在 Lean 4.24.0、预装的 PhysLean 和 Mathlib、以及同一公共接口中独立核验。评分器接受任意通过 Lean 内核检查的证明，公理依赖限于 `propext`、`Quot.sound` 和 `Classical.choice`。每一项核验通过即获得该项全部分值。

## Lean 形式化接口

离线环境使用 `leanprover/lean4:v4.24.0` 和 PhysLean/Physlib 版本 `d1a1415f06e6a0cb4eb6a6f657493e5ce0295899`。以下声明在提交时自动提供。

```lean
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
```
