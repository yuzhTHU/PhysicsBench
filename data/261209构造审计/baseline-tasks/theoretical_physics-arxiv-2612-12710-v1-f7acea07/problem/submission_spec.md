# Lean 提交说明

在提交目录中为每个命题交一个 UTF-8 编码的 `<id>.lean` 文件，分别为 `shift_eos.lean`、`first_law.lean` 和 `shift_admissibility.lean`。每个文件的全部内容是一个证明该命题的 Lean 项，通常以 `by` 开头。文件只放证明项本身，省去 Markdown 围栏、`import` 和顶层声明。可以在证明项内使用局部引理和公开接口中已导入的库。

评分器按文件独立核验，各项证明可单独提交。任何通过 Lean 内核检查且仅依赖 `propext`、`Quot.sound`、`Classical.choice` 这组标准经典公理的证明均可得分。

公开接口中的 `v`、`k`、`s` 分别对应 $v,\kappa,\sigma$，在命题中作为正的实数。`deriv` 是关于半径的实函数导数。第 1 项的恒等式对权重只要求归一化，因此接口也允许归一化的实权重。第 2 项允许对 $\alpha$ 作实数代数延拓，物理解读取 $\alpha\ge 0$。第 3 项的左侧合取式直接表示联立后的微分条件和剩余能量约束。

各命题以存在量给出需要求解的函数、系数或阈值。请在证明项中给出这些量，并证明其对所有允许的输入满足题设关系。函数的参数顺序以对应的接口调用为准。

## Lean 形式化接口

```lean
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
```
